# Executive Brief — FDE Command Center

- **Business Problem:** Legacy modernization (Java 8→21, WebSphere→React, IBM MQ upgrades) burns weeks in manual impact discovery, inconsistent PR reviews, and undocumented cutover risks.
- **Solution:** A human-in-the-loop multi-agent copilot combining LangGraph orchestration, FastMCP tool access, Service Knowledge Graph blast-radius discovery, and automated PR policy checks.
- **Responsible AI Controls:** Pre-LLM PII redaction (PAN/SSN/card/email/phone/secrets), prompt-injection blocking, strict citation grounding verification, and mandatory architect sign-off gate.
- **Cost Model:** **\$0/month** portfolio deployment (Hugging Face Spaces free tier + free-tier LLM endpoints + replay fallback); includes Terraform AWS App Runner + Bedrock blueprint with a monthly budget guardrail (`$25` default) for enterprise promotion.
