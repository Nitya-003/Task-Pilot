# TaskPilot Technical Research & Architectural Analysis

## 1. Introduction & Motivation

Desktop task automation is shifting from brittle shell scripts and static macro recorders toward **autonomous AI agents** capable of interpreting natural-language intent and executing multi-step workflows. However, bridging natural-language reasoning with local filesystem mutations introduces critical challenges in **safety**, **dependency ordering**, **observability**, and **post-execution verification**.

TaskPilot is designed as a university-level AI systems project demonstrating how **Hybrid Natural Language Understanding**, **Graph-Based Planning (NetworkX)**, **Semantic Network Modeling**, **Controlled Execution**, and **Verification-Driven Recovery** can be combined into a practical, explainable desktop agent.

---

## 2. Existing AI Desktop & OS Agents

Recent research and open-source systems explore desktop and OS-level automation through distinct paradigms:

1. **OSWorld (Xie et al., 2024)** — A benchmark environment evaluating multimodal agents across Ubuntu/Windows GUI and bash/file tasks, highlighting that ungrounded agents frequently fail on multi-step file-state preconditions and silent execution errors.
2. **Open Interpreter / Shell-Executing CLI Agents** — Systems that translate user prompts directly into Python or Bash code executed via `subprocess`. While flexible, unrestricted code execution makes static path confinement, approval gating, and fine-grained post-condition verification difficult.
3. **UFO: A UI-Focused Agent for Windows OS (Zhang et al., 2024)** — Uses Vision-Language Models and Windows UI Automation APIs to navigate desktop applications via dual-agent (HostAgent + AppAgent) decomposition.
4. **AutoGPT / Task-Loop Agents** — Early autonomous prompt loops that plan iteratively via LLM memory. Without explicit DAG validation or independent post-condition verifiers, such loops suffer from circular dependencies, hallucinated file paths, and unverified task completion.
5. **Model Context Protocol (MCP) Tool-Calling Agents** — Expose typed capability schemas rather than raw shell access, aligning closely with TaskPilot's `ActionRegistry` philosophy.

---

## 3. Related Research Foundations

### 3.1 Hierarchical Task Decomposition & Planning
Classical AI planning (STRIPS / HTN — Hierarchical Task Networks) separates **goals**, **preconditions**, **operators**, and **effects** (Fikes & Nilsson, 1971). Modern LLM planners such as **ReAct** (Yao et al., 2023) and **HuggingGPT** (Shen et al., 2023) adapt this separation by pairing language-model task decomposition with deterministic tool execution and dependency graphs.

TaskPilot adopts a lightweight HTN-inspired model:
- Natural-language clauses map to typed `ParsedTask` operators (`ActionType`).
- Each operator declares produced vs. consumed paths, allowing `DAGPlanner` to infer missing edges before topological sorting.

### 3.2 Semantic Networks in Agent Explainability
Semantic networks represent concepts, actions, and constraints as labeled directed graphs (Quillian, 1968; Sowa, 1991). Unlike opaque text chains-of-thought, a formal graph representation allows:
- **Structural validation** (acyclic checks via `nx.is_directed_acyclic_graph`).
- **Centrality & critical-path analysis** (`nx.degree_centrality`, `nx.dag_longest_path`) to highlight bottleneck operations (e.g., workspace guards or sink move steps).
- **Interactive inspection** in the frontend, making the agent's reasoning transparent to human users.

### 3.3 Verification-Driven Execution & Self-Recovery
Research on reliable tool-using agents (e.g., Reflexion — Shinn et al., 2023) demonstrates that feedback from execution failures dramatically improves task completion when paired with state reassessment. Instead of trusting an action's return code alone, TaskPilot separates **Execution** (`ExecutionRunner`) from **Verification** (`TaskVerifier`), asserting real post-conditions on disk (`is_dir`, `is_file`, content presence, byte-size parity, and relocation checks).

---

## 4. TaskPilot System Design

### 4.1 Hybrid NLU & Controlled LLM Abstraction
TaskPilot uses `HybridIntentParser`, which routes instructions through:
1. **`LLMIntentAdapter`** (when configured with `openai`, `gemini`, or `ollama`) requesting strict JSON conforming to `ParsedTask` schemas.
2. **`RuleBasedIntentParser`** as both the zero-dependency MVP parser and the automatic fallback if an external LLM is unavailable or returns malformed output.

Crucially, the LLM **never receives shell access** and cannot invent new action types; every proposed step must validate against the `ActionType` enum and `ActionValidator`.

### 4.2 Dynamic Semantic Network & Topological DAG Planning
- **`DAGPlanner`** inspects step inputs/outputs to infer implicit ordering (e.g., `create_folder("StudentManager")` before `create_folder("StudentManager/src")`; `create_folder("Output")` before `write_file("Output/notes.txt")`; `copy_file` before `rename_file` on the same source).
- **`SemanticNetworkBuilder`** constructs a dynamic NetworkX `DiGraph` with nodes across six semantic kinds (`intent`, `task`, `action`, `folder`, `file`, `constraint`) and typed edges (`decomposes_to`, `performs`, `depends_on`, `targets`, `produces`, `constrained_by`).

### 4.3 Safety Architecture
TaskPilot enforces defense-in-depth for local desktop automation:
- **Workspace Confinement**: `resolve_safe_path()` rejects `..` escapes, drive-qualified/UNC paths, null bytes, and symlinks resolving outside `TASKPILOT_WORKSPACE_ROOT`.
- **No Shell Execution**: Zero calls to `subprocess`, `os.system`, `eval`, or `exec`.
- **Approval Gate**: Destructive operations (`delete_file`, file overwrites) transition the run to `awaiting_approval` and return HTTP `409` until explicitly approved via `POST /api/tasks/{id}/approve`.

### 4.4 Failure Recovery Engine
`FailureRecoveryService` monitors pre-execution validation and step execution failures. When a non-security failure occurs:
1. Reassesses current workspace state (`rglob` directory and file inventory).
2. Applies safe, deterministic recovery strategies:
   - `relocated_missing_source`: locates a uniquely matching file moved elsewhere inside `WORKSPACE_ROOT`.
   - `create_missing_parent`: injects a `create_folder` recovery step and rebuilds the DAG when a target parent directory is missing.
3. Re-runs validation, updates SQLite + Semantic Network, and records `RecoveryAttempt` telemetry.

---

## 5. Comparison with Existing Approaches

| Dimension | Shell-Based LLM Agents | GUI / Vision Agents (e.g. UFO) | TaskPilot |
| :--- | :--- | :--- | :--- |
| **Execution Surface** | Arbitrary Bash / Python | OS GUI / Accessibility Tree | Typed File/Folder `ActionRegistry` |
| **Workspace Confinement** | Weak / OS-user level | Screen / Window scope | Strict `WORKSPACE_ROOT` path guard |
| **Dependency Modeling** | Implicit in code | Sequential prompt loop | Explicit NetworkX DAG + topological sort |
| **Explainability** | Raw generated script | Screenshot + action trace | Dynamic Semantic Network + DAG + SQLite logs |
| **Verification** | Exit code only | VLM screen re-check | Dedicated filesystem post-condition `TaskVerifier` |
| **Destructive Guardrails** | Optional prompt confirmation | Optional confirmation | Enforced `awaiting_approval` state gate |
| **Offline Capability** | Requires LLM | Requires VLM | Hybrid LLM + deterministic NLU fallback |

---

## 6. Current Limitations & Future Work

1. **MVP Domain Scope**: Actions are intentionally scoped to local file and folder automation within `WORKSPACE_ROOT`; OS-wide GUI control, browser automation, and cross-application workflows are out of scope for the MVP.
2. **Rule-Based NLU Coverage**: While the deterministic fallback handles multi-clause commands, project folder trees, file writing/reading, file type detection, and custom folder organization, highly ambiguous or idiomatic phrasing relies on configuring an external/local LLM provider (`openai`, `gemini`, or `ollama`).
3. **File Undo / Rollback Snapshots**: Destructive operations require explicit approval, and pre-execution dry-runs preview actions safely, but full transaction-style rollback snapshots for moved/overwritten files are planned for future iterations.
4. **Live LLM Evaluation Benchmark**: Future work includes benchmarking task-decomposition accuracy and recovery rates across OpenAI, Gemini, and Ollama models on a standardized suite of multi-step desktop instructions.

---

## 7. References

1. Fikes, R. E., & Nilsson, N. J. (1971). *STRIPS: A new approach to the application of theorem proving to problem solving*. Artificial Intelligence, 2(3–4), 189–208.
2. Quillian, M. R. (1968). *Semantic Memory*. In M. Minsky (Ed.), Semantic Information Processing (pp. 227–270). MIT Press.
3. Sowa, J. F. (1991). *Principles of Semantic Networks: Explorations in the Representation of Knowledge*. Morgan Kaufmann.
4. Yao, S., Zhao, J., Yu, D., Du, N., Shafran, I., Narasimhan, K., & Cao, Y. (2023). *ReAct: Synergizing Reasoning and Acting in Language Models*. ICLR 2023.
5. Shinn, N., Cassano, F., Gopinath, A., Narasimhan, K., & Yao, S. (2023). *Reflexion: Language Agents with Verbal Reinforcement Learning*. NeurIPS 2023.
6. Shen, Y., Song, K., Tan, X., Li, D., Lu, W., & Zhuang, Y. (2023). *HuggingGPT: Solving AI Tasks with ChatGPT and its Friends in Hugging Face*. NeurIPS 2023.
7. Xie, T., Zhang, D., Chen, J., Li, X., Zhao, S., Cao, R., Hua, T. J., et al. (2024). *OSWorld: Benchmarking Multimodal Agents for Open-Ended Tasks in Real Computer Environments*. NeurIPS 2024.
8. Zhang, C., Li, L., He, S., Zhang, X., Qiao, B., Qin, S., Ma, M., et al. (2024). *UFO: A UI-Focused Agent for Windows OS Interaction*. arXiv:2402.07939.
9. Hagberg, A., Swart, P., & S Chult, D. (2008). *Exploring Network Structure, Dynamics, and Function using NetworkX*. SciPy 2008.
