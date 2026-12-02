# TaskPilot

**TaskPilot** is an explainable, verification-driven AI desktop agent for safe file and folder automation. It accepts natural-language instructions, decomposes them into structured sub-tasks, constructs a dependency-aware Directed Acyclic Graph (DAG) and semantic network using NetworkX, executes real filesystem actions inside a strictly confined sandbox workspace, verifies post-conditions on disk, and persists full audit logs in SQLite.

---

## Problem Statement

Modern desktop users frequently perform repetitive multi-step file organization, project scaffolding, and document sorting tasks. Meanwhile, many LLM-based desktop agents execute opaque shell commands or unrestricted scripts directly on the host filesystem, creating serious safety, explainability, and reliability risks:

1. **Unverified execution**: Agents report success without checking whether files actually landed in the intended directories.
2. **Unsafe system access**: Unrestricted command execution exposes host directories outside the user's intended project folder.
3. **Opaque planning**: Users cannot inspect task dependencies, preconditions, or safety constraints before execution begins.
4. **No recovery loop**: When a folder is missing or a file has moved inside the workspace, naive pipelines crash instead of reassessing state.

**TaskPilot** addresses these gaps by decoupling **Natural Language Understanding (NLU)**, **DAG & Semantic Network Planning**, **Controlled Action Execution**, **Failure Recovery**, and **Post-Condition Verification** behind strict workspace confinement.

---

## Key Features

- **Natural Language Understanding & Task Decomposition**:
  - Splits multi-clause natural-language commands into atomic executable tasks.
  - Extracts structured entities (`folder`, `file`, `pattern`) and safety/precondition constraints (`workspace_confinement`, `requires_approval`, `precondition`).
  - Supports configurable LLM providers (`openai`, `gemini`, `ollama`) with automatic deterministic fallback (`rule_based`) when offline or unconfigured.
- **Dynamic Semantic Network (NetworkX)**:
  - Builds a `networkx.DiGraph` per task run linking `User Intent`, `Task`, `Action`, `Folder`, `File`, and `Constraint` nodes with typed edges (`decomposes_to`, `performs`, `depends_on`, `targets`, `produces`, `constrained_by`).
  - Computes real graph centrality, in/out degrees, DAG validity, topological order, and critical path.
- **Intelligent DAG Planner & Precondition Validator**:
  - Automatically infers producer-consumer and inspect-before-mutate dependencies across steps.
  - Rejects cyclic dependencies and validates all paths, parameters, and source preconditions before execution.
- **Controlled Real File & Folder Automation**:
  - `list_dir`, `create_folder`, `create_file`, `write_file` (`create`, `append`, `overwrite`), `read_file`, `detect_file_type`, `move_file`, `copy_file`, `rename_file`, `delete_file`, and `organize_by_extension`.
  - Magic-byte signature detection (PDF, PNG, JPEG, GIF, ZIP/Office Open XML, GZIP, SQLite, MP3, WAV) + UTF-8/JSON inspection + extension mismatch flagging.
- **Safety Guardrails**:
  - Strict confinement to `TASKPILOT_WORKSPACE_ROOT` (blocks `..` traversal, absolute/drive-qualified/UNC paths, null bytes, and escaping symlinks).
  - Zero shell command execution (`subprocess`/`os.system` are never used).
  - Explicit user approval (`POST /api/tasks/{id}/approve`) required before destructive operations (`delete_file`, file overwrites).
- **Post-Condition Verification & Failure Recovery**:
  - `TaskVerifier` checks actual filesystem state after execution (directory creation, file contents, byte-size matching, relocation, removal, category folders).
  - `FailureRecoveryService` reassesses workspace state on recoverable errors (e.g., `relocated_missing_source`, `create_missing_parent`) without ever bypassing security boundaries.
- **SQLite Persistence & Interactive React Dashboard**:
  - Persists runs, steps, action logs, semantic networks, recovery attempts, and verification reports in SQLite.
  - Features 7 synchronized views (Dashboard, Task Workspace, Semantic Network Explorer, Execution Planner, Live Execution Monitor, Task History, Settings) and TaskPilot's original mascot **Pilo**.

---

## Technologies Used

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, TypeScript, Vite 6, Tailwind CSS 3, Lucide Icons |
| **Backend API** | Python 3.11+, FastAPI, Uvicorn, Pydantic v2, Pydantic Settings, HTTPX |
| **AI & Graph Logic** | Python, NetworkX (`DiGraph`, `topological_sort`, `dag_longest_path`, `degree_centrality`), Hybrid NLU + LLM Adapter |
| **Database** | SQLite with SQLAlchemy 2 ORM |
| **Testing** | Pytest, FastAPI `TestClient` |

---

## Architecture Overview

```text
React + TypeScript Frontend (Vite :5173)
   │  /api/* proxy
   ▼
FastAPI HTTP Layer (routes_tasks.py, routes_workspace.py, routes_health.py)
   │
   ▼
TaskOrchestrationService (app/services/task_service.py)
   ├── 1. HybridIntentParser (app/ai/rule_parser.py + llm_adapter.py)
   ├── 2. DAGPlanner (app/planner/dag_planner.py) ──► NetworkX Topological Plan
   ├── 3. SemanticNetworkBuilder (app/ai/semantic_network.py) ──► Dynamic DiGraph
   ├── 4. ActionValidator & Safety (app/executor/validator.py, safety.py)
   ├── 5. ExecutionRunner & FileActions (app/executor/runner.py, file_actions.py, file_type_detector.py)
   ├── 6. FailureRecoveryService (app/services/recovery_service.py)
   ├── 7. TaskVerifier (app/verifier/verifier.py)
   └── 8. TaskRepository (app/db/repository.py) ──► SQLite (taskpilot.db)
```

For deeper module contracts, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/DEVELOPMENT_PLAN.md](docs/DEVELOPMENT_PLAN.md).

---

## Installation & Setup

### Prerequisites
- Python 3.11+ (verified on Python 3.14)
- Node.js 18+ and npm

### 1. Clone & Configure Environment
```bash
cp .env.example .env
```
Key environment variables in `.env` (prefixed with `TASKPILOT_`):
- `TASKPILOT_WORKSPACE_ROOT=./sandbox_workspace` — Confined directory for all file operations.
- `TASKPILOT_DATABASE_URL=sqlite:///./taskpilot.db` — SQLite database connection string.
- `TASKPILOT_AI_PROVIDER=rule_based` — Set to `rule_based`, `openai`, `gemini`, or `ollama`.
- `TASKPILOT_LLM_MODEL` / `TASKPILOT_LLM_API_KEY` — Optional LLM credentials.

### 2. Backend Setup (FastAPI)
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend Setup (React + Vite)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser. Vite automatically proxies `/api/*` requests to `http://127.0.0.1:8000`.

---

## Usage & API Overview

1. Open **Task Workspace**, enter a natural-language instruction (or pick an example template), choose **Dry-Run** or live mode, and click **Build DAG Plan** (or **Plan & Execute**).
2. Inspect the dynamically generated steps in **Execution Planner** (edit parameters or cancel if needed) and view the dynamic graph in **Semantic Network Explorer**.
3. Run the plan in **Live Execution Monitor**, grant approval if a destructive step pauses in `awaiting_approval`, and inspect real SQLite logs and post-condition verification checks.
4. Review past runs in **Task History** or monitor metrics on the **Dashboard**.

### Key REST Endpoints
- `GET /api/health` — Backend health, active AI provider, and configured `workspace_root`.
- `GET /api/workspace/tree` — Live workspace directory tree with detected file types.
- `POST /api/tasks/plan` — Parse instruction, build DAG + Semantic Network, persist run.
- `POST /api/tasks/{task_id}/approve` — Approve/revoke destructive steps.
- `POST /api/tasks/{task_id}/execute` — Validate, execute, recover if needed, verify, and persist logs.
- `PATCH /api/tasks/{task_id}/steps/{step_key}` — Update step parameters and rebuild Semantic Network.
- `PATCH /api/tasks/{task_id}/status` — Update/cancel task status.
- `GET /api/tasks`, `GET /api/tasks/{task_id}`, `GET /api/tasks/{task_id}/logs`, `GET /api/tasks/{task_id}/semantic-network`, `DELETE /api/tasks/{task_id}`.

---

## Example Workflows (Verified End-to-End)

### Example 1: Project Folder Scaffolding
- **Instruction**: `"Create a Python project named StudentManager with folders for src, tests and docs."`
- **Decomposed DAG**:
  1. `step_1`: `create_folder` (`StudentManager`)
  2. `step_2`: `create_folder` (`StudentManager/src`, depends on `step_1`)
  3. `step_3`: `create_folder` (`StudentManager/tests`, depends on `step_1`)
  4. `step_4`: `create_folder` (`StudentManager/docs`, depends on `step_1`)
- **Verification**: Confirms all 4 directories exist on disk inside `WORKSPACE_ROOT`.

### Example 2: Folder Creation & Project README Generation
- **Instruction**: `"Create a folder named Reports and generate a README.md file describing my project."`
- **Decomposed DAG**:
  1. `step_1`: `create_folder` (`Reports`)
  2. `step_2`: `write_file` (`README.md`, Markdown overview content)
- **Verification**: Confirms `Reports/` is a directory and `README.md` exists with expected Markdown content.

### Example 3: Content-Aware Document Organization
- **Instruction**: `"Organize my selected documents into PDF, image and text folders."`
- **Decomposed DAG**:
  1. `step_1`: `list_dir` (`Documents`)
  2. `step_2`: `organize_by_extension` (`target_dir="Documents"`, mapping `.pdf` -> `PDF`, images -> `Image`, text -> `Text` using magic-byte + extension detection)
- **Verification**: Confirms files inside `Documents/` are relocated into `Documents/PDF/`, `Documents/Image/`, and `Documents/Text/`.

---

## Running Tests

```bash
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```
All 17 integration and unit tests run against isolated temporary directories (`tmp_path`) and isolated SQLite databases to verify real disk operations.

To verify the frontend TypeScript compilation and Vite production bundle:
```bash
cd frontend
npm run build
```
