import { useMemo, useState } from "react";
import {
  ArrowRight,
  CheckCircle2,
  Cpu,
  FileCheck2,
  FolderSync,
  Play,
  ShieldAlert,
  Sparkles,
  Zap,
} from "lucide-react";
import { useTaskPilot } from "../../context/TaskPilotContext";
import type { TaskStatus } from "../../types/task";
import { PiloMascot } from "../mascot/PiloMascot";
import { Card, SectionHeader, StatusBadge } from "../ui/Primitives";

const QUICK_MISSIONS = [
  "Create a Python project named StudentManager with folders for src, tests and docs.",
  "Create a folder named Reports and generate a README.md file describing my project.",
  "Organize my selected documents into PDF, image and text folders.",
];

const STATUS_CHART_BUCKETS: { status: TaskStatus; label: string; barColor: string }[] = [
  { status: "verified", label: "Verified", barColor: "bg-emerald-400" },
  { status: "planned", label: "Planned", barColor: "bg-purple-400" },
  { status: "awaiting_approval", label: "Approval", barColor: "bg-amber-400" },
  { status: "failed", label: "Failed", barColor: "bg-rose-400" },
  { status: "cancelled", label: "Cancelled", barColor: "bg-slate-500" },
];

export function DashboardView() {
  const {
    runs,
    backendWorkspaceRoot,
    setActiveRunId,
    setActiveSection,
    createPlanRun,
    settings,
    setDraftInstruction,
  } = useTaskPilot();
  const [hoveredBucket, setHoveredBucket] = useState<string | null>(null);

  const verifiedCount = runs.filter((r) => r.status === "verified").length;
  const completedOrFailed = runs.filter(
    (r) => r.status === "verified" || r.status === "failed"
  ).length;
  const passRate =
    completedOrFailed > 0 ? Math.round((verifiedCount / completedOrFailed) * 100) : 0;
  const totalFiles = runs.reduce((acc, r) => acc + r.files_affected, 0);
  const executedRuns = runs.filter((r) => r.duration_ms > 0);
  const avgDuration =
    executedRuns.length > 0
      ? Math.round(
          executedRuns.reduce((acc, r) => acc + r.duration_ms, 0) / executedRuns.length
        )
      : 0;

  const statusDistribution = useMemo(() => {
    return STATUS_CHART_BUCKETS.map((bucket) => ({
      ...bucket,
      count: runs.filter((r) => r.status === bucket.status).length,
    }));
  }, [runs]);

  const maxBucketCount = Math.max(1, ...statusDistribution.map((b) => b.count));

  const handleLaunchMission = async (prompt: string) => {
    setDraftInstruction(prompt);
    const created = await createPlanRun(prompt, settings.dryRunDefault);
    if (created) {
      setActiveSection("planner");
    }
  };

  return (
    <div className="space-y-6 animate-fade-slide-up">
      <SectionHeader
        title="Command Dashboard"
        subtitle="Live metrics derived directly from SQLite task history, execution logs, and filesystem verification."
        actions={
          <button
            onClick={() => setActiveSection("workspace")}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-purple-600 to-violet-600 px-4 py-2 text-sm font-medium text-white shadow-purple-glow transition hover:from-purple-500 hover:to-violet-500"
          >
            <Sparkles className="h-4 w-4" />
            New Task Mission
          </button>
        }
      />

      {/* Hero Welcome Banner with Pilo Mascot */}
      <Card highlighted className="relative overflow-hidden p-5 sm:p-6">
        <div className="pointer-events-none absolute -right-14 -top-14 h-56 w-56 rounded-full bg-purple-600/15 blur-3xl" />
        <div className="flex flex-col items-start justify-between gap-6 md:flex-row md:items-center">
          <div className="flex items-center gap-5">
            <PiloMascot
              size="md"
              mood={runs.length === 0 ? "empty" : "idle"}
              animate={!settings.reducedMotion}
              className="shrink-0"
            />
            <div className="space-y-2">
              <div className="inline-flex items-center gap-2 rounded-full border border-purple-500/30 bg-purple-500/10 px-3 py-0.5 text-xs font-medium text-purple-300">
                <Cpu className="h-3.5 w-3.5" />
                4-Stage Cognitive Pipeline Active
              </div>
              <h2 className="text-lg font-semibold text-white sm:text-xl">
                Workspace confined to{" "}
                <span className="font-mono text-purple-300">{backendWorkspaceRoot}</span>
              </h2>
              <p className="max-w-xl text-sm text-slate-400">
                Submit a natural-language command to decompose tasks, construct a NetworkX DAG &
                Semantic Network, execute real file actions, and verify post-conditions.
              </p>
            </div>
          </div>

          <div className="flex w-full flex-col gap-2 md:w-auto">
            <span className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
              One-Click Missions
            </span>
            {QUICK_MISSIONS.map((mission) => (
              <button
                key={mission}
                onClick={() => void handleLaunchMission(mission)}
                className="group flex items-center justify-between gap-3 rounded-xl border border-white/[0.08] bg-[#0c0c14]/90 px-3.5 py-2 text-left text-xs text-slate-200 transition hover:border-purple-500/40 hover:bg-purple-500/10"
              >
                <span className="max-w-[270px] truncate">{mission}</span>
                <ArrowRight className="h-3.5 w-3.5 shrink-0 text-slate-500 transition group-hover:translate-x-0.5 group-hover:text-purple-400" />
              </button>
            ))}
          </div>
        </div>
      </Card>

      {/* KPI Metrics Row */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Card className="p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-400">Recorded Task Runs</span>
            <div className="rounded-lg bg-purple-500/15 p-2 text-purple-400">
              <Zap className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-3 flex items-baseline justify-between">
            <span className="text-2xl font-bold text-white">{runs.length}</span>
            <span className="text-xs text-purple-300">SQLite persisted</span>
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-400">Verification Pass Rate</span>
            <div className="rounded-lg bg-emerald-500/15 p-2 text-emerald-400">
              <CheckCircle2 className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-3 flex items-baseline justify-between">
            <span className="text-2xl font-bold text-white">
              {completedOrFailed > 0 ? `${passRate}%` : "—"}
            </span>
            <span className="text-xs text-emerald-300">
              {verifiedCount}/{completedOrFailed} verified
            </span>
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-400">Files Automated</span>
            <div className="rounded-lg bg-violet-500/15 p-2 text-violet-300">
              <FolderSync className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-3 flex items-baseline justify-between">
            <span className="text-2xl font-bold text-white">{totalFiles}</span>
            <span className="text-xs text-slate-400">Disk operations</span>
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-400">Avg Execution Time</span>
            <div className="rounded-lg bg-sky-500/15 p-2 text-sky-400">
              <FileCheck2 className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-3 flex items-baseline justify-between">
            <span className="text-2xl font-bold text-white">
              {executedRuns.length > 0 ? `${avgDuration} ms` : "—"}
            </span>
            <span className="text-xs text-sky-300">{executedRuns.length} executed</span>
          </div>
        </Card>
      </div>

      {/* Real SQLite Status Distribution Chart + Recent Runs */}
      <div className="grid gap-6 lg:grid-cols-5">
        <Card className="p-5 lg:col-span-3">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-sm font-semibold text-white">Task Status Distribution</h3>
              <p className="text-xs text-slate-400">
                Real-time breakdown of persisted task runs in SQLite
              </p>
            </div>
          </div>

          {runs.length === 0 ? (
            <div className="flex h-52 flex-col items-center justify-center text-center">
              <PiloMascot
                mood="empty"
                size="sm"
                speech="No runs in SQLite yet. Launch a mission above to populate live analytics!"
                animate={!settings.reducedMotion}
              />
            </div>
          ) : (
            <div className="mt-6 grid h-48 grid-cols-5 items-end gap-4 pt-6">
              {statusDistribution.map((bucket) => {
                const heightPct =
                  bucket.count === 0 ? 6 : Math.round((bucket.count / maxBucketCount) * 100);
                const isHovered = hoveredBucket === bucket.status;
                return (
                  <div
                    key={bucket.status}
                    onMouseEnter={() => setHoveredBucket(bucket.status)}
                    onMouseLeave={() => setHoveredBucket(null)}
                    className="relative flex h-full cursor-pointer flex-col items-center justify-end gap-2"
                  >
                    {isHovered && (
                      <div className="absolute -top-8 z-10 whitespace-nowrap rounded-lg border border-purple-500/30 bg-[#141222] px-2.5 py-1 text-[10px] text-slate-200 shadow-purple-glow">
                        {bucket.label}: {bucket.count} run(s)
                      </div>
                    )}
                    <div className="flex h-36 w-full max-w-[46px] items-end justify-center">
                      <div
                        className={`w-full rounded-t-lg transition-all duration-300 ${bucket.barColor}`}
                        style={{
                          height: `${heightPct}%`,
                          opacity: bucket.count === 0 ? 0.2 : 0.9,
                        }}
                      />
                    </div>
                    <span className="text-[11px] text-slate-400">
                      {bucket.label} ({bucket.count})
                    </span>
                  </div>
                );
              })}
            </div>
          )}
        </Card>

        {/* Recent Task Runs */}
        <Card className="p-5 lg:col-span-2">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-white">Recent Runs</h3>
            <button
              onClick={() => setActiveSection("history")}
              className="text-xs font-medium text-purple-400 hover:text-purple-300"
            >
              View all
            </button>
          </div>

          {runs.length === 0 ? (
            <p className="mt-4 text-xs text-slate-400">
              No recorded task runs yet. Create a plan in Task Workspace to begin.
            </p>
          ) : (
            <div className="mt-4 space-y-2.5">
              {runs.slice(0, 4).map((run) => (
                <div
                  key={run.id}
                  onClick={() => {
                    setActiveRunId(run.id);
                    setActiveSection("monitor");
                  }}
                  className="group cursor-pointer rounded-xl border border-white/[0.06] bg-[#0d0d16] p-3 transition hover:border-purple-500/35 hover:bg-purple-500/[0.06]"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[11px] text-purple-300">{run.id}</span>
                    <StatusBadge status={run.status} />
                  </div>
                  <p className="mt-1.5 line-clamp-1 text-xs font-medium text-slate-200 group-hover:text-white">
                    {run.instruction}
                  </p>
                  <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
                    <span>{run.plan.steps.length} DAG steps</span>
                    <span className="inline-flex items-center gap-1 text-purple-400 opacity-0 transition group-hover:opacity-100">
                      Inspect <Play className="h-3 w-3" />
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}

          <div className="mt-4 flex items-center gap-2 rounded-xl border border-white/[0.06] bg-[#0a0a11] p-3 text-[11px] text-slate-400">
            <ShieldAlert className="h-4 w-4 shrink-0 text-purple-400" />
            <span>Path-traversal protection blocks any target outside WORKSPACE_ROOT.</span>
          </div>
        </Card>
      </div>
    </div>
  );
}
