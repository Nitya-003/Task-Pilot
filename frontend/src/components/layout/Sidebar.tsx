import {
  Activity,
  FolderKanban,
  GitBranch,
  History,
  LayoutDashboard,
  Network,
  Settings,
  Sparkles,
  X,
} from "lucide-react";
import { useTaskPilot } from "../../context/TaskPilotContext";
import type { NavSection } from "../../types/task";
import { PiloMascot } from "../mascot/PiloMascot";

const NAV_ITEMS: { id: NavSection; label: string; icon: typeof LayoutDashboard; badge?: string }[] = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "workspace", label: "Task Workspace", icon: FolderKanban },
  { id: "semantic", label: "Semantic Network", icon: Network },
  { id: "planner", label: "Execution Planner", icon: GitBranch },
  { id: "monitor", label: "Live Monitor", icon: Activity },
  { id: "history", label: "Task History", icon: History },
  { id: "settings", label: "Settings", icon: Settings },
];

interface SidebarProps {
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

export function Sidebar({ mobileOpen, onCloseMobile }: SidebarProps) {
  const { activeSection, setActiveSection, isExecuting, activeRun, settings } = useTaskPilot();

  const handleSelect = (id: NavSection) => {
    setActiveSection(id);
    onCloseMobile();
  };

  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/75 backdrop-blur-sm lg:hidden"
          onClick={onCloseMobile}
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-white/[0.07] bg-[#08080e]/95 backdrop-blur-xl transition-transform duration-300 lg:static lg:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        {/* Brand Logo */}
        <div className="flex h-16 items-center justify-between border-b border-white/[0.06] px-5">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-purple-600 to-violet-800 shadow-purple-glow">
              <Sparkles className="h-4.5 w-4.5 text-white" />
            </div>
            <div>
              <div className="flex items-center gap-1.5">
                <span className="text-base font-semibold tracking-tight text-white">TaskPilot</span>
                <span className="rounded bg-purple-500/20 px-1.5 py-0.5 text-[10px] font-medium text-purple-300">
                  MVP
                </span>
              </div>
              <p className="text-[11px] text-slate-500">Autonomous File Agent</p>
            </div>
          </div>
          <button
            onClick={onCloseMobile}
            className="rounded-lg p-1 text-slate-400 hover:bg-white/5 hover:text-white lg:hidden"
            aria-label="Close navigation"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Navigation Links */}
        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
          <p className="px-3 pb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
            Agent Console
          </p>
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeSection === item.id;
            return (
              <button
                key={item.id}
                onClick={() => handleSelect(item.id)}
                className={`group flex w-full items-center justify-between rounded-xl px-3 py-2.5 text-left text-sm font-medium transition-all duration-150 ${
                  active
                    ? "bg-gradient-to-r from-purple-600/25 via-purple-500/15 to-transparent text-white border border-purple-500/30 shadow-[inset_0_1px_0_rgba(255,255,255,0.06)]"
                    : "text-slate-400 hover:bg-white/[0.04] hover:text-slate-100 border border-transparent"
                }`}
              >
                <span className="flex items-center gap-3">
                  <Icon
                    className={`h-4 w-4 transition-colors ${
                      active ? "text-purple-400" : "text-slate-500 group-hover:text-purple-300"
                    }`}
                  />
                  {item.label}
                </span>

                {item.id === "monitor" && isExecuting && (
                  <span className="flex h-2 w-2 rounded-full bg-purple-400 animate-ping" />
                )}
                {item.id === "planner" && activeRun && (
                  <span className="rounded-md bg-white/[0.06] px-1.5 py-0.5 text-[10px] text-slate-300">
                    {activeRun.plan.steps.length}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        {/* Mascot Status Card */}
        <div className="m-3 rounded-2xl border border-purple-500/20 bg-gradient-to-b from-purple-950/40 to-[#0b0b12] p-3.5">
          <div className="flex items-center gap-3">
            <PiloMascot
              size="xs"
              mood={isExecuting ? "working" : "idle"}
              animate={!settings.reducedMotion}
            />
            <div className="min-w-0 flex-1">
              <p className="text-xs font-semibold text-white">Pilo Co-Pilot</p>
              <p className="truncate text-[11px] text-purple-300/80">
                {isExecuting ? "Orchestrating DAG..." : "Sandbox armed & ready"}
              </p>
            </div>
          </div>
          <div className="mt-3 flex items-center justify-between border-t border-white/[0.06] pt-2.5 text-[11px] text-slate-400">
            <span>Mode</span>
            <span className="font-mono text-purple-300">{settings.aiProvider}</span>
          </div>
        </div>
      </aside>
    </>
  );
}
