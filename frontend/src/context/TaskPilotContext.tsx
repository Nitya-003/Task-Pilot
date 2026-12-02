import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type Dispatch,
  type ReactNode,
  type SetStateAction,
} from "react";
import { DEFAULT_SETTINGS } from "../data/mockWorkspace";
import { ApiError, apiClient } from "../services/api";
import type {
  ActionLogEntry,
  NavSection,
  TaskPilotSettings,
  TaskRun,
  WorkspaceNode,
} from "../types/task";

interface TaskPilotContextValue {
  activeSection: NavSection;
  setActiveSection: (section: NavSection) => void;
  backendConnected: boolean;
  backendWorkspaceRoot: string;
  retryConnection: () => Promise<void>;
  errorMessage: string | null;
  clearError: () => void;
  runs: TaskRun[];
  activeRun: TaskRun | null;
  activeRunLogs: ActionLogEntry[];
  setActiveRunId: (id: string) => void;
  workspaceTree: WorkspaceNode[];
  refreshWorkspaceAndRuns: () => Promise<void>;
  settings: TaskPilotSettings;
  updateSettings: (patch: Partial<TaskPilotSettings>) => void;
  resetSettings: () => void;
  createPlanRun: (instruction: string, dryRun: boolean) => Promise<TaskRun | null>;
  approveAndExecuteActiveRun: (overrideDryRun?: boolean) => Promise<void>;
  executeActiveRun: (overrideDryRun?: boolean, approved?: boolean) => Promise<void>;
  cancelTask: (taskId: string) => Promise<void>;
  deleteTask: (taskId: string) => Promise<void>;
  isExecuting: boolean;
  updateStepParams: (
    runId: string,
    stepKey: string,
    params: Record<string, string | number | boolean>
  ) => Promise<void>;
  cloneRunToWorkspace: (run: TaskRun) => void;
  draftInstruction: string;
  setDraftInstruction: Dispatch<SetStateAction<string>>;
}

const SETTINGS_STORAGE_KEY = "taskpilot_settings_v1";

const TaskPilotContext = createContext<TaskPilotContextValue | null>(null);

export function TaskPilotProvider({ children }: { children: ReactNode }) {
  const [activeSection, setActiveSection] = useState<NavSection>("dashboard");
  const [backendConnected, setBackendConnected] = useState(false);
  const [backendWorkspaceRoot, setBackendWorkspaceRoot] = useState("./sandbox_workspace");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [runs, setRuns] = useState<TaskRun[]>([]);
  const [activeRunId, setActiveRunId] = useState<string>("");
  const [activeRunLogs, setActiveRunLogs] = useState<ActionLogEntry[]>([]);
  const [workspaceTree, setWorkspaceTree] = useState<WorkspaceNode[]>([]);
  const [isExecuting, setIsExecuting] = useState(false);
  const [draftInstruction, setDraftInstruction] = useState(
    "Create a Python project named StudentManager with folders for src, tests and docs."
  );

  const [settings, setSettings] = useState<TaskPilotSettings>(() => {
    try {
      const saved = localStorage.getItem(SETTINGS_STORAGE_KEY);
      return saved ? { ...DEFAULT_SETTINGS, ...JSON.parse(saved) } : DEFAULT_SETTINGS;
    } catch {
      return DEFAULT_SETTINGS;
    }
  });

  const clearError = useCallback(() => setErrorMessage(null), []);

  const refreshWorkspaceAndRuns = useCallback(async () => {
    try {
      const [remoteRuns, remoteTree] = await Promise.all([
        apiClient.listTasks(),
        apiClient.getWorkspaceTree(),
      ]);
      setRuns(remoteRuns);
      setActiveRunId((prev) => {
        if (prev && remoteRuns.some((r) => r.id === prev)) return prev;
        return remoteRuns[0]?.id ?? "";
      });
      setWorkspaceTree(remoteTree);
      setBackendConnected(true);
    } catch (err) {
      setBackendConnected(false);
      setErrorMessage(
        err instanceof Error
          ? err.message
          : "Unable to reach TaskPilot FastAPI backend on /api."
      );
    }
  }, []);

  const retryConnection = useCallback(async () => {
    setErrorMessage(null);
    try {
      const health = await apiClient.getHealth();
      setBackendWorkspaceRoot(health.workspace_root || "./sandbox_workspace");
      setBackendConnected(true);
      await refreshWorkspaceAndRuns();
    } catch {
      setBackendConnected(false);
      setErrorMessage(
        "FastAPI backend is offline. Start uvicorn on port 8000 to run real file operations."
      );
    }
  }, [refreshWorkspaceAndRuns]);

  useEffect(() => {
    let cancelled = false;
    apiClient
      .getHealth()
      .then(async (health) => {
        if (cancelled) return;
        setBackendWorkspaceRoot(health.workspace_root || "./sandbox_workspace");
        setBackendConnected(true);
        await refreshWorkspaceAndRuns();
      })
      .catch(() => {
        if (!cancelled) {
          setBackendConnected(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [refreshWorkspaceAndRuns]);

  const activeRun = useMemo(
    () => runs.find((r) => r.id === activeRunId) ?? runs[0] ?? null,
    [runs, activeRunId]
  );

  useEffect(() => {
    if (!backendConnected || !activeRun) {
      setActiveRunLogs([]);
      return;
    }
    let cancelled = false;
    apiClient
      .getTaskLogs(activeRun.id)
      .then((logs) => {
        if (!cancelled) setActiveRunLogs(logs);
      })
      .catch(() => {
        if (!cancelled) setActiveRunLogs([]);
      });
    return () => {
      cancelled = true;
    };
  }, [backendConnected, activeRun]);

  const updateSettings = useCallback((patch: Partial<TaskPilotSettings>) => {
    setSettings((prev) => {
      const next = { ...prev, ...patch };
      try {
        localStorage.setItem(SETTINGS_STORAGE_KEY, JSON.stringify(next));
      } catch {
        // Ignore storage quota errors
      }
      return next;
    });
  }, []);

  const resetSettings = useCallback(() => {
    setSettings(DEFAULT_SETTINGS);
    try {
      localStorage.removeItem(SETTINGS_STORAGE_KEY);
    } catch {
      // Ignore
    }
  }, []);

  const createPlanRun = useCallback(
    async (instruction: string, dryRun: boolean): Promise<TaskRun | null> => {
      setErrorMessage(null);
      try {
        const backendRun = await apiClient.createPlan(
          instruction,
          dryRun,
          settings.aiProvider
        );
        setRuns((prev) => [backendRun, ...prev.filter((r) => r.id !== backendRun.id)]);
        setActiveRunId(backendRun.id);
        setBackendConnected(true);
        return backendRun;
      } catch (err) {
        if (err instanceof ApiError) {
          setErrorMessage(`Plan rejected (${err.status}): ${err.message}`);
        } else {
          setBackendConnected(false);
          setErrorMessage("FastAPI backend is unreachable. Start the backend server on port 8000.");
        }
        return null;
      }
    },
    [settings.aiProvider]
  );

  const updateStepParams = useCallback(
    async (
      runId: string,
      stepKey: string,
      params: Record<string, string | number | boolean>
    ) => {
      setErrorMessage(null);
      try {
        const updated = await apiClient.updateStepParams(runId, stepKey, params);
        setRuns((prev) => prev.map((r) => (r.id === runId ? updated : r)));
      } catch (err) {
        setErrorMessage(err instanceof Error ? err.message : "Failed to update step parameters.");
      }
    },
    []
  );

  const executeActiveRun = useCallback(
    async (overrideDryRun?: boolean, approved = false) => {
      if (!activeRun || isExecuting) return;
      const runId = activeRun.id;
      const dryRun = overrideDryRun ?? activeRun.dry_run;
      setIsExecuting(true);
      setErrorMessage(null);

      try {
        const executedRun = await apiClient.executePlan(runId, dryRun, approved, true);
        setRuns((prev) => prev.map((r) => (r.id === runId ? executedRun : r)));
        const [logs, tree] = await Promise.all([
          apiClient.getTaskLogs(runId),
          apiClient.getWorkspaceTree(),
        ]);
        setActiveRunLogs(logs);
        setWorkspaceTree(tree);
      } catch (err) {
        if (err instanceof ApiError && err.status === 409) {
          const refreshed = await apiClient.getTask(runId).catch(() => null);
          if (refreshed) {
            setRuns((prev) => prev.map((r) => (r.id === runId ? refreshed : r)));
          }
          setErrorMessage(err.message);
        } else if (err instanceof ApiError) {
          const refreshed = await apiClient.getTask(runId).catch(() => null);
          if (refreshed) {
            setRuns((prev) => prev.map((r) => (r.id === runId ? refreshed : r)));
          }
          setErrorMessage(`Execution failed (${err.status}): ${err.message}`);
        } else {
          setBackendConnected(false);
          setErrorMessage("Lost connection to FastAPI backend during execution.");
        }
      } finally {
        setIsExecuting(false);
      }
    },
    [activeRun, isExecuting]
  );

  const approveAndExecuteActiveRun = useCallback(
    async (overrideDryRun?: boolean) => {
      if (!activeRun) return;
      setErrorMessage(null);
      try {
        await apiClient.approveTask(activeRun.id, true);
        await executeActiveRun(overrideDryRun ?? false, true);
      } catch (err) {
        setErrorMessage(err instanceof Error ? err.message : "Failed to approve task.");
      }
    },
    [activeRun, executeActiveRun]
  );

  const cancelTask = useCallback(async (taskId: string) => {
    setErrorMessage(null);
    try {
      const updated = await apiClient.updateTaskStatus(taskId, "cancelled");
      setRuns((prev) => prev.map((r) => (r.id === taskId ? updated : r)));
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Failed to cancel task.");
    }
  }, []);

  const deleteTask = useCallback(
    async (taskId: string) => {
      setErrorMessage(null);
      try {
        await apiClient.deleteTask(taskId);
        setRuns((prev) => {
          const remaining = prev.filter((r) => r.id !== taskId);
          if (activeRunId === taskId) {
            setActiveRunId(remaining[0]?.id ?? "");
          }
          return remaining;
        });
      } catch (err) {
        setErrorMessage(err instanceof Error ? err.message : "Failed to delete task.");
      }
    },
    [activeRunId]
  );

  const cloneRunToWorkspace = useCallback((run: TaskRun) => {
    setDraftInstruction(run.instruction);
    setActiveSection("workspace");
  }, []);

  const value = useMemo<TaskPilotContextValue>(
    () => ({
      activeSection,
      setActiveSection,
      backendConnected,
      backendWorkspaceRoot,
      retryConnection,
      errorMessage,
      clearError,
      runs,
      activeRun,
      activeRunLogs,
      setActiveRunId,
      workspaceTree,
      refreshWorkspaceAndRuns,
      settings,
      updateSettings,
      resetSettings,
      createPlanRun,
      approveAndExecuteActiveRun,
      executeActiveRun,
      cancelTask,
      deleteTask,
      isExecuting,
      updateStepParams,
      cloneRunToWorkspace,
      draftInstruction,
      setDraftInstruction,
    }),
    [
      activeSection,
      backendConnected,
      backendWorkspaceRoot,
      retryConnection,
      errorMessage,
      clearError,
      runs,
      activeRun,
      activeRunLogs,
      workspaceTree,
      refreshWorkspaceAndRuns,
      settings,
      updateSettings,
      resetSettings,
      createPlanRun,
      approveAndExecuteActiveRun,
      executeActiveRun,
      cancelTask,
      deleteTask,
      isExecuting,
      updateStepParams,
      cloneRunToWorkspace,
      draftInstruction,
    ]
  );

  return <TaskPilotContext.Provider value={value}>{children}</TaskPilotContext.Provider>;
}

export function useTaskPilot() {
  const ctx = useContext(TaskPilotContext);
  if (!ctx) {
    throw new Error("useTaskPilot must be used inside TaskPilotProvider");
  }
  return ctx;
}
