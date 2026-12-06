# VisionQ thesis project documentation

**Owner-accepted engineering freeze, 1 December 2026.** VisionQ v1.0 is deployed at `c3cc18fa9da62ac15a6da6d7bcac3e1a06772496`. M1–M5 and M6.T1 are formally closed under their recorded exceptions. M5 was executed and inconclusive. Disconnected dual-model restart remains deferred until after the defense. M6.T2–T4 continue as academic deliverables. Only a defense-critical defect with prior owner approval can reopen implementation. See the [deployment verification guide](operations/release-verification.md) and [formal M5 closure](operations/m5t4-heldout-results.md). The December 3 defense is scheduled for 09:00 China time.

## Approved thesis title

**A Machine Learning Framework for Industrial Visual Defect Detection and Intelligent Analysis**

**面向工业视觉缺陷检测与智能分析的机器学习框架**

The owner approved this title for VisionQ v1.0 and future v2.0 development. M6.T2 and M6.T3 remain open pending the completion date, any remaining administrative requirements, and the owner's final approval. See the [academic scope](research/topic-and-literature.md#approved-thesis-title-and-scope) and [project state](agent/PROJECT_STATE.md#thesis-closure-status).

## Read in this order

| Document | Purpose |
|---|---|
| [Topic and literature](research/topic-and-literature.md) | Topic assessment, supervisor repository audit, paper findings, research contribution and scope |
| [Dataset specification](research/dataset-specification.md) | NEU-DET facts, acquisition checks, annotation policy, splits and quality rules |
| [Source inventory](research/source-inventory.md) | Model revisions, source/license evidence and the existing local dataset copy |
| [Architecture](design/architecture.md) | Components, data flow, storage contracts, local agent, MCP, RAG and deployment |
| [Technology stack](design/technology-stack.md) | Required tools, model candidates, hardware assumptions and version policy |
| [Azure and student services](design/azure-and-student-services.md) | Verified credit, same-stack deployment, private backups, costs, GitHub benefits and twelve-month operation |
| [Development plan](plan/development-plan.md) | Six modules with 22 tasks, dependencies, acceptance criteria and November schedule |
| [Evaluation and thesis](plan/evaluation-and-thesis.md) | Experiments, LLM baselines, metrics, thesis outline and defense demonstration |
| [Guided workflow and module kickoff](agent/WORKFLOW.md) | User implements; Codex teaches each file section, supplies code/instructions and reviews each task's test gate |
| [Agent project state](agent/PROJECT_STATE.md) | Current truth, next task, decisions and handoff procedure for another Codex chat |
| [Task gates and handoffs](agent/TASK_LOG.md) | All 22 task statuses, required-check evidence and module completion records |
| [Review record](review/review-log.md) | Independent challenge, corrections and final review verdict |
| [Catalog runbook](operations/catalog-runbook.md) | M2.T4 ingestion, reconciliation, backup/restore failure recovery, disposable PostgreSQL setup and rights limits |
| [Retrieval runbook](operations/retrieval-runbook.md) | M4.T2 corpus manifests, chunking, embedding profiles, exact retrieval, citations, rebuild and integrity |
| [MCP runbook](operations/mcp-runbook.md) | M4.T3 five-tool Streamable HTTP service, authentication, evidence pins and read-only PostgreSQL role |
| [Dashboard runbook](operations/dashboard-runbook.md) | M4.T4 React/FastAPI local application, secure images, upload requests and restart validation |
| [M4 Azure readiness](operations/m4-azure-readiness.md) | Resolved image build, private service smoke, React auth finding, M1.T3 prerequisites, open gates and deadline critical path |

The original [Thesis Proposal.docx](Thesis%20Proposal.docx) is retained as supplied. It contains three candidate topics; this plan develops **Topic 3**. It is source material, not the current implementation specification.

## Documentation structure

```text
docs/
  README.md
  Thesis Proposal.docx                  original, unchanged
  research/
    topic-and-literature.md
    dataset-specification.md
    source-inventory.md
  design/
    architecture.md
    technology-stack.md
    azure-and-student-services.md
  plan/
    development-plan.md
    evaluation-and-thesis.md
  agent/
    WORKFLOW.md
    PROJECT_STATE.md
    TASK_LOG.md
    M1_FOUNDATION.md
  review/
    review-log.md
```

## Project boundary

The required result is a reproducible self-hosted research prototype with Azure deployment and local recovery, an evaluated LLM system, and a completed thesis report. It does not require a new detector architecture or a general agent platform. A single bounded agent selects tools, obtains evidence, drafts an answer and verifies its claims. Expand only if an experiment exposes a concrete unmet need. Azure eligibility/cost failures require explicit replanning; the credit is not a promise of GPU availability or continuous year-long hosting.

The detector predicts **known defect classes and bounding boxes**. The agent explains recorded results and documented limitations; it does not certify products, infer factory root causes, or turn missing timestamps into production trends. Proposed targets throughout these documents are acceptance goals, not measured results.
