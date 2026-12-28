from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
import uuid
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

import httpx


class RateLimiter:
    """Simple thread-safe in-memory per-IP sliding-window rate limiter."""

    def __init__(self, limit_per_min: int = 30) -> None:
        self.limit_per_min = limit_per_min
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.time()
        window_start = now - 60.0
        with self._lock:
            q = self._hits[key]
            while q and q[0] < window_start:
                q.popleft()
            if len(q) >= self.limit_per_min:
                return False
            q.append(now)
            return True


class TraceStore:
    """SQLite-backed run, span & audit ledger with optional Langfuse Cloud forwarding."""

    def __init__(self, db_path: str | None = None) -> None:
        resolved = db_path or os.getenv("DB_PATH", "./data/fde_command_center.db")
        self.db_path = Path(resolved)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_db()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._lock, self._conn() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY,
                    scenario_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    status TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    payload_json TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS traces (
                    span_id TEXT PRIMARY KEY,
                    trace_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    status TEXT NOT NULL,
                    latency_ms INTEGER NOT NULL,
                    metadata_json TEXT NOT NULL,
                    created_at REAL NOT NULL
                )
                """
            )
            conn.commit()

    def save_run(self, run_id: str, scenario_id: str, title: str, status: str, provider: str, payload: dict[str, Any]) -> None:
        now = time.time()
        with self._lock, self._conn() as conn:
            conn.execute(
                """
                INSERT INTO runs (run_id, scenario_id, title, status, provider, created_at, updated_at, payload_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET
                    status=excluded.status,
                    provider=excluded.provider,
                    updated_at=excluded.updated_at,
                    payload_json=excluded.payload_json
                """,
                (run_id, scenario_id, title, status, provider, now, now, json.dumps(payload)),
            )
            conn.commit()

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
            if not row:
                return None
            return {
                "run_id": row["run_id"],
                "scenario_id": row["scenario_id"],
                "title": row["title"],
                "status": row["status"],
                "provider": row["provider"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
                "payload": json.loads(row["payload_json"]),
            }

    def list_runs(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT run_id, scenario_id, title, status, provider, created_at, updated_at FROM runs ORDER BY updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    def record_span(self, trace_id: str, name: str, status: str, latency_ms: int, metadata: dict[str, Any]) -> str:
        span_id = str(uuid.uuid4())[:12]
        now = time.time()
        with self._lock, self._conn() as conn:
            conn.execute(
                "INSERT INTO traces (span_id, trace_id, name, status, latency_ms, metadata_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (span_id, trace_id, name, status, latency_ms, json.dumps(metadata), now),
            )
            conn.commit()
        self._maybe_emit_langfuse(trace_id, span_id, name, status, latency_ms, metadata)
        return span_id

    def get_trace(self, trace_id: str) -> list[dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT span_id, trace_id, name, status, latency_ms, metadata_json, created_at FROM traces WHERE trace_id = ? ORDER BY created_at ASC",
                (trace_id,),
            ).fetchall()
            return [
                {
                    "span_id": r["span_id"],
                    "trace_id": r["trace_id"],
                    "name": r["name"],
                    "status": r["status"],
                    "latency_ms": r["latency_ms"],
                    "metadata": json.loads(r["metadata_json"]),
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    @staticmethod
    def _maybe_emit_langfuse(
        trace_id: str,
        span_id: str,
        name: str,
        status: str,
        latency_ms: int,
        metadata: dict[str, Any],
    ) -> None:
        pub = os.getenv("LANGFUSE_PUBLIC_KEY")
        sec = os.getenv("LANGFUSE_SECRET_KEY")
        if not (pub and sec):
            return
        host = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com").rstrip("/")
        try:
            with httpx.Client(timeout=2.0) as client:
                client.post(
                    f"{host}/api/public/ingestion",
                    auth=(pub, sec),
                    json={
                        "batch": [
                            {
                                "id": span_id,
                                "type": "span-create",
                                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                "body": {
                                    "id": span_id,
                                    "traceId": trace_id,
                                    "name": name,
                                    "metadata": {**metadata, "status": status, "latency_ms": latency_ms},
                                },
                            }
                        ]
                    },
                )
        except (httpx.HTTPError, ValueError) as exc:
            import logging

            logging.getLogger(__name__).debug("Langfuse emit skipped: %s", exc)
