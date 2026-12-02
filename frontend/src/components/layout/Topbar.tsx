import { Menu, RefreshCw, ShieldCheck, Terminal, Wifi, WifiOff } from "lucide-react";
import { useTaskPilot } from "../../context/TaskPilotContext";

interface TopbarProps {
  onOpenMobile: () => void;
}

export function Topbar({ onOpenMobile }: TopbarProps) {
  const {
    backendConnected,
    backendWorkspaceRoot,
    retryConnection,
    settings,
    activeRun,
    setActiveSection,
  } = useTaskPilot();

  return (
    <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-white/[0.07] bg-[#06060a]/80 px-4 backdrop-blur-xl sm:px-6">
      <div className="flex items-center gap-3">
        <button
          onClick={onOpenMobile}
          className="rounded-lg border border-white/10 p-2 text-slate-300 hover:bg-white/5 lg:hidden"
          aria-label="Open navigation"
        >
          <Menu className="h-4 w-4" />
        </button>

        <div className="hidden items-center gap-2 rounded-lg border border-white/[0.07] bg-[#0e0e17] px-3 py-1.5 text-xs text-slate-400 sm:flex">
          <Terminal className="h-3.5 w-3.5 text-purple-400" />
          <span className="font-mono text-slate-300">{backendWorkspaceRoot}</span>
        </div>
      </div>

      <div className="flex items-center gap-2.5">
        {activeRun && (
          <button
            onClick={() => setActiveSection("monitor")}
            className="hidden items-center gap-2 rounded-full border border-purple-500/25 bg-purple-500/10 px-3 py-1 text-xs text-purple-200 transition hover:bg-purple-500/20 md:flex"
          >
            <span className="h-1.5 w-1.5 rounded-full bg-purple-400" />
            Active: <span className="font-mono text-purple-300">{activeRun.id}</span>
          </button>
        )}

        <div
          className={`flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium ${
            settings.dryRunDefault
              ? "border-purple-500/30 bg-purple-500/10 text-purple-300"
              : "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
          }`}
        >
          <ShieldCheck className="h-3.5 w-3.5" />
          <span>{settings.dryRunDefault ? "Dry-Run Default" : "Live Execution"}</span>
        </div>

        <button
          onClick={() => void retryConnection()}
          className={`flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium transition ${
            backendConnected
              ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300 hover:bg-emerald-500/20"
              : "border-rose-500/35 bg-rose-500/10 text-rose-300 hover:bg-rose-500/20"
          }`}
          title="Click to check FastAPI backend connection"
        >
          {backendConnected ? <Wifi className="h-3 w-3" /> : <WifiOff className="h-3 w-3" />}
          <span className="hidden sm:inline">
            {backendConnected ? "FastAPI Online" : "Backend Offline"}
          </span>
          <RefreshCw className="h-2.5 w-2.5 opacity-70" />
        </button>
      </div>
    </header>
  );
}
