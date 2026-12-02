<div align="center">

<img src="assets/pilo-hero.svg" alt="TaskPilot with Pilo, the helper bot" width="100%"/>

<br/>

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white&style=flat-square)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white&style=flat-square)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black&style=flat-square)
![TypeScript](https://img.shields.io/badge/TypeScript-5.6-3178C6?logo=typescript&logoColor=white&style=flat-square)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white&style=flat-square)
![Tests](https://img.shields.io/badge/tests-17%20passing-34d399?style=flat-square)

**[Meet Pilo](#-meet-pilo)** · **[How it works](#-how-pilo-gets-your-job-done)** · **[Safety](#-safety-pilos-sandbox)** · **[Quick start](#-quick-start)** · **[API](#-rest-api)** · **[Examples](#-example-workflows)**

</div>

---

## Meet Pilo

**TaskPilot** is an explainable, verification-driven AI desktop agent for safe file and folder automation. Give it a natural-language instruction and it will:

1. break the instruction into structured sub-tasks,
2. build a dependency-aware **DAG** and **semantic network** with NetworkX,
3. run real filesystem actions **inside a strictly confined sandbox**,
4. **verify** the post-conditions on disk, and
5. store a full audit log in SQLite.

**Pilo** is TaskPilot's mascot, a little astro-owl robot who guides you through every screen of the dashboard. Pilo's mood changes with the agent's state, so you can tell at a glance what is going on:

| Mood | Pilo is... | Seen when |
| :---: | :--- | :--- |
| **Idle** | Wide-eyed and friendly | Waiting for your instruction |
| **Thinking** | Scanning with a dashed beam | Parsing and planning the DAG |
| **Working** | Focused, with a glowing orbit ring | Executing steps |
| **Alert** | Eyes crossed out | A step failed or needs approval |
| **Verified** | Smiling, with sparkles | Post-conditions passed |

> **Pilo says:** *"I never run a shell command, and I never touch anything outside my workspace. If I'm not sure, I'll ask you first!"*

---

## Why TaskPilot?

Many LLM-based desktop agents run opaque shell commands directly on your machine. That causes four problems:

| Problem | What goes wrong | How Pilo fixes it |
| :--- | :--- | :--- |
| **Unverified execution** | The agent says "done" without checking | `TaskVerifier` inspects the real disk state afterwards |
| **Unsafe system access** | Commands can reach outside your project | Strict confinement to one workspace root, with no shell at all |
| **Opaque planning** | You can't see what will happen | An inspectable DAG and semantic graph before anything runs |
| **No recovery loop** | One missing folder crashes the whole run | `FailureRecoveryService` reassesses state and retries safely |

TaskPilot separates **Natural Language Understanding**, **DAG and Semantic Network planning**, **Controlled Execution**, **Failure Recovery** and **Post-Condition Verification** behind strict workspace confinement.

---

## How Pilo gets your job done

<img src="assets/pilo-pipeline.svg" alt="The five TaskPilot stages: understand, plan, execute, recover and verify" width="100%"/>

```text
React + TypeScript Frontend (Vite :5173)
   │  /api/* proxy
   ▼
FastAPI HTTP Layer (routes_tasks.py, routes_workspace.py, routes_health.py)
   │
   ▼
TaskOrchestrationService (app/services/task_service.py)
   ├── 1. HybridIntentParser      app/ai/rule_parser.py + llm_adapter.py
   ├── 2. DAGPlanner              app/planner/dag_planner.py      → NetworkX topological plan
   ├── 3. SemanticNetworkBuilder  app/ai/semantic_network.py      → dynamic DiGraph
   ├── 4. ActionValidator + Safety app/executor/validator.py, safety.py
   ├── 5. ExecutionRunner         app/executor/runner.py, file_actions.py, file_type_detector.py
   ├── 6. FailureRecoveryService  app/services/recovery_service.py
   ├── 7. TaskVerifier            app/verifier/verifier.py
   └── 8. TaskRepository          app/db/repository.py            → SQLite (taskpilot.db)
```

For module contracts and design notes, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## Key Features

<details open>
<summary><b>Natural-language understanding and task decomposition</b></summary>

- Splits multi-clause commands into atomic executable tasks.
- Extracts entities (`folder`, `file`, `pattern`) and constraints (`workspace_confinement`, `requires_approval`, `precondition`).
- Configurable LLM providers (`openai`, `gemini`, `ollama`) with an automatic deterministic fallback (`rule_based`) when offline or unconfigured.

</details>

<details open>
<summary><b>🕸️ Dynamic semantic network (NetworkX)</b></summary>

- Builds a `networkx.DiGraph` per run linking `User Intent`, `Task`, `Action`, `Folder`, `File` and `Constraint` nodes.
- Typed edges: `decomposes_to`, `performs`, `depends_on`, `targets`, `produces`, `constrained_by`.
- Computes real centrality, in/out degrees, DAG validity, topological order and the critical path.

</details>

<details open>
<summary><b>📐 DAG planner and precondition validator</b></summary>

- Infers producer-consumer and inspect-before-mutate dependencies between steps.
- Rejects cyclic dependencies, and validates paths, parameters and source preconditions before execution.

</details>

<details open>
<summary><b>Controlled real file and folder automation</b></summary>

- Actions: `list_dir`, `create_folder`, `create_file`, `write_file` (`create` / `append` / `overwrite`), `read_file`, `detect_file_type`, `move_file`, `copy_file`, `rename_file`, `delete_file`, `organize_by_extension`.
- Magic-byte detection (PDF, PNG, JPEG, GIF, ZIP / Office Open XML, GZIP, SQLite, MP3, WAV), UTF-8 / JSON inspection, and extension-mismatch flagging.

</details>

<details open>
<summary><b>Verification and failure recovery</b></summary>

- `TaskVerifier` checks the actual filesystem afterwards: directories, file contents, byte sizes, relocation, removal and category folders.
- `FailureRecoveryService` handles recoverable errors (such as `relocated_missing_source` and `create_missing_parent`) without ever bypassing security boundaries.

</details>

<details open>
<summary><b>SQLite persistence and an interactive dashboard</b></summary>

- Persists runs, steps, action logs, semantic networks, recovery attempts and verification reports.
- Seven synchronized views: **Dashboard**, **Task Workspace**, **Semantic Network Explorer**, **Execution Planner**, **Live Execution Monitor**, **Task History** and **Settings**.

</details>

---

## Safety: Pilo's sandbox

<img src="assets/pilo-sandbox.svg" alt="Allowed actions stay inside the sandbox workspace while traversal, absolute paths, UNC paths, symlink escapes and shell commands are blocked" width="100%"/>

- **Workspace confinement:** every path is resolved and checked against `TASKPILOT_WORKSPACE_ROOT`. It blocks `..` traversal, absolute, drive-qualified and UNC paths, null bytes and escaping symlinks.
- **No shell, ever:** `subprocess` and `os.system` are never used.
- **Approval gate:** destructive operations (`delete_file`, overwrites) pause until you call `POST /api/tasks/{id}/approve`.
- **Dry-run by default:** `TASKPILOT_DRY_RUN_DEFAULT=true` lets you preview a plan without touching a single file.

> **Pilo says:** *"Always peek at the plan in Execution Planner before hitting run. It's free, and I don't mind waiting."*

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, TypeScript, Vite 6, Tailwind CSS 3, Lucide Icons |
| **Backend API** | Python 3.11+, FastAPI, Uvicorn, Pydantic v2, Pydantic Settings, HTTPX |
| **AI and graph logic** | NetworkX (`DiGraph`, `topological_sort`, `dag_longest_path`, `degree_centrality`), hybrid NLU + LLM adapter |
| **Database** | SQLite with SQLAlchemy 2 ORM |
| **Testing** | Pytest, FastAPI `TestClient` |

---

## Project Structure

```text
Task-Pilot/
├── .env.example
├── docs/
│   └── ARCHITECTURE.md
├── backend/
│   ├── app/
│   │   ├── ai/            # intent parsing, LLM adapter, semantic network
│   │   ├── api/           # FastAPI routes (tasks, workspace, health)
│   │   ├── core/          # settings and logging
│   │   ├── db/            # SQLAlchemy models, repository, session
│   │   ├── executor/      # file actions, validator, safety, runner
│   │   ├── planner/       # NetworkX DAG planner
│   │   ├── schemas/       # Pydantic contracts
│   │   ├── services/      # orchestration + failure recovery
│   │   ├── verifier/      # post-condition checks
│   │   └── main.py
│   ├── tests/
│   └── requirements.txt
└── frontend/
    └── src/
        ├── components/
        │   ├── layout/    # Sidebar, Topbar
        │   ├── mascot/    # PiloMascot
        │   ├── ui/        # shared primitives
        │   └── views/     # the 7 dashboard views
        ├── context/       # TaskPilotContext
        ├── services/      # typed API client
        └── types/         # TS contracts mirroring the API
```

---

## Quick Start

**Prerequisites:** Python 3.11+, and Node.js 18+ with npm.

### 1. Configure the environment

```bash
cp .env.example backend/.env
```

The backend reads `.env` from the directory it is started in, so keep the file in `backend/` when you run `uvicorn` from there. All variables use the `TASKPILOT_` prefix:

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `TASKPILOT_WORKSPACE_ROOT` | `./sandbox_workspace` | The only directory file actions may touch |
| `TASKPILOT_DATABASE_URL` | `sqlite:///./taskpilot.db` | SQLite connection string |
| `TASKPILOT_DRY_RUN_DEFAULT` | `true` | Preview plans without changing files |
| `TASKPILOT_AI_PROVIDER` | `rule_based` | `rule_based`, `openai`, `gemini` or `ollama` |
| `TASKPILOT_LLM_MODEL` / `TASKPILOT_LLM_API_KEY` | *(empty)* | Optional LLM credentials |

### 2. Start the backend (FastAPI)

```bash
cd backend
python -m venv .venv

# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 3. Start the frontend (React + Vite)

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**. Vite proxies `/api/*` to `http://127.0.0.1:8000`.

> **Pilo says:** *"No API key? No problem. I fall back to my built-in rule-based parser and work fully offline."*

---

## Usage

1. **Task Workspace:** type an instruction (or pick an example), choose **Dry-Run** or live mode, then click **Build DAG Plan** or **Plan & Execute**.
2. **Execution Planner:** inspect the steps, edit parameters or cancel. **Semantic Network Explorer** shows the graph.
3. **Live Execution Monitor:** run the plan, approve any destructive step that pauses in `awaiting_approval`, and read the real logs and verification checks.
4. **Task History** and **Dashboard:** review past runs and metrics.

---

## REST API

| Method | Endpoint | What it does |
| :---: | :--- | :--- |
| `GET` | `/api/health` | Backend health, active AI provider and configured `workspace_root` |
| `GET` | `/api/workspace/tree` | Live workspace tree with detected file types |
| `POST` | `/api/tasks/plan` | Parse the instruction, build the DAG and semantic network, persist the run |
| `POST` | `/api/tasks/{task_id}/approve` | Approve or revoke destructive steps |
| `POST` | `/api/tasks/{task_id}/execute` | Validate, execute, recover if needed, verify, persist logs |
| `PATCH` | `/api/tasks/{task_id}/steps/{step_key}` | Update step parameters and rebuild the semantic network |
| `PATCH` | `/api/tasks/{task_id}/status` | Update or cancel a task |
| `GET` | `/api/tasks` | List runs |
| `GET` | `/api/tasks/{task_id}` | Run details |
| `GET` | `/api/tasks/{task_id}/logs` | Action logs |
| `GET` | `/api/tasks/{task_id}/semantic-network` | The run's semantic graph |
| `DELETE` | `/api/tasks/{task_id}` | Delete a run |

FastAPI's interactive docs are available at **http://127.0.0.1:8000/docs** while the backend is running.

---

## Example Workflows

<details>
<summary><b>1. Project folder scaffolding</b></summary>

**Instruction:** `"Create a Python project named StudentManager with folders for src, tests and docs."`

```text
step_1  create_folder  StudentManager
step_2  create_folder  StudentManager/src     (depends on step_1)
step_3  create_folder  StudentManager/tests   (depends on step_1)
step_4  create_folder  StudentManager/docs    (depends on step_1)
```

**Verification:** all four directories exist on disk inside the workspace root.

</details>

<details>
<summary><b>2. Folder creation and README generation</b></summary>

**Instruction:** `"Create a folder named Reports and generate a README.md file describing my project."`

```text
step_1  create_folder  Reports
step_2  write_file     README.md   (Markdown overview content)
```

**Verification:** `Reports/` is a directory and `README.md` exists with the expected content.

</details>

<details>
<summary><b>3. Content-aware document organization</b></summary>

**Instruction:** `"Organize my selected documents into PDF, image and text folders."`

```text
step_1  list_dir               Documents
step_2  organize_by_extension  Documents  (.pdf → PDF, images → Image, text → Text)
```

Uses magic-byte plus extension detection. **Verification:** files are relocated into `Documents/PDF/`, `Documents/Image/` and `Documents/Text/`.

</details>

---

## Running Tests

```bash
cd backend
python -m pytest -v
```

All 17 tests run against isolated temporary directories (`tmp_path`) and isolated SQLite databases, so they exercise real disk operations without touching your workspace.

To check the frontend's TypeScript and the production bundle:

```bash
cd frontend
npm run build
```

---

<div align="center">

*Built with a very careful little owl.*

</div>
