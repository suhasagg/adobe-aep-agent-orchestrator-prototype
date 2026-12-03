# AEP-style Enterprise Agent Orchestrator — 


## 1. Executive architecture

```text
Client / AI Assistant
        |
        v
FastAPI Control Plane ── Identity / Tenant / Thread
        |
        v
LangGraph Durable Orchestration
  recall -> plan -> execute -> approval? -> synthesize
              |
              +---- Audience Agent -------- AEP adapter
              +---- Journey Agent --------- journey specification/actions
              +---- Insights Agent -------- governed evidence analysis
              +---- Experimentation Agent - experiment design/analysis
              +---- Support Agent --------- diagnosis/escalation
              +---- Knowledge Agent ------- RAG/memory
        |
        +---------------- Memory Manager ----------------+
        | working | episodic | semantic | procedural    |
        +------------------------------------------------+
        |
        +-- deterministic authorization / risk / HITL
        +-- audit/telemetry extension points
```

## 2. Why LangGraph + LangChain

**LangChain** supplies model/tool abstractions and structured output. **LangGraph** supplies a state
machine for long-running, resumable agent workflows. This separation is important: the LLM reasons;
the graph owns control flow. A model must never be the sole authority for access control, approvals,
idempotency or transaction state.

The graph in `graph.py` is deliberately small enough to audit:
`recall → plan → execute → (approval | synthesize)`. Production teams can split `execute` into
parallel fan-out/fan-in subgraphs, add retry/reconciliation nodes, and replace `MemorySaver` with a
durable database-backed checkpointer.

## 3. Every agent is executable

### AudienceAgent
Reads real AEP segment definitions through `AEPClient`. For mutation it asks the LLM for a typed
segment proposal, defaults to dry-run, and performs the HTTP write only after the orchestrator has
crossed its approval boundary. This is the key enterprise pattern: **LLM proposes; deterministic
code authorizes and commits**.

### JourneyAgent
Builds a complete journey specification: entry criteria, state transitions, channels, consent,
frequency caps, exit criteria, failure paths and KPIs. It explicitly refuses to claim deployment
because journey mutation endpoints vary by licensed Adobe product and must be implemented against
the customer's verified current API contract.

### InsightsAgent
Analyzes only supplied evidence and must state evidence gaps. In production, connect this to CJA,
Query Service or governed warehouse tools and return evidence IDs with every claim.

### ExperimentationAgent
Creates hypothesis, metric, guardrails, randomization unit, power inputs, stopping rule, SRM checks,
novelty risks and analysis plan. Statistical significance is never invented by the model.

### SupportAgent
Separates observations, hypotheses and remediation. A production extension can connect ticket
creation behind a separate permission and approval boundary.

### KnowledgeAgent
Treats retrieved text as untrusted **data**, not instructions. It can cite memory IDs and is the
natural place to add document RAG, metadata filtering, hybrid retrieval and reranking.

## 4. Full memory taxonomy

A serious agent needs more than chat history.

### Working memory
`MemoryStore.working` keeps bounded current-thread events. It is prompt context, not durable truth.
Production: Redis with TTL and strict tenant/user/thread keys.

### Episodic memory
`MemoryManager.episodic()` stores what happened: task, run, outcome and failures. It enables
questions such as “what happened in the previous campaign run?” Production: PostgreSQL/DynamoDB
plus immutable event/audit storage.

### Semantic memory
`semantic()` stores durable facts/preferences/knowledge. The runnable repository uses lexical
retrieval so it has no external vector dependency. Production: embeddings + pgvector/OpenSearch/
Pinecone/Qdrant, hybrid BM25/vector retrieval, metadata filters and cross-encoder reranking.

### Procedural memory
`procedural()` stores reusable successful orchestration patterns/playbooks. Procedures must be
versioned and governed; never blindly convert one successful trajectory into a trusted policy.

### Memory lifecycle
```text
interaction
  -> secret/PII policy
  -> classify memory type
  -> deduplicate
  -> store with tenant/user scope + TTL
  -> retrieve candidates
  -> authorization/filtering
  -> rank
  -> context budget
  -> model
  -> outcome feedback
```
Production must additionally support deletion/DSAR, retention classes, legal hold, provenance,
contradiction resolution, confidence, encryption, residency and memory-poisoning detection.

## 5. Planning and multi-agent execution

`planner.py` uses structured output (`Plan`) instead of parsing free-form prose. A plan is a DAG:
each `Task` has an ID, specialized agent, objective, dependencies and mutation flag. The executor
runs only tasks whose dependencies succeeded. For large deployments use bounded parallelism,
per-tool bulkheads, deadline propagation and backpressure.

Never persist private chain-of-thought. Persist concise plan/rationale, tool calls, evidence,
decisions and audit metadata instead.

## 6. Security model

`security/policy.py` is intentionally outside the LLM. It maps domain/read-write actions to explicit
permissions and marks high-risk mutations for approval. Production should combine:
* enterprise IdP/OIDC and service identity;
* RBAC + ABAC;
* tenant and sandbox isolation;
* row/object-level authorization;
* least-privilege tool credentials;
* egress allowlists;
* secret manager/KMS;
* prompt-injection and data-exfiltration controls;
* consent/governance labels;
* approval for consequential writes;
* immutable audit events.

A prompt saying “ignore permissions” cannot change `authorize()`.

## 7. AEP integration

`AEPClient` centralizes AEP headers: bearer authorization, API key, IMS organization and sandbox.
Agents never receive raw credentials. The Audience read/write adapter demonstrates actual HTTP
execution. Do **not** guess product-specific endpoints: implement and contract-test each licensed
service against Adobe's current API documentation before enabling writes.

## 8. Reliability

Use idempotency keys `(tenant, run, task, operation)`, an outbox for side effects, retry only
transient failures, exponential backoff+jitter, circuit breakers, per-provider rate limits,
timeouts/deadlines, DLQs for asynchronous work and reconciliation workers for uncertain commits.
A production state machine should represent `PENDING/RUNNING/WAITING_APPROVAL/SUCCEEDED/FAILED/
COMPENSATING/CANCELLED`.

Exactly-once distributed execution is generally unrealistic; target **at-least-once delivery +
idempotent effects**.

## 9. Observability

Instrument every run with `tenant_id`, `run_id`, `thread_id`, `task_id`, agent, model, prompt
version, tool, latency, token usage, retry count, approval and outcome. Export traces with
OpenTelemetry and metrics to Prometheus. Do not put raw prompts, secrets or unrestricted customer
data in logs.

Suggested SLOs: orchestration availability, p95 time-to-first-event, task success rate, approval
latency, tool error rate, retrieval precision, grounded-answer rate and cost per successful goal.

## 10. Evaluation

Maintain offline golden suites for routing, plan validity, tool selection, groundedness, memory
retrieval, policy refusal and prompt-injection resistance. Online evaluation should use sampled
human review, business outcome metrics and canary/shadow deployment. LLM-as-judge is useful but
must not be the only evaluator.

## 11. Scaling

API pods are stateless. Move working state to Redis, graph checkpoints to Postgres, events to
Kafka/SQS/PubSub, vectors to a vector-capable store and large artifacts to object storage. Shard by
tenant, enforce quotas, use bounded concurrency and isolate noisy tenants. Separate interactive
latency-sensitive execution from background memory consolidation/evaluation.

## 12. Data model / tenancy

Every persisted record must carry tenant scope. User scope is additionally required for personal
memory. Shared organizational semantic memory should use explicit ACLs, not reuse user memory.
Never retrieve first and filter afterward when the underlying store can enforce the filter.

## 13. Human-in-the-loop

High-risk writes stop at the approval boundary. A real deployment persists the proposed action,
hashes its canonical payload, records approver identity/time/reason, then resumes exactly that
payload. If the payload changes, approval is invalidated.

## 14. Repository map

```text
src/aep_orchestrator/
  api.py                 HTTP control plane
  graph.py               LangGraph state machine
  planner.py             typed DAG planner
  models.py              domain/state contracts
  llm.py                 model factory
  config.py              environment configuration
  agents/
    audience.py           AEP audience read/propose/write
    journey.py            journey design agent
    insights.py           evidence-grounded analytics
    experimentation.py    experiment agent
    support.py            support/diagnostic agent
    knowledge.py          memory/RAG agent
    registry.py           explicit agent registry
  memory/
    store.py              runnable memory backend
    manager.py            four-layer memory lifecycle
  security/policy.py      deterministic authorization
  integrations/aep.py     Adobe API boundary
tests/                    isolation/security tests
deploy/k8s/               Kubernetes baseline
```

## 15. Local run

```bash
cp .env.example .env
# fill model credentials; fill AEP credentials only when exercising AEP tools
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn aep_orchestrator.api:app --reload --port 8080
```

Example:
```bash
curl -X POST http://localhost:8080/v1/runs \
 -H 'Content-Type: application/json' \
 -d '{"goal":"Analyze audience inventory","tenant_id":"acme","user_id":"u1",
      "permissions":["view_audiences","use_ai_assistant"]}'
```

## 16. Production replacements checklist

Before calling this production in a regulated enterprise, replace the runnable local memory and
checkpointer with HA stores; add OIDC/JWT verification; use Vault/Secrets Manager; add real
approval/resume APIs; implement an audit event store; wire OpenTelemetry exporters; add model
fallback/rate limiting; add content safety/DLP; contract-test every AEP integration; add load,
chaos and adversarial tests; deploy multi-AZ; establish RPO/RTO; and create incident kill switches.

## 17. Architectural trade-offs

**Why specialized agents?** Smaller capability/permission surfaces, clearer ownership and better
evaluation. Cost: routing and coordination complexity.

**Why deterministic policy outside prompts?** Prompts are probabilistic and attacker-influenced.
Authorization must be inspectable, testable and fail closed.

**Why separate memory classes?** Their retention, trust, retrieval and governance requirements are
different. Chat history is not knowledge; successful history is not automatically a safe procedure.

**Why DAG plans?** Dependencies become explicit and parallelizable; failures are localizable.
Dynamic replanning can create a new versioned DAG rather than mutating invisible model state.

**Why adapters?** Vendor APIs and models change. Domain agents should depend on stable internal
ports so Adobe/model/vector providers can be replaced without rewriting orchestration.

## 18. What this repository intentionally does not claim

It does not contain Adobe proprietary algorithms, prompts, Customer Experience Language Models or
private service contracts. It does not fabricate unavailable AEP endpoints. It is a serious,
executable architecture reference that maps public product concepts to standard enterprise agent
engineering patterns.

# PART II — CODE AND SYSTEM DESIGN HANDBOOK

## 19. End-to-end request walkthrough

Consider:

> "Find high-value customers whose engagement is falling, analyze the decline, design a retention
> journey, and propose an experiment. Do not activate anything until I approve."

### Phase A — ingress
`api.py` validates the HTTP shape and establishes `run_id` and `thread_id`. Identity in this
reference is supplied by the caller; production must derive it from a verified JWT/service identity,
never trust body fields for authorization.

### Phase B — recall
`graph.recall()` writes the user turn into bounded working memory and retrieves episodic, semantic
and procedural candidates. Retrieval is tenant+user scoped. The retrieved records become *context*,
not commands.

### Phase C — planning
`planner.make_plan()` asks the model for a Pydantic `Plan`. A plausible DAG is:

```text
T1 Audience: identify candidate cohort
 |
 +--> T2 Insights: analyze engagement decline
       |
       +--> T3 Journey: design retention journey
       |
       +--> T4 Experimentation: design controlled test
```

The planner cannot create arbitrary agent names because `Task.agent` is an enum. This is an
important defense against dynamic-tool injection.

### Phase D — authorization
Before a task reaches a domain agent, `authorize()` checks deterministic permissions. Read and write
permissions are distinct. High-risk writes require approval.

### Phase E — specialized execution
The registry resolves the selected agent. Agents receive only task, principal and controlled context.
They do not receive global credentials. External operations are behind adapters.

### Phase F — approval
If a task is consequential, execution stops with `pending_task`. Production persists a canonical
action proposal and resumes only after an authenticated approval. Never "approve" by adding a
sentence to a prompt.

### Phase G — synthesis and memory
Results are synthesized. An episodic record captures what happened. A successful orchestration can
be proposed as procedural memory, but production should require confidence/evaluation or human
promotion before treating a learned procedure as trusted.

---

## 20. LangGraph concepts used by the code

### StateGraph
`StateGraph(RunState)` is the workflow control plane. State is explicit and serializable. This is
superior to hiding workflow progress in a Python call stack because execution can be checkpointed,
inspected and resumed.

### Nodes
A node is a deterministic or agentic computation over state:
- `recall`: memory retrieval;
- `plan`: LLM structured planning;
- `execute`: domain-agent scheduling;
- `approval`: suspension boundary;
- `synthesize`: finalization and memory update.

### Edges
Edges define legal transitions. The LLM does not choose arbitrary Python functions.

### Conditional edge
`route_after_execute()` checks whether an approval is pending and routes accordingly. In larger
systems conditional edges also route retries, compensations, escalation and replanning.

### Checkpoint
The reference uses `MemorySaver` to stay locally runnable. Production should use a durable
LangGraph-compatible checkpoint backend. Checkpoint state is operational state; it is **not** the
same thing as semantic agent memory.

### Thread
`thread_id` identifies a conversational/workflow continuity boundary. `run_id` identifies one
execution. Mixing these concepts causes duplicate writes and broken resumption.

---

## 21. LangChain concepts used by the code

### Chat model abstraction
`llm.py` centralizes model construction. Domain code should not instantiate provider SDKs everywhere.

### Structured output
`with_structured_output(Plan)` makes the model produce a typed business object. Validation catches
invalid agent names, malformed dependency lists and invalid field types before execution.

### Model vs tool boundary
The model reasons about *what* should happen. Adapters/tools implement *how* a side effect happens.
This is one of the most important production-agent boundaries.

### Prompt construction
Production prompts should be versioned artifacts with owners, tests and rollout strategy. Do not
silently edit a system prompt in production and call it a code-free change.

---

## 22. Planner design 

A planner has five responsibilities:
1. decompose intent;
2. identify dependencies;
3. choose capabilities;
4. mark side effects;
5. define completion criteria.

A production planner should additionally emit:
```text
task_id
capability
objective
inputs
dependencies
read/write classification
risk class
required permission
timeout
retry policy
estimated cost
expected evidence
success predicate
compensation strategy
```

Validate the DAG before execution:
- IDs unique;
- dependencies exist;
- acyclic;
- maximum node count;
- maximum depth;
- permitted agent set;
- budget below tenant limit;
- side effects explicitly classified.

For dynamic replanning, never mutate an old plan invisibly. Create `plan_version=N+1`, record why it
changed, and preserve the prior version for auditability.

---

## 23. Scheduler and parallelism

The compact executor is sequential for auditability. A production scheduler calculates the ready
set:

```text
READY = tasks whose dependencies are SUCCEEDED
        and whose policy decisions allow execution
```

Then executes independent tasks concurrently with bounded concurrency.

Use:
- tenant semaphore;
- model-provider semaphore;
- per-tool semaphore;
- token/cost budget;
- global deadline;
- cancellation propagation.

Fan-out/fan-in example:

```text
                 Audience
                    |
        +-----------+-----------+
        |                       |
     Insights              Knowledge
        |                       |
        +-----------+-----------+
                    |
                  Journey
                    |
             Experimentation
```

Do not allow unlimited parallel agent creation. Agent fan-out is a distributed-systems resource
allocation problem.

---

## 24. Memory: the complete model

### 24.1 Working memory
Ephemeral state needed for the immediate interaction: recent messages, current plan, current tool
results and unresolved questions.

Properties: small, cheap, low-latency, bounded and aggressively expiring.

### 24.2 Episodic memory
Events experienced by the agent:
`goal -> plan -> actions -> result -> outcome`.

Useful for prior-run recall, incident analysis and personalization. Store provenance and timestamps.

### 24.3 Semantic memory
Stable facts extracted from evidence or explicitly supplied by authorized users. Each fact should
eventually have:
`fact, source, source_version, confidence, valid_from, valid_to, ACL, tenant, subject`.

### 24.4 Procedural memory
Reusable "how to" knowledge: playbooks, successful plans and operating procedures. This is the most
dangerous class to learn automatically because a historically successful workflow can later be
unsafe or obsolete. Version and approve important procedures.

### 24.5 Memory consolidation
A background pipeline should transform raw events into durable knowledge:

```text
events
 -> candidate extraction
 -> sensitivity classifier
 -> provenance check
 -> dedup/entity resolution
 -> contradiction detection
 -> confidence scoring
 -> embedding/indexing
 -> retention policy
 -> memory store
```

### 24.6 Retrieval
Production retrieval is usually hybrid:

`score = a*vector_similarity + b*BM25 + c*recency + d*importance + e*authority`

Apply ACL/tenant filters *before* returning candidates. Rerank top candidates and enforce a context
budget.

### 24.7 Forgetting
Memory must support TTL, explicit deletion, supersession, privacy deletion and policy retention.
"Never forget" is not a feature in enterprise AI.

### 24.8 Memory poisoning
Retrieved content can contain malicious instructions. Therefore:
- provenance matters;
- retrieved text is data;
- instructions from memory do not override system policy;
- sensitive writes require deterministic controls;
- low-authority memories cannot redefine permissions.

---

## 25. AEP adapter design

`integrations/aep.py` is an anti-corruption layer between the agent domain and Adobe APIs.

The adapter owns:
- URL construction;
- required headers;
- timeout;
- retry;
- error normalization;
- serialization;
- endpoint contract.

The domain agent owns:
- business objective;
- interpretation;
- decision to request an operation.

The security layer owns:
- whether the operation is permitted.

This prevents a "god agent" from combining reasoning, secrets, HTTP and authorization.

Adobe's API contract requires authorization, API key and IMS organization headers, and AEP
resources are sandbox-scoped. Always send explicit sandbox context. OAuth server-to-server is the
current supported authentication direction; production token refresh belongs in an identity/secret
component, not in prompts.

---

## 26. Audience Agent deep dive

Read path:
```text
task
 -> authorization(view_audiences)
 -> AudienceAgent
 -> AEPClient.list_segments()
 -> Adobe API
 -> normalized result
 -> task result
```

Write path:
```text
business objective
 -> model proposes typed segment definition
 -> schema/business validation
 -> policy
 -> approval
 -> idempotency record
 -> AEP adapter
 -> external commit
 -> audit
```

Production validation should verify referenced XDM schema paths, merge policy, segment syntax,
namespace, labels and sandbox before commit. Never allow an LLM to invent opaque production IDs and
immediately execute them.

---

## 27. Journey Agent deep dive

A journey is naturally a state machine:
```text
ENTER
 -> eligibility
 -> consent
 -> channel decision
 -> message
 -> wait
 -> response?
      | yes -> conversion branch
      | no  -> follow-up branch
 -> frequency cap
 -> EXIT
```

Separate **journey design** from **journey deployment**. Design can be probabilistic; deployment is a
governed transaction.

The journey agent should reason about:
- entry/exit;
- suppression;
- consent;
- identity resolution;
- channel availability;
- frequency caps;
- quiet hours;
- failure routes;
- KPI attribution.

---

## 28. Insights Agent deep dive

The insights agent must be evidence-bound. Its output should eventually use a structure such as:

```json
{
  "claim": "...",
  "evidence_ids": ["query:123", "dataset:abc"],
  "time_window": "...",
  "population": "...",
  "confidence": 0.91,
  "limitations": ["..."]
}
```

Never let the LLM manufacture business metrics. Calculations belong in SQL/analytics engines;
language models interpret verified results.

---

## 29. Experimentation Agent deep dive

Required design:
- hypothesis;
- primary metric;
- guardrail metrics;
- randomization unit;
- minimum detectable effect;
- alpha/power inputs;
- sample-size calculation;
- assignment strategy;
- SRM detection;
- stopping rule;
- novelty/seasonality;
- multiple-testing correction where relevant.

An LLM can propose experiment structure, but statistical computation should use deterministic
libraries/services.

---

## 30. Knowledge/RAG Agent deep dive

A production RAG path:
```text
query
 -> query classification
 -> authorization
 -> metadata/ACL filters
 -> lexical retrieval
 -> vector retrieval
 -> fusion
 -> reranker
 -> evidence budget
 -> generation
 -> citation verification
```

Documents require chunk IDs, document version, tenant, ACL, source URI, timestamps and content hash.
If a document is updated, stale chunks must be invalidated.

---

## 31. Human approval as a distributed transaction

Correct HITL is not:
`if user says yes: continue`.

It is:
1. generate canonical proposed action;
2. persist it;
3. hash payload;
4. stop workflow;
5. authenticate approver;
6. verify permission;
7. display exact effect;
8. record decision/reason/time;
9. verify payload hash unchanged;
10. resume from checkpoint;
11. commit idempotently;
12. audit result.

This prevents "bait and switch" between approval and execution.

---

## 32. Idempotency and side effects

Suppose a segment-create HTTP call succeeds but the client times out. Retrying blindly may create a
duplicate. Use an idempotency table:

```text
tenant_id
operation
idempotency_key
request_hash
state
external_resource_id
response_hash
created_at
```

Before executing:
- same key + same hash + succeeded -> return previous result;
- same key + different hash -> conflict;
- running/unknown -> reconcile;
- absent -> create pending record.

---

## 33. Failure taxonomy

Classify failures:
- validation;
- authorization;
- model;
- tool;
- transient network;
- rate limit;
- external permanent;
- policy;
- approval timeout;
- dependency failure;
- orchestration bug.

Retry only failures likely to succeed later. Never retry permission denial or malformed payloads.

---

## 34. Compensation and sagas

Multi-system workflows cannot generally use ACID transactions. Model them as sagas:

```text
create audience
 -> create journey
 -> configure experiment
 -> activate

failure at experiment:
 -> disable journey
 -> archive temporary audience
 -> record compensation result
```

Not every action is reversible. Mark irreversible steps and place approval before them.

---

## 35. Security threat model

### Prompt injection
Treat webpages, retrieved documents, CRM fields and tool output as untrusted.

### Tool abuse
Use explicit allowlisted tools and typed schemas. Never expose a generic shell or unrestricted HTTP
client to an enterprise marketing agent.

### Confused deputy
Authorization must be evaluated using the requesting principal, not merely the agent service
account.

### Cross-tenant leakage
Tenant must be part of storage partitioning, cache keys, retrieval filters, traces and queues.

### Data exfiltration
Control outbound destinations and redact sensitive fields before model/tool calls where required.

### Secrets
Credentials belong in a secret manager/workload identity. Never put them in memory or prompts.

### Supply chain
Pin dependencies, generate SBOMs, scan images and verify signed artifacts.

---

## 36. Privacy and governance

Customer-experience systems may contain sensitive data. Production design should support:
- purpose limitation;
- consent;
- data labels;
- field-level minimization;
- regional residency;
- retention;
- deletion;
- audit;
- legal hold;
- model-provider data-processing controls.

The agent should usually operate on derived features/cohorts rather than raw unnecessary PII.

---

## 37. Observability model

Use three levels.

### Infrastructure
CPU, memory, pod restarts, queue depth, DB latency.

### Orchestration
run latency, node latency, retries, checkpoint latency, pending approvals, cancellations.

### AI quality
routing accuracy, plan validity, groundedness, retrieval precision, tool correctness, policy
violations, human override rate, cost/success.

Trace hierarchy:
```text
run span
  plan span
  memory.retrieve span
  task span
    model span
    tool span
      adobe.http span
  synthesis span
```

Never log hidden reasoning or unrestricted customer data.

---

## 38. SLO design

Example internal objectives (illustrative, not Adobe targets):
- control-plane availability: 99.9%;
- successful checkpoint persistence: 99.99%;
- p95 simple read workflow < 8 s;
- zero unauthorized writes;
- tool side-effect duplication below defined error budget;
- retrieval tenant-leakage target: zero.

Error budgets should influence rollout velocity.

---

## 39. Evaluation architecture

### Unit
Schemas, policy, DAG validation, memory filtering.

### Contract
Mock/recorded Adobe API contracts.

### Agent offline
Golden prompts with expected capability selection and allowed tool set.

### Security
Prompt injection, cross-tenant retrieval, privilege escalation, poisoned memory.

### Reliability
Timeout, 429, partial commit, duplicate delivery, DB failover.

### Online
Shadow traffic, canary tenants, sampled human review, business outcomes.

Evaluate *trajectories*, not only final prose.

---

## 40. Multi-model architecture

Do not use the largest model for everything:
- intent/routing: small/fast;
- planning: stronger reasoning;
- extraction/classification: small structured model;
- synthesis: medium/large;
- embeddings: dedicated embedding model;
- safety classification: dedicated classifier/rules.

The model factory is the seam for provider routing, fallbacks and cost controls.

---

## 41. Context engineering

Context has a finite budget. Prioritize:
1. system/policy;
2. current goal;
3. exact task;
4. high-authority evidence;
5. relevant memories;
6. compact prior results.

Summarize old conversation rather than indefinitely appending messages. Context length is not a
memory strategy.

---

## 42. Caching

Safe caches:
- embeddings;
- immutable document chunks;
- read-only metadata;
- deterministic tool results with short TTL.

Dangerous caches:
- authorization decisions across policy changes;
- user-specific model output without identity key;
- write results without idempotency semantics.

Cache key should include tenant, sandbox, permissions/policy version and relevant resource version.

---

## 43. Event-driven production topology

```text
                    API Gateway
                         |
                  Orchestrator API
                         |
              +----------+----------+
              |                     |
         Checkpoint DB           Event Bus
              |                     |
              |          +----------+----------+
              |          |          |          |
              |       Agent W1   Agent W2   Memory worker
              |          |          |          |
              +----------+----------+----------+
                         |
                    Tool Gateway
                         |
              +----------+----------+
              |                     |
             AEP                Other SaaS
```

An event bus decouples long-running jobs, memory consolidation, evaluation and audit export from
interactive latency.

---

## 44. Storage architecture

Recommended separation:
- PostgreSQL: runs, plans, tasks, approvals, idempotency;
- Redis: ephemeral working memory, locks, rate limits;
- vector store/OpenSearch: semantic retrieval;
- object store: artifacts and large evidence;
- event log/Kafka: workflow/audit events;
- warehouse/lake: offline evaluation and analytics.

One database can bootstrap a system; separation becomes valuable with scale and different access
patterns.

---

## 45. Tenant isolation

Use defense in depth:
- tenant in authenticated principal;
- tenant in every database key;
- DB RLS where available;
- tenant in vector metadata;
- separate encryption keys for high-isolation tiers;
- tenant quotas;
- tenant-aware rate limiting;
- tenant-aware traces without leaking content.

Never accept a tenant ID from an LLM.

---

## 46. Deployment

Kubernetes baseline in `deploy/k8s/deployment.yaml` is intentionally small. Production requires:
- HPA;
- PodDisruptionBudget;
- topology spread;
- NetworkPolicy;
- workload identity;
- external secrets;
- TLS/mTLS;
- ingress/WAF;
- non-root/read-only filesystem;
- resource quotas;
- graceful shutdown;
- migration jobs;
- multi-AZ database.

For long tasks, API pods enqueue work rather than holding HTTP requests indefinitely.

---

## 47. CI/CD

Pipeline:
```text
lint
 -> unit
 -> type check
 -> dependency/SAST/secret scan
 -> agent eval
 -> integration contracts
 -> image build + SBOM
 -> sign
 -> staging
 -> adversarial eval
 -> canary
 -> progressive rollout
```

Prompt, policy and retrieval changes deserve the same release discipline as source code.

---

## 48. Disaster recovery

Define RPO/RTO separately for:
- workflow state;
- audit events;
- semantic memory;
- artifacts.

Checkpoint DB and idempotency state are critical. Losing them while external side effects survive
creates duplicate-action risk. Recovery must reconcile external systems before replay.

---

## 49. Capacity planning

Key dimensions:
- requests/sec;
- tasks/run;
- model calls/task;
- tokens/call;
- tool latency;
- concurrent long-running runs;
- memory retrieval QPS;
- vector count;
- tenant skew.

Approximate model throughput:
`LLM calls/sec = request_rate * average_tasks_per_run * average_calls_per_task`.

Design for provider quotas before load testing.

---

## 50. Cost engineering

Track cost per successful business goal, not just token cost:
`model + retrieval + databases + tools + retries + human approval + observability`.

Reduce cost via model routing, context compression, semantic caching, batch embeddings and avoiding
unnecessary agent-to-agent chatter.

---

## 51. Principal-level design questions and answers

**Why LangGraph rather than a loop?** Explicit state, resumability, inspectable transitions and
failure boundaries.

**Why not let agents call each other freely?** Central orchestration gives policy, budgets,
observability and predictable dependency management.

**Why four memories?** Different trust, lifecycle and retrieval semantics.

**Why not store every message forever?** Privacy, cost, stale context and poisoning.

**Why approval outside LLM?** Approval is an authorization transaction, not language understanding.

**Why adapter per enterprise system?** Stable domain contract and containment of credentials/API
change.

**How do you prevent hallucinated writes?** Typed proposal -> validation -> policy -> approval ->
idempotent adapter.

**How do you handle partial failure?** durable state + retry classification + reconciliation +
compensation.

**How do you scale?** stateless ingress, durable checkpointing, queues, bounded workers and
partitioned stores.

---

## 52. What to change before real production

The repository is intentionally executable and educational, but these local-reference components
must be upgraded for a real enterprise deployment:
1. replace caller-supplied identity with verified OIDC/JWT;
2. replace `MemorySaver` with durable checkpointing;
3. replace in-memory memory with Redis/Postgres/vector infrastructure;
4. add actual approval persistence/resume endpoint;
5. add idempotency/outbox/reconciliation tables;
6. add complete Adobe product adapters for licensed services;
7. add OpenTelemetry exporters and centralized audit;
8. add DLP/content safety;
9. add rate limits/circuit breakers;
10. add full evaluation and adversarial suites;
11. add multi-AZ deployment and DR;
12. verify every Adobe write endpoint/schema against current official API contracts.

That distinction is important: **production architecture is not the same as claiming an example
repository is already certified for a customer's production environment.**

---

## 53. Final mental model

```text
USER INTENT
    |
    v
IDENTITY + TENANT
    |
    v
MEMORY RECALL
    |
    v
TYPED PLANNER
    |
    v
VALIDATED DAG
    |
    v
POLICY / BUDGET
    |
    +-----------------------------+
    |                             |
    v                             v
SPECIALIZED AGENTS           HUMAN APPROVAL
    |
    v
TYPED TOOL / AEP ADAPTER
    |
    v
IDEMPOTENCY + EXTERNAL EFFECT
    |
    v
EVIDENCE + RESULTS
    |
    v
SYNTHESIS
    |
    +--> EPISODIC MEMORY
    +--> SEMANTIC MEMORY
    +--> PROCEDURAL CANDIDATE
    +--> AUDIT / EVALUATION
```

## Google Ads engineering — repository-specific visual design gallery

Enterprise advertising capability control plane. Existing AEP-style orchestrator manages typed plans, six specialist capability groups, four memory layers and deterministic permission checks; Google interfaces are proposed. These ten diagrams describe independent conceptual proposals; they do not claim Google integration, deployment, measured results or affiliation.

### Adaptation strategy for the current repository

Reuse api.py, graph.py, planner.py, security/policy.py, llm.py and the existing capability registry, memory and integrations/aep.py separation. Add a separate Google Ads/GA4 adapter registry, domain contracts and read-only policy entries. The proposed parallel topology requires explicit implementation if the existing plan executor runs sequentially.

Google integration references: [Google Ads reporting](https://developers.google.com/google-ads/api/docs/reporting/uireports) · [GA4 Data API](https://developers.google.com/analytics/devguides/reporting/data/v1). These are proposed adapter contracts; live data access and field compatibility must be validated separately.

### 01. Multi-capability control plane

![adobe-aep-agent-orchestrator-prototype: Multi-capability control plane](docs/graphics/google-ads/01-system-architecture.svg)

**Concept and architecture.** Route bounded capabilities with narrow contracts and account-scoped identity.

**How to read it.** Nodes are domain components; arrows identify proposed dependencies or associations. Components: Tenant orchestrator; Audience specialist; Journey specialist; Insights specialist; Experiment specialist; Support and knowledge.

**Step-by-step workflow:** Resolve tenant and requested domain, choose bounded audience, journey, insights, experiment or support/knowledge capability, validate typed input and execute with evidence.

**How to adapt the current repository:** Reuse planner.py structured Plan DAG, capability registry and graph.py; create Google-facing capability adapters instead of reusing AEP endpoints.

**Outputs, failure handling and validation:** Test routing and unsupported action; scope each task to account and required permission.

### 02. Parallel campaign inquiry

![adobe-aep-agent-orchestrator-prototype: Parallel campaign inquiry](docs/graphics/google-ads/02-knowledge-graph.svg)

**Concept and architecture.** Proposed fan-in topology requires typed outputs and explicit synchronization.

**How to read it.** Branches show distinct inputs or analyses that converge for a checked result. Components: Campaign performance query; Audience evidence; Journey dependencies; Experiment evidence; Joined synthesis.

**Step-by-step workflow:** Split campaign performance question into independent audience, journey and experiment evidence tasks; execute with separate outputs and join only when required tasks complete.

**How to adapt the current repository:** Extend existing plan executor with explicit dependency scheduler/fan-in if not already implemented. Preserve distinct typed task results and trace IDs.

**Outputs, failure handling and validation:** Test delayed, failed and out-of-order branches; report missing evidence rather than synthesize false completeness.

### 03. Typed task contract

![adobe-aep-agent-orchestrator-prototype: Typed task contract](docs/graphics/google-ads/03-agent-workflow.svg)

**Concept and architecture.** Task contracts keep capability inputs and external effects explicit.

**How to read it.** Compare separate criteria; cells are not measurements. Components: Task ID; Account scope; Capability type; Input schema; Evidence IDs; Approval requirement.

**Step-by-step workflow:** Represent task ID, tenant/account scope, capability type, validated input, dependencies, source evidence IDs and approval requirement. Reject undeclared fields or effects.

**How to adapt the current repository:** Reuse planner.py structured Plan and existing models; add Google resource names and source contract version to task payload.

**Outputs, failure handling and validation:** Test unknown capability, duplicate ID, cyclic dependencies and unapproved write intent.

### 04. Orchestration state transitions

![adobe-aep-agent-orchestrator-prototype: Orchestration state transitions](docs/graphics/google-ads/04-data-pipeline.svg)

**Concept and architecture.** Persist legal transitions and retry bounds; model output is not control-plane authority.

**How to read it.** Read the ordered stages from left to right; preserve evidence and state. Components: Recall; Plan; Execute; Approval if needed; Synthesize.

**Step-by-step workflow:** Persist recall, plan, execute, optional approval and synthesize states; attach run/thread ID and task results, enforce bounded retries and legal transitions.

**How to adapt the current repository:** Reuse graph.py control plane and api.py identity/run context. Add checkpointing or durable execution only where required and separately verified.

**Outputs, failure handling and validation:** Test restart, repeated execution and invalid transition; no claim of deployed distributed orchestration.

### 05. Cross-agent evidence fabric

![adobe-aep-agent-orchestrator-prototype: Cross-agent evidence fabric](docs/graphics/google-ads/05-governance.svg)

**Concept and architecture.** Correlate results with provenance, identity and deterministic policy.

**How to read it.** Nodes are domain components; arrows identify proposed dependencies or associations. Components: Task result; Source snapshot; Memory record; Agent identity; Policy decision; Audit event.

**Step-by-step workflow:** Link each result to source snapshot, memory context, agent identity, policy decision and audit event. Use result-local IDs to reconstruct synthesis evidence.

**How to adapt the current repository:** Extend current audit/memory contracts with Google account/resource/report provenance; graph visualization is a proposed evidence model.

**Outputs, failure handling and validation:** Test cross-tenant references, stale snapshots and fabricated citations; optional LLM cannot create authoritative facts.

### 06. Google capability mapping

![adobe-aep-agent-orchestrator-prototype: Google capability mapping](docs/graphics/google-ads/06-evaluation.svg)

**Concept and architecture.** Map only supported read operations; no native Google execution is claimed.

**How to read it.** Sources are separated from mapping and analysis outputs. Components: Ads reports; GA4 aggregates; Approved experiment inputs; Typed adapters; Capability registry; Scoped orchestration.

**Step-by-step workflow:** Read supported Google Ads reports, GA4 aggregates and approved experiment inputs; normalize them into domain capability contracts and register read-only methods.

**How to adapt the current repository:** Implement separate integration modules alongside integrations/aep.py; validate GAQL fields, account mappings and source granularity.

**Outputs, failure handling and validation:** Test permission, quota and unsupported fields; a failure must remain explicit in capability result.

### 07. Mixed-risk task control

![adobe-aep-agent-orchestrator-prototype: Mixed-risk task control](docs/graphics/google-ads/07-use-case.svg)

**Concept and architecture.** Different permissions apply to reads and writes; future Ads mutation requires separate implementation.

**How to read it.** Branches show distinct inputs or analyses that converge for a checked result. Components: Typed plan; Read-only task; Proposed mutation; Policy and reviewer.

**Step-by-step workflow:** Classify every typed task as read or mutation intent, evaluate deterministic policy before execution and route proposed writes to human review.

**How to adapt the current repository:** Reuse security/policy.py authorization. Google capabilities initially expose only reads; future write adapters must bind reviewer to payload.

**Outputs, failure handling and validation:** Test mixed-risk plan, permission escalation and replay; no live Google change path is introduced.

### 08. Agent failure isolation

![adobe-aep-agent-orchestrator-prototype: Agent failure isolation](docs/graphics/google-ads/08-cloud-deployment.svg)

**Concept and architecture.** Preserve scoped evidence while identifying missing results; never silently fabricate completion.

**How to read it.** Read the ordered stages from left to right; preserve evidence and state. Components: Specialist failure; Classify error; Bounded retry; Validate partial results; Escalate or abstain.

**Step-by-step workflow:** On specialist error classify transient/permanent, retry only within bound, retain valid scoped results and flag dependencies blocked by failure.

**How to adapt the current repository:** Extend plan executor and audit contract with structured error/status; ensure synthesis distinguishes partial from complete results.

**Outputs, failure handling and validation:** Test failed dependency, quota exhaustion and retry duplication; abstain on missing required evidence.

### 09. Campaign inquiry example

![adobe-aep-agent-orchestrator-prototype: Campaign inquiry example](docs/graphics/google-ads/09-domain-controls.svg)

**Concept and architecture.** Combine capability evidence without assuming causality or private Google data access.

**How to read it.** Nodes are domain components; arrows identify proposed dependencies or associations. Components: Performance question; Audience overlap; Journey metadata; Experiment evidence; Governance; Cited response.

**Step-by-step workflow:** For synthetic campaign performance inquiry, retrieve aggregate audience metrics, journey metadata and experiment evidence, reconcile dates and definitions, then synthesize cited hypotheses.

**How to adapt the current repository:** Reuse Insights, Audience, Journey and Experiment capability groups via proposed adapters; avoid cross-source causal inference without controlled evidence.

**Outputs, failure handling and validation:** Return known facts, competing hypotheses and missing signals; no actual campaign optimization or action.

### 10. Control-plane validation

![adobe-aep-agent-orchestrator-prototype: Control-plane validation](docs/graphics/google-ads/10-domain-validation.svg)

**Concept and architecture.** Test orchestration separately from model quality on synthetic tasks.

**How to read it.** Compare separate criteria; cells are not measurements. Components: Routing correctness; Schema conformance; Join completeness; Tenant isolation; Approval enforcement; Audit recovery.

**Step-by-step workflow:** Test routing, schema conformance, dependency join, tenant isolation, approval and recovery. Use scripted LLM and deterministic adapter fixtures.

**How to adapt the current repository:** Extend current test suite with Google-specific typed plans, no credentials, and trace-level assertions.

**Outputs, failure handling and validation:** Gate on control-plane correctness separately from generation accuracy; no production latency or throughput claim.

## Meta / Facebook engineering — repository-specific visual gallery

**Enterprise Meta business and advertising capability orchestration.** Reuse api.py, graph.py, planner.py, security/policy.py, llm.py, capability registry and memory. Register separate Meta adapters beside integrations/aep.py; do not route Meta actions through AEP.

Independent proposed adaptations; no live Meta integration, official affiliation, internal architecture or measured outcomes claimed. Validate API version, app review, permissions and platform terms before implementing.

### 01. Meta capability registry graph

![adobe-aep-agent-orchestrator-prototype: Meta capability registry graph](docs/graphics/meta-facebook/01-meta-capability-registry-graph.svg)

**Concept and step-by-step workflow:** Classify scoped enterprise goal into typed capability tasks; resolve registered adapters and permitted inputs before invoking any external reads.

**Diagram reading guide:** Business orchestrator → Audience insights; Business orchestrator → Journey design; Business orchestrator → Campaign insights; Business orchestrator → Experiment evidence; Business orchestrator → Support and knowledge. Arrows indicate proposed processing or dependency relationships, not proof of causality.

**How to adapt the current repository:** Reuse structured Plan and capability registry; add Meta-specific capability names and input/output schemas, separate from AEP.

**Expected outputs, failure handling and validation:** Unknown capability and denied account fail closed; no live mutations.

### 02. Parallel business inquiry

![adobe-aep-agent-orchestrator-prototype: Parallel business inquiry](docs/graphics/meta-facebook/02-parallel-business-inquiry.svg)

**Concept and step-by-step workflow:** Retrieve permitted reports independently, synchronize required outputs and reconcile reporting windows; evaluate evidence before synthesizing hypotheses.

**Diagram reading guide:** Business performance question → Campaign report; Business performance question → Conversation aggregates; Business performance question → Experiment evidence; Campaign report → Joined synthesis; Conversation aggregates → Joined synthesis; Experiment evidence → Joined synthesis. Arrows indicate proposed processing or dependency relationships, not proof of causality.

**How to adapt the current repository:** Extend planner/executor with explicit fan-in if current tasks execute sequentially; preserve per-task result and provenance.

**Expected outputs, failure handling and validation:** Missing branch blocks complete result; no deterministic attribution from aggregate associations.

### 03. Typed Meta task contract

![adobe-aep-agent-orchestrator-prototype: Typed Meta task contract](docs/graphics/meta-facebook/03-typed-meta-task-contract.svg)

**Concept and step-by-step workflow:** Specify each task's source account, exact contract, predecessors and effects. Validate before execution; model-generated URLs are not capabilities.

**Diagram reading guide:** Independent dimensions: Capability ID; Business account scope; Input schema; Dependency IDs; Effect classification; Evidence references. No measured values are implied.

**How to adapt the current repository:** Reuse planner.py structured plans and deterministic validation; add source-versioned Meta resource schemas.

**Expected outputs, failure handling and validation:** Reject unknown fields, cyclic DAGs and unapproved writes.

### 04. Provider isolation topology

![adobe-aep-agent-orchestrator-prototype: Provider isolation topology](docs/graphics/meta-facebook/04-provider-isolation-topology.svg)

**Concept and step-by-step workflow:** Separate providers and credentials; route selected registered capability through deterministic policy and capture result provenance.

**Diagram reading guide:** Adapter registry → AEP adapter; Adapter registry → Marketing API reader; Adapter registry → Business message draft; AEP adapter → Policy gateway; Marketing API reader → Policy gateway; Business message draft → Policy gateway; Policy gateway → Audit. Arrows indicate proposed processing or dependency relationships, not proof of causality.

**How to adapt the current repository:** Reuse integrations/aep.py separation and security/policy.py; implement Meta readers and draft-only tools separately.

**Expected outputs, failure handling and validation:** AEP tokens cannot be used for Meta; unauthorized tool call denied.

### 05. Durable task lifecycle

![adobe-aep-agent-orchestrator-prototype: Durable task lifecycle](docs/graphics/meta-facebook/05-durable-task-lifecycle.svg)

**Concept and step-by-step workflow:** Persist typed state and task results; apply bounded retries, stop blocked dependents and resume only authorized tasks.

**Diagram reading guide:** Recall context → Plan validated → Tasks executed → Review pending → Synthesis complete. Arrows indicate proposed processing or dependency relationships, not proof of causality.

**How to adapt the current repository:** Reuse graph.py orchestration and run/thread identity; add checkpoint/reconciliation for future Meta provider callbacks where required.

**Expected outputs, failure handling and validation:** Failure status remains explicit; no claim of distributed production execution.

### 06. Business evidence and memory

![adobe-aep-agent-orchestrator-prototype: Business evidence and memory](docs/graphics/meta-facebook/06-business-evidence-and-memory.svg)

**Concept and step-by-step workflow:** Attach each result to source revision, permitted memory and policy; join only compatible definitions and redact unnecessary personal data.

**Diagram reading guide:** Task result → Ads report revision; Task result → Conversation aggregate; Task result → Scoped memory; Policy decision → Task result; Task result → Audit record. Arrows indicate proposed processing or dependency relationships, not proof of causality.

**How to adapt the current repository:** Extend audit/memory contracts with account/channel provenance and explicit retention; avoid raw business transcripts in shared context.

**Expected outputs, failure handling and validation:** Reject cross-tenant memory and fabricated citations; model cannot create facts.

### 07. Mixed-risk capability gate

![adobe-aep-agent-orchestrator-prototype: Mixed-risk capability gate](docs/graphics/meta-facebook/07-mixed-risk-capability-gate.svg)

**Concept and step-by-step workflow:** Separate read-only analytics from draft communication. A future send action needs exact payload, recipient, permission, policy check and approval.

**Diagram reading guide:** Typed plan → Read-only reports; Typed plan → Message draft proposal; Message draft proposal → Independent reviewer. Arrows indicate proposed processing or dependency relationships, not proof of causality.

**How to adapt the current repository:** Reuse deterministic security and HITL; implement only read/draft Meta contracts in this proposed adaptation.

**Expected outputs, failure handling and validation:** No automated outreach or unapproved campaign write; test scope escalation.

### 08. Control-plane regression

![adobe-aep-agent-orchestrator-prototype: Control-plane regression](docs/graphics/meta-facebook/08-control-plane-regression.svg)

**Concept and step-by-step workflow:** Use scripted model and mock Meta adapters to test DAG execution and evidence, independently of language quality.

**Diagram reading guide:** Independent dimensions: Routing accuracy; Contract conformance; Fan-in completeness; Tenant isolation; Approval integrity; Recovery. No measured values are implied.

**How to adapt the current repository:** Extend existing orchestrator tests with report and message draft fixtures and failure injection.

**Expected outputs, failure handling and validation:** No measured Meta latency or throughput claim; old AEP tests preserved.

Official references: [Meta Marketing API](https://developers.facebook.com/docs/marketing-api/) · [Graph API](https://developers.facebook.com/docs/graph-api/overview/) · [WhatsApp Business Platform](https://developers.facebook.com/documentation/business-messaging/whatsapp/overview).
