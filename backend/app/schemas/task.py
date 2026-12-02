from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ActionType(str, Enum):
    LIST_DIR = "list_dir"
    CREATE_FOLDER = "create_folder"
    CREATE_FILE = "create_file"
    WRITE_FILE = "write_file"
    READ_FILE = "read_file"
    DETECT_FILE_TYPE = "detect_file_type"
    MOVE_FILE = "move_file"
    COPY_FILE = "copy_file"
    RENAME_FILE = "rename_file"
    DELETE_FILE = "delete_file"
    ORGANIZE_BY_EXTENSION = "organize_by_extension"


class TaskStatus(str, Enum):
    PLANNED = "planned"
    AWAITING_APPROVAL = "awaiting_approval"
    RUNNING = "running"
    COMPLETED = "completed"
    VERIFIED = "verified"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ExtractedEntity(BaseModel):
    value: str
    entity_type: str


class TaskConstraint(BaseModel):
    constraint_type: str
    description: str
    target: str = ""


class IntentAnalysis(BaseModel):
    raw_instruction: str
    normalized_clauses: list[str] = Field(default_factory=list)
    detected_actions: list[ActionType] = Field(default_factory=list)
    entities: list[ExtractedEntity] = Field(default_factory=list)
    constraints: list[TaskConstraint] = Field(default_factory=list)
    provider: str = "rule_based"
    used_fallback: bool = False
    confidence: float = 0.9
    warnings: list[str] = Field(default_factory=list)


class SemanticNode(BaseModel):
    id: str
    label: str
    kind: str
    in_degree: int = 0
    out_degree: int = 0
    centrality: float = 0.0
    description: str = ""
    metadata: dict[str, str] = Field(default_factory=dict)


class SemanticEdge(BaseModel):
    id: str
    source: str
    target: str
    relation: str


class SemanticNetworkMetrics(BaseModel):
    node_count: int = 0
    edge_count: int = 0
    is_dag: bool = True
    topological_order: list[str] = Field(default_factory=list)
    critical_path: list[str] = Field(default_factory=list)


class SemanticNetwork(BaseModel):
    task_run_id: str
    nodes: list[SemanticNode] = Field(default_factory=list)
    edges: list[SemanticEdge] = Field(default_factory=list)
    metrics: SemanticNetworkMetrics = Field(default_factory=SemanticNetworkMetrics)


class RecoveryAttempt(BaseModel):
    attempt_number: int
    failed_step_key: str
    failure_reason: str
    reassessed_state: str
    strategy: str
    updated_step_keys: list[str] = Field(default_factory=list)
    recovered: bool = False


class ParsedTask(BaseModel):
    step_key: str = Field(..., min_length=1)
    action: ActionType
    description: str
    params: dict[str, Any] = Field(default_factory=dict)
    depends_on: list[str] = Field(default_factory=list)
    expected_outcome: str = ""
    requires_approval: bool = False


class IntentParseResult(BaseModel):
    instruction: str
    provider: str
    tasks: list[ParsedTask] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    analysis: IntentAnalysis | None = None


class PlanEdge(BaseModel):
    source: str
    target: str


class PlanStep(BaseModel):
    step_key: str
    order_index: int
    action: ActionType
    description: str
    params: dict[str, Any] = Field(default_factory=dict)
    depends_on: list[str] = Field(default_factory=list)
    expected_outcome: str = ""
    requires_approval: bool = False
    status: TaskStatus = TaskStatus.PLANNED


class ExecutionPlan(BaseModel):
    task_run_id: str
    instruction: str
    steps: list[PlanStep] = Field(default_factory=list)
    edges: list[PlanEdge] = Field(default_factory=list)


class StepResult(BaseModel):
    step_key: str
    action: ActionType
    success: bool
    dry_run: bool
    message: str
    timestamp: str = ""
    details: dict[str, Any] = Field(default_factory=dict)


class ActionLogEntry(BaseModel):
    id: int
    task_run_id: str
    step_key: str
    action: str
    level: str
    success: bool
    dry_run: bool
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class VerificationCheck(BaseModel):
    step_key: str
    check_name: str
    passed: bool
    message: str


class VerificationReport(BaseModel):
    task_run_id: str
    passed: bool
    checks: list[VerificationCheck] = Field(default_factory=list)
    summary: str


class CreatePlanRequest(BaseModel):
    instruction: str = Field(..., min_length=1, max_length=2000)
    dry_run: bool = True
    tasks: list[ParsedTask] | None = None
    ai_provider: str | None = None


class CreateAndExecuteTaskRequest(BaseModel):
    instruction: str = Field(..., min_length=1, max_length=2000)
    dry_run: bool = True
    execute_immediately: bool = False
    approved: bool = False
    tasks: list[ParsedTask] | None = None
    ai_provider: str | None = None


class ExecutePlanRequest(BaseModel):
    dry_run: bool | None = None
    approved: bool = False
    enable_recovery: bool = True


class ApproveTaskRequest(BaseModel):
    approved: bool = True
    note: str = ""


class UpdateTaskStatusRequest(BaseModel):
    status: TaskStatus


class UpdateStepParamsRequest(BaseModel):
    params: dict[str, Any]


class TaskRunResponse(BaseModel):
    id: str
    instruction: str
    status: TaskStatus
    ai_provider: str
    dry_run: bool
    approved: bool
    requires_approval: bool
    approval_reason: str
    files_affected: int
    duration_ms: int
    intent_analysis: IntentAnalysis | None = None
    semantic_network: SemanticNetwork | None = None
    plan: ExecutionPlan
    step_results: list[StepResult] = Field(default_factory=list)
    recovery_attempts: list[RecoveryAttempt] = Field(default_factory=list)
    verification: VerificationReport | None = None
    created_at: datetime
    completed_at: datetime | None = None


class WorkspaceNodeResponse(BaseModel):
    id: str
    name: str
    path: str
    kind: str
    size_bytes: int | None = None
    size_label: str | None = None
    extension: str | None = None
    detected_type: str | None = None
    category: str | None = None
    children: list["WorkspaceNodeResponse"] = Field(default_factory=list)
