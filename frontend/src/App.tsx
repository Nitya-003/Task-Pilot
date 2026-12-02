import { useState } from "react";
import { AlertTriangle, X } from "lucide-react";
import { Sidebar } from "./components/layout/Sidebar";
import { Topbar } from "./components/layout/Topbar";
import { DashboardView } from "./components/views/DashboardView";
import { ExecutionPlannerView } from "./components/views/ExecutionPlannerView";
import { LiveMonitorView } from "./components/views/LiveMonitorView";
import { SemanticExplorerView } from "./components/views/SemanticExplorerView";
import { SettingsView } from "./components/views/SettingsView";
import { TaskHistoryView } from "./components/views/TaskHistoryView";
import { TaskWorkspaceView } from "./components/views/TaskWorkspaceView";
import { TaskPilotProvider, useTaskPilot } from "./context/TaskPilotContext";

function AppShell() {
  const { activeSection, errorMessage, clearError, backendConnected, retryConnection } =
    useTaskPilot();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  return (
    <div className="flex min-h-screen bg-[#06060a] text-slate-100">
      <Sidebar
        mobileOpen={mobileNavOpen}
        onCloseMobile={() => setMobileNavOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar onOpenMobile={() => setMobileNavOpen(true)} />

        {!backendConnected && (
          <div className="border-b border-amber-500/30 bg-amber-500/10 px-4 py-2.5 text-xs text-amber-200 sm:px-6">
            <div className="mx-auto flex max-w-7xl items-center justify-between gap-3">
              <span>
                FastAPI backend is not reachable at <code className="font-mono">/api</code>. Start{" "}
                <code className="font-mono">uvicorn app.main:app --port 8000</code> in{" "}
                <code className="font-mono">backend/</code> for live file automation.
              </span>
              <button
                onClick={() => void retryConnection()}
                className="shrink-0 rounded-lg border border-amber-400/40 bg-amber-500/20 px-2.5 py-1 font-medium text-amber-100 hover:bg-amber-500/30"
              >
                Reconnect
              </button>
            </div>
          </div>
        )}

        {errorMessage && (
          <div className="border-b border-rose-500/30 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-200 sm:px-6">
            <div className="mx-auto flex max-w-7xl items-center justify-between gap-3">
              <span className="flex items-center gap-2">
                <AlertTriangle className="h-4 w-4 shrink-0 text-rose-400" />
                {errorMessage}
              </span>
              <button
                onClick={clearError}
                className="rounded p-1 text-rose-300 hover:bg-rose-500/20"
                aria-label="Dismiss error"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        )}

        <main className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6 lg:p-8">
          {activeSection === "dashboard" && <DashboardView />}
          {activeSection === "workspace" && <TaskWorkspaceView />}
          {activeSection === "semantic" && <SemanticExplorerView />}
          {activeSection === "planner" && <ExecutionPlannerView />}
          {activeSection === "monitor" && <LiveMonitorView />}
          {activeSection === "history" && <TaskHistoryView />}
          {activeSection === "settings" && <SettingsView />}
        </main>
      </div>
    </div>
  );
}

export function App() {
  return (
    <TaskPilotProvider>
      <AppShell />
    </TaskPilotProvider>
  );
}

export default App;
