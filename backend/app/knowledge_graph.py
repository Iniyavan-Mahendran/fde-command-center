from __future__ import annotations

import math
import re
from typing import Any

import networkx as nx
import numpy as np
from rank_bm25 import BM25Okapi

from app.data.enterprise_catalog import DEPENDENCIES, DOCUMENTS, SERVICES


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _hashed_embedding(text: str, dim: int = 128) -> np.ndarray:
    """Lightweight deterministic char/token n-gram embedding (zero external download, $0)."""
    vec = np.zeros(dim, dtype=np.float32)
    tokens = _tokenize(text)
    for tok in tokens:
        idx = hash(tok) % dim
        vec[idx] += 1.0
        for i in range(max(0, len(tok) - 2)):
            tri = tok[i : i + 3]
            vec[hash(tri) % dim] += 0.35
    norm = float(np.linalg.norm(vec))
    return vec / norm if norm > 0 else vec


class ServiceKnowledgeGraph:
    """NetworkX directed dependency graph of enterprise microservices, queues & datastores."""

    def __init__(self) -> None:
        self.graph = nx.DiGraph()
        for svc in SERVICES:
            self.graph.add_node(svc["id"], **svc)
        for src, dst, protocol in DEPENDENCIES:
            self.graph.add_edge(src, dst, protocol=protocol)

    def to_payload(self, highlighted: set[str] | None = None) -> dict[str, Any]:
        hl = highlighted or set()
        nodes = [
            {**data, "id": node_id, "impacted": node_id in hl}
            for node_id, data in self.graph.nodes(data=True)
        ]
        edges = [
            {
                "source": u,
                "target": v,
                "protocol": data.get("protocol", "REST"),
                "impacted": u in hl and v in hl,
            }
            for u, v, data in self.graph.edges(data=True)
        ]
        return {"nodes": nodes, "edges": edges}

    def blast_radius(self, service_id: str, max_hops: int = 2) -> dict[str, Any]:
        if service_id not in self.graph:
            return {"root": service_id, "upstream": [], "downstream": [], "impacted_ids": []}
        downstream: list[dict[str, Any]] = []
        upstream: list[dict[str, Any]] = []

        down_lengths = nx.single_source_shortest_path_length(self.graph, service_id, cutoff=max_hops)
        for node, dist in down_lengths.items():
            if node != service_id:
                downstream.append({"id": node, "hops": dist, **self.graph.nodes[node]})

        rev = self.graph.reverse(copy=False)
        up_lengths = nx.single_source_shortest_path_length(rev, service_id, cutoff=max_hops)
        for node, dist in up_lengths.items():
            if node != service_id:
                upstream.append({"id": node, "hops": dist, **self.graph.nodes[node]})

        impacted_ids = sorted({service_id, *[n["id"] for n in downstream], *[n["id"] for n in upstream]})
        return {
            "root": service_id,
            "upstream": sorted(upstream, key=lambda x: x["hops"]),
            "downstream": sorted(downstream, key=lambda x: x["hops"]),
            "impacted_ids": impacted_ids,
        }


class HybridRetriever:
    """Hybrid BM25 + Vector Cosine retriever with Reciprocal Rank Fusion (RRF)."""

    def __init__(self, docs: list[dict[str, str]] | None = None) -> None:
        self.docs = docs or DOCUMENTS
        self._corpus_tokens = [_tokenize(f"{d['title']} {d['domain']} {d['content']}") for d in self.docs]
        self._bm25 = BM25Okapi(self._corpus_tokens)
        self._embeddings = np.stack([_hashed_embedding(f"{d['title']} {d['content']}") for d in self.docs])

    def search(self, query: str, top_k: int = 3) -> list[dict[str, Any]]:
        q_tokens = _tokenize(query)
        bm25_scores = self._bm25.get_scores(q_tokens)
        q_vec = _hashed_embedding(query)
        vec_scores = self._embeddings @ q_vec

        bm25_rank = np.argsort(-bm25_scores)
        vec_rank = np.argsort(-vec_scores)

        rrf_k = 60.0
        fused: dict[int, float] = {}
        for rank, idx in enumerate(bm25_rank):
            fused[int(idx)] = fused.get(int(idx), 0.0) + 1.0 / (rrf_k + rank + 1)
        for rank, idx in enumerate(vec_rank):
            fused[int(idx)] = fused.get(int(idx), 0.0) + 1.0 / (rrf_k + rank + 1)

        ranked = sorted(fused.items(), key=lambda x: x[1], reverse=True)[:top_k]
        results = []
        for idx, score in ranked:
            doc = self.docs[idx]
            results.append(
                {
                    "id": doc["id"],
                    "title": doc["title"],
                    "domain": doc["domain"],
                    "snippet": doc["content"],
                    "bm25_score": round(float(bm25_scores[idx]), 4),
                    "vector_score": round(float(vec_scores[idx]), 4),
                    "rrf_score": round(math.fsum([score]), 5),
                }
            )
        return results
