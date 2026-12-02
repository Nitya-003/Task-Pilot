export type NavSection =
  | "dashboard"
  | "workspace"
  | "semantic"
  | "planner"
  | "monitor"
  | "history"
  | "settings";

export type ActionType =
  | "list_dir"
  | "create_folder"
  | "create_file"
  | "write_file"
  | "read_file"
  | "detect_file_type"
  | "move_file"
  | "copy_file"
  | "rename_file"
  | "delete_file"
  | "organize_by_extension";

export type TaskStatus =
  | "planned"
  | "awaiting_approval"
  | "running"
  | "completed"
  | "verified"
  | "failed"
  | "cancelled";

export interface ExtractedEntity {
  value: string;
  entity_type: string;
}

export interface TaskConstraint {
  constraint_type: string;
  description: string;
  target: string;
}

export interface IntentAnalysis {
  raw_instruction: string;
  normalized_clauses: string[];
  detected_actions: ActionType[];
  entities: ExtractedEntity[];
  constraints: TaskConstraint[];
  provider: string;
  used_fallback: boolean;
  confidence: number;
  warnings: string[];
}

export type SemanticNodeKind = "intent" | "task" | "action" | "folder" | "file" | "constraint";

export interface SemanticNode {
  id: string;
  label: string;
  kind: SemanticNodeKind | string;
  in_degree: number;
  out_degree: number;
  centrality: number;
  description: string;
  metadata: Record<string, string>;
}

export interface SemanticEdge {
  id: string;
  source: string;
  target: string;
  relation: string;
}

export interface SemanticNetworkMetrics {
  node_count: number;
  edge_count: number;
  is_dag: boolean;
  topological_order: string[];
  critical_path: string[];
}

export interface SemanticNetwork {
  task_run_id: string;
  nodes: SemanticNode[];
  edges: SemanticEdge[];
  metrics: SemanticNetworkMetrics;
}

export interface RecoveryAttempt {
  attempt_number: number;
  failed_step_key: string;
  failure_reason: string;
  reassessed_state: string;
  strategy: string;
  updated_step_keys: string[];
  recovered: boolean;
}

export interface PlanEdge {
  source: string;
  target: string;
}

export interface PlanStep {
  step_key: string;
  order_index: number;
  action: ActionType;
  description: string;
  params: Record<string, string | number | boolean>;
  depends_on: string[];
  expected_outcome: string;
  requires_approval?: boolean;
  status: TaskStatus;
  durationMs?: number;
}

export interface ExecutionPlan {
  task_run_id: string;
  instruction: string;
  steps: PlanStep[];
  edges: PlanEdge[];
}

export interface StepResult {
  step_key: string;
  action: ActionType;
  success: boolean;
  dry_run: boolean;
  message: string;
  timestamp: string;
  details: Record<string, unknown>;
}

export interface ActionLogEntry {
  id: number;
  task_run_id: string;
  step_key: string;
  action: string;
  level: string;
  success: boolean;
  dry_run: boolean;
  message: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface VerificationCheck {
  step_key: string;
  check_name: string;
  passed: boolean;
  message: string;
}

export interface VerificationReport {
  task_run_id: string;
  passed: boolean;
  checks: VerificationCheck[];
  summary: string;
}

export interface TaskRun {
  id: string;
  instruction: string;
  status: TaskStatus;
  ai_provider: string;
  dry_run: boolean;
  approved?: boolean;
  requires_approval?: boolean;
  approval_reason?: string;
  files_affected: number;
  duration_ms: number;
  intent_analysis?: IntentAnalysis | null;
  semantic_network?: SemanticNetwork | null;
  plan: ExecutionPlan;
  step_results: StepResult[];
  recovery_attempts?: RecoveryAttempt[];
  verification: VerificationReport | null;
  created_at: string;
}

export interface WorkspaceNode {
  id: string;
  name: string;
  path: string;
  kind: "folder" | "file";
  sizeLabel?: string;
  size_label?: string;
  extension?: string;
  detected_type?: string;
  category?: string;
  children?: WorkspaceNode[];
}

export interface TaskPilotSettings {
  workspaceRoot: string;
  strictConfinement: boolean;
  dryRunDefault: boolean;
  autoVerify: boolean;
  collisionPolicy: "rename" | "skip" | "overwrite";
  aiProvider: "rule_based" | "openai" | "gemini" | "ollama";
  llmModel: string;
  llmApiKey: string;
  temperature: number;
  maxPlanSteps: number;
  showMascotHints: boolean;
  reducedMotion: boolean;
}
