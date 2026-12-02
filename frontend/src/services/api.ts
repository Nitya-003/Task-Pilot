import type {
  ActionLogEntry,
  SemanticNetwork,
  TaskRun,
  TaskStatus,
  WorkspaceNode,
} from "../types/task";

const API_BASE = "/api";

export interface HealthStatus {
  status: string;
  app: string;
  ai_provider: string;
  dry_run_default: boolean;
  workspace_root: string;
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...init?.headers },
    ...init,
  });
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const payload = (await response.json()) as { detail?: string };
      if (payload?.detail) detail = payload.detail;
    } catch {
      const text = await response.text();
      if (text) detail = text;
    }
    throw new ApiError(response.status, detail);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export const apiClient = {
  getHealth: (): Promise<HealthStatus> => request<HealthStatus>("/health"),
  listTasks: (): Promise<TaskRun[]> => request<TaskRun[]>("/tasks"),
  getTask: (taskId: string): Promise<TaskRun> => request<TaskRun>(`/tasks/${taskId}`),
  getTaskLogs: (taskId: string): Promise<ActionLogEntry[]> =>
    request<ActionLogEntry[]>(`/tasks/${taskId}/logs`),
  getSemanticNetwork: (taskId: string): Promise<SemanticNetwork> =>
    request<SemanticNetwork>(`/tasks/${taskId}/semantic-network`),
  getWorkspaceTree: (): Promise<WorkspaceNode[]> => request<WorkspaceNode[]>("/workspace/tree"),
  createPlan: (
    instruction: string,
    dryRun: boolean,
    aiProvider?: string
  ): Promise<TaskRun> =>
    request<TaskRun>("/tasks/plan", {
      method: "POST",
      body: JSON.stringify({
        instruction,
        dry_run: dryRun,
        ai_provider: aiProvider,
      }),
    }),
  updateStepParams: (
    taskId: string,
    stepKey: string,
    params: Record<string, unknown>
  ): Promise<TaskRun> =>
    request<TaskRun>(`/tasks/${taskId}/steps/${stepKey}`, {
      method: "PATCH",
      body: JSON.stringify({ params }),
    }),
  approveTask: (taskId: string, approved = true): Promise<TaskRun> =>
    request<TaskRun>(`/tasks/${taskId}/approve`, {
      method: "POST",
      body: JSON.stringify({ approved }),
    }),
  executePlan: (
    taskId: string,
    dryRun?: boolean,
    approved = false,
    enableRecovery = true
  ): Promise<TaskRun> =>
    request<TaskRun>(`/tasks/${taskId}/execute`, {
      method: "POST",
      body: JSON.stringify({
        dry_run: dryRun ?? null,
        approved,
        enable_recovery: enableRecovery,
      }),
    }),
  updateTaskStatus: (taskId: string, status: TaskStatus): Promise<TaskRun> =>
    request<TaskRun>(`/tasks/${taskId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),
  deleteTask: (taskId: string): Promise<void> =>
    request<void>(`/tasks/${taskId}`, {
      method: "DELETE",
    }),
};
