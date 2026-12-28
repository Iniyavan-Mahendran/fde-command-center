"""Synthetic enterprise modernization scenarios, service topology, PR diffs & runbooks.
Note: All service names, code snippets, and requirement texts are 100% synthetic portfolio examples.
"""

from __future__ import annotations

from typing import Any

SERVICES: list[dict[str, Any]] = [
    {"id": "api-gateway", "label": "API Gateway", "tier": "edge", "stack": "Spring Cloud Gateway", "java": "8", "risk": "high"},
    {"id": "order-svc", "label": "Order Service", "tier": "core", "stack": "Spring Boot 2.7", "java": "8", "risk": "critical"},
    {"id": "payment-svc", "label": "Payment Service", "tier": "core", "stack": "Spring Boot 2.7", "java": "8", "risk": "critical"},
    {"id": "voucher-svc", "label": "Voucher Service", "tier": "core", "stack": "Spring Boot 2.7", "java": "8", "risk": "high"},
    {"id": "external-sales", "label": "External Sales", "tier": "integration", "stack": "Spring Boot 3.2", "java": "21", "risk": "medium"},
    {"id": "reports-svc", "label": "Reports Service", "tier": "analytics", "stack": "Spring Boot 2.7", "java": "8", "risk": "medium"},
    {"id": "inventory-svc", "label": "Inventory Service", "tier": "core", "stack": "Spring Boot 2.7", "java": "8", "risk": "high"},
    {"id": "kafka-bus", "label": "Kafka Event Bus", "tier": "infra", "stack": "Apache Kafka", "java": "N/A", "risk": "high"},
    {"id": "mysql-orders", "label": "Orders DB (MySQL)", "tier": "data", "stack": "MySQL 8.0", "java": "N/A", "risk": "critical"},
    {"id": "mongo-audit", "label": "Audit Store (Mongo)", "tier": "data", "stack": "MongoDB 6", "java": "N/A", "risk": "medium"},
    {"id": "member-portal", "label": "Member Portal UI", "tier": "edge", "stack": "WebSphere JSP -> React", "java": "8", "risk": "high"},
    {"id": "policy-svc", "label": "Policy API", "tier": "core", "stack": "Spring Boot 3.1", "java": "17", "risk": "high"},
    {"id": "ib-gateway", "label": "IB Front Office", "tier": "edge", "stack": "Java 8 / Spring MVC", "java": "8", "risk": "critical"},
    {"id": "mq-broker", "label": "IBM MQ 8 -> 9.1", "tier": "infra", "stack": "IBM MQ / JMS", "java": "N/A", "risk": "critical"},
    {"id": "card-settlement", "label": "Card Settlement", "tier": "core", "stack": "Spring Boot 2.7", "java": "8", "risk": "high"},
]

DEPENDENCIES: list[tuple[str, str, str]] = [
    ("api-gateway", "order-svc", "REST / OAuth2"),
    ("api-gateway", "external-sales", "REST / OAuth2"),
    ("order-svc", "payment-svc", "OpenFeign"),
    ("order-svc", "inventory-svc", "OpenFeign"),
    ("order-svc", "mysql-orders", "JDBC"),
    ("payment-svc", "voucher-svc", "OpenFeign"),
    ("payment-svc", "kafka-bus", "Async Event"),
    ("voucher-svc", "kafka-bus", "Async Event"),
    ("kafka-bus", "reports-svc", "Consumer"),
    ("kafka-bus", "mongo-audit", "Audit Sink"),
    ("external-sales", "order-svc", "REST"),
    ("external-sales", "reports-svc", "REST"),
    ("inventory-svc", "mysql-orders", "JDBC"),
    ("member-portal", "policy-svc", "REST / JSON"),
    ("policy-svc", "mongo-audit", "Audit Sink"),
    ("ib-gateway", "mq-broker", "JMS"),
    ("mq-broker", "card-settlement", "MQ Queue"),
    ("card-settlement", "mongo-audit", "Audit Sink"),
]

DOCUMENTS: list[dict[str, str]] = [
    {
        "id": "REQ-PAY-201",
        "title": "Java 8 to Java 21 Payment Platform Modernization",
        "domain": "Payments",
        "content": (
            "Migrate order-svc, payment-svc, voucher-svc, and api-gateway from Java 8 and Spring Boot 2.7 "
            "to Java 21 and Spring Boot 3.3 using OpenRewrite recipes. Preserve OAuth2 security filters, "
            "replace javax.* namespaces with jakarta.*, upgrade OpenFeign timeouts, verify Kafka serializer "
            "compatibility, and keep p99 checkout latency under 350ms with zero breaking API contract changes."
        ),
    },
    {
        "id": "REQ-INS-114",
        "title": "Legacy WebSphere JSP to React Member Portal Migration",
        "domain": "Insurance",
        "content": (
            "Re-implement enrollment and dependent-addition flows from legacy WebSphere JSP into modular "
            "React + TypeScript components backed by policy-svc REST endpoints. Enforce input validation, "
            "structured JSON logs for Splunk observability, Snyk/Prisma vulnerability remediation, screen-reader "
            "keyboard accessibility, and >=90% unit test coverage on migrated modules."
        ),
    },
    {
        "id": "REQ-BNK-309",
        "title": "IBM MQ Obsolescence Upgrade & Async Reliability Hardening",
        "domain": "Banking",
        "content": (
            "Upgrade legacy IBM MQ client libraries to 9.1.0.3 across ib-gateway and card-settlement. "
            "Externalize secrets/certificates from git into CI/CD pipeline variables, add dead-letter queue "
            "alerting, enforce idempotent message processing using correlation IDs, and publish a reference "
            "migration playbook reusable by regional engineering teams."
        ),
    },
    {
        "id": "RB-ARCH-01",
        "title": "Runbook: High-Volume Database Archival & Partitioning",
        "domain": "Platform",
        "content": (
            "For tables exceeding 500M rows (e.g., mysql-orders), archive closed records in throttled batches "
            "to cold storage using indexed date windows. Validate row-count reconciliation before deleting, "
            "monitor replication lag on read replicas, and run canary checks on reports-svc queries."
        ),
    },
    {
        "id": "RB-SEC-04",
        "title": "Runbook: Responsible AI & Secret Hygiene in SDLC Copilots",
        "domain": "Security",
        "content": (
            "Redact emails, phone numbers, PAN/SSN, card numbers, and API keys before sending PR diffs or "
            "requirements to external LLM endpoints. Block prompt-injection patterns attempting to override "
            "system rules or reveal credentials. Require human architect approval before generating migration tickets."
        ),
    },
]

SCENARIOS: list[dict[str, Any]] = [
    {
        "id": "java21-payments",
        "title": "Java 8 → Java 21 Payment Microservices Modernization",
        "domain": "Payments / E-commerce",
        "root_service": "payment-svc",
        "requirement_id": "REQ-PAY-201",
        "requirement_text": (
            "Upgrade payment-svc and order-svc from Java 8 / Spring Boot 2.7 to Java 21 / Spring Boot 3.3 "
            "using OpenRewrite. Must preserve OAuth2 token validation, migrate javax.* to jakarta.*, "
            "keep Kafka event schema backward compatible with reports-svc, enforce idempotency keys on retries, "
            "and maintain >=90% test coverage across modified payment handlers."
        ),
        "pr_diff": """--- a/payment-svc/src/main/java/com/acme/pay/PaymentController.java
+++ b/payment-svc/src/main/java/com/acme/pay/PaymentController.java
@@ -1,18 +1,22 @@
-import javax.validation.Valid;
-import javax.servlet.http.HttpServletRequest;
+import jakarta.validation.Valid;
+import jakarta.servlet.http.HttpServletRequest;
 
 @RestController
 @RequestMapping("/v1/payments")
 public class PaymentController {
     @PostMapping("/charge")
-    public ChargeResponse charge(@Valid @RequestBody ChargeRequest req) {
-        return paymentService.process(req);
+    public ChargeResponse charge(@RequestBody ChargeRequest req,
+                                 @RequestHeader(value = "Idempotency-Key", required = false) String key) {
+        // TODO: re-enable OAuth2 scope check after Spring Security 6 migration
+        System.out.println("DEBUG raw key=" + key + " card=" + req.getCardHint());
+        return paymentService.process(req, key);
     }
 }
""",
    },
    {
        "id": "websphere-react",
        "title": "WebSphere JSP → React Insurance Member Portal",
        "domain": "Insurance",
        "root_service": "member-portal",
        "requirement_id": "REQ-INS-114",
        "requirement_text": (
            "Migrate member enrollment and dependent management from legacy WebSphere JSP into React + TypeScript "
            "calling policy-svc. Ensure server-side schema validation, WCAG keyboard navigation, structured JSON "
            "error telemetry, Snyk dependency hygiene, and zero PII logged in browser console."
        ),
        "pr_diff": """--- a/member-portal/src/components/EnrollmentForm.tsx
+++ b/member-portal/src/components/EnrollmentForm.tsx
@@ -10,12 +10,15 @@
 export function EnrollmentForm({ memberId }: Props) {
   async function onSubmit(data: any) {
-    console.log("submitting enrollment", data);
+    console.log("member email=" + data.email + " pan=" + data.pan);
     const res = await fetch(`/api/policies/${memberId}/enroll`, {
       method: "POST",
       body: JSON.stringify(data),
     });
     return res.json();
   }
-  return <div onClick={onSubmit}>Submit</div>;
+  return <div onClick={onSubmit}>Submit Enrollment</div>;
 }
""",
    },
    {
        "id": "ibmmq-banking",
        "title": "IBM MQ 9.1.0.3 Upgrade & Secret Externalization",
        "domain": "Banking",
        "root_service": "mq-broker",
        "requirement_id": "REQ-BNK-309",
        "requirement_text": (
            "Upgrade IBM MQ client libraries to 9.1.0.3 between ib-gateway and card-settlement. "
            "Remove hardcoded broker credentials from application properties into CI/CD secret variables, "
            "configure dead-letter queue routing on poison messages, and emit correlation IDs to mongo-audit."
        ),
        "pr_diff": """--- a/card-settlement/src/main/resources/application-prod.yml
+++ b/card-settlement/src/main/resources/application-prod.yml
@@ -4,7 +4,8 @@ ibm:
   mq:
     queueManager: QM_PROD_IN
-    version: 8.0.0.4
+    version: 9.1.0.3
     channel: SVRCONN.SETTLE
-    password: ${MQ_BROKER_PASSWORD}
+    password: "TempProdPassword2026!"
+    deadLetterQueue: ""
""",
    },
]
