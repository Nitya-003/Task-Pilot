# TaskPilot Architecture

## 1. Architectural Principles

TaskPilot is structured around a strict **separation of concerns** so each cognitive and operational stage can be developed, tested, and swapped independently:

1. **AI / Intent Parsing (`app/ai`)**: Interprets natural language into structured, typed sub-tasks (`ParsedTask`). Never touches the filesystem directly.
2. **Planning (`app/planner`)**: Converts sub-tasks and their dependencies into a **NetworkX Directed Acyclic Graph (DAG)**, validates acyclic ordering, and yields an ordered `ExecutionPlan`.
3. **Execution (`app/executor`)**: Executes discrete file/folder actions inside a sandboxed `WORKSPACE_ROOT`, with dry-run support and structured step telemetry.
4. **Verification (`app/verifier`)**: Evaluates explicit post-conditions (existence, file counts, non-destructive constraints) independently of the executor.
5. **Persistence (`app/db`)**: Records task runs, plan graphs, step outcomes, and verification reports in SQLite.

## 2. End-to-End Pipeline

```text
User Instruction (UI)
        │
        ▼
[1. AI / IntentParser]  ──►  List[ParsedTask] + dependency hints
        │                     (Rule-based MVP or LLMProvider adapter)
        ▼
[2. NetworkX DAGPlanner] ──►  ExecutionPlan (topological order + graph edges)
        │
        ▼
[3. Safe File Executor]  ──►  List[StepResult] (confined to WORKSPACE_ROOT)
        │
        ▼
[4. Post-Condition Verifier] ──► VerificationReport (passed / failed checks)
        │
        ▼
[5. SQLite Store + React UI]
```

## 3. Preparing for Future LLM Integration

The `app/ai/` layer exposes an abstract `IntentParser` interface (`app/ai/base.py`):

- **`RuleBasedIntentParser`** (MVP): Uses deterministic pattern matching and slot extraction to decompose common file/folder commands (e.g., *"Create a Reports folder and move all PDFs from Downloads into it"*).
- **`LLMIntentAdapter`** (Future): Implements the exact same `parse(instruction: str, context: WorkspaceContext) -> IntentParseResult` contract using structured JSON output (via OpenAI, Gemini, or local Ollama).

Because the Planner, Executor, and Verifier only depend on Pydantic schemas (`ParsedTask`, `PlanStep`), swapping from rule-based parsing to an LLM requires **zero changes** downstream.

## 4. Safety & Sandbox Model (MVP)

Desktop automation carries real risk if unrestricted. TaskPilot enforces three guardrails:

- **Workspace Confinement (`app/executor/safety.py`)**: Every resolved path is checked via `Path.resolve()` to guarantee it resides inside `TASKPILOT_WORKSPACE_ROOT`. Path traversal (`..`) or absolute escapes are rejected before execution.
- **Dry-Run Mode**: Plans can be simulated first (`dry_run=True`), returning intended actions without modifying files.
- **Plan-Before-Execute Flow**: `POST /api/tasks/plan` generates and persists the DAG plan for user review in the React UI before `POST /api/tasks/{id}/execute` runs it.

## 5. Database Schema Overview (SQLite)

- `task_runs`: `id`, `instruction`, `status`, `ai_provider`, `dry_run`, `created_at`, `completed_at`
- `plan_steps`: `id`, `task_run_id`, `step_key`, `action`, `params_json`, `depends_on_json`, `order_index`, `status`
- `action_logs`: `id`, `task_run_id`, `step_key`, `message`, `success`, `details_json`, `created_at`
- `verification_reports`: `id`, `task_run_id`, `passed`, `checks_json`, `summary`, `created_at`

## 6. Frontend Modularity (`frontend/src/`)

- `types/task.ts`: Shared TypeScript contracts aligned with FastAPI Pydantic schemas.
- `services/api.ts`: Single typed HTTP client layer talking to `/api/*` (proxied to FastAPI in dev).
- `components/tasks/`: Focused UI components for instruction entry, DAG step visualization, execution timeline, verification summary, and run history.
