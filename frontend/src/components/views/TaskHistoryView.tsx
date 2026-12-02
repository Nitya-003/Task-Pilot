import { useMemo, useState } from "react";
import { Ban, Copy, Eye, Search, ShieldCheck, Trash2 } from "lucide-react";
import { useTaskPilot } from "../../context/TaskPilotContext";
import type { TaskStatus } from "../../types/task";
import { PiloMascot } from "../mascot/PiloMascot";
import { Card, SectionHeader, StatusBadge } from "../ui/Primitives";

export function TaskHistoryView() {
  const {
    runs,
    setActiveRunId,
    setActiveSection,
    cloneRunToWorkspace,
    cancelTask,
    deleteTask,
    settings,
  } = useTaskPilot();
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<TaskStatus | "all">("all");
  const [selectedRunId, setSelectedRunId] = useState<string>(runs[0]?.id ?? "");

  const filteredRuns = useMemo(() => {
    return runs.filter((run) => {
      const matchesStatus = statusFilter === "all" || run.status === statusFilter;
      const matchesText =
        !search.trim() ||
        run.instruction.toLowerCase().includes(search.toLowerCase()) ||
        run.id.toLowerCase().includes(search.toLowerCase());
      return matchesStatus && matchesText;
    });
  }, [runs, search, statusFilter]);

  const selectedRun = useMemo(
    () => filteredRuns.find((r) => r.id === selectedRunId) ?? filteredRuns[0] ?? null,
    [filteredRuns, selectedRunId]
  );

  return (
    <div className="space-y-6 animate-fade-slide-up">
      <SectionHeader
        title="Task History"
        subtitle="Audit persisted runs in SQLite, inspect verification assertions, cancel pending runs, or clone instructions."
      />

      {/* Search & Status Filters */}
      <Card className="p-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="relative max-w-md flex-1">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by instruction or run ID..."
              className="w-full rounded-xl border border-white/10 bg-[#07070c] py-2 pl-9 pr-3 text-xs text-slate-200 placeholder-slate-500 focus:border-purple-500 focus:outline-none"
            />
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {(["all", "verified", "planned", "awaiting_approval", "failed", "cancelled"] as const).map(
              (status) => (
                <button
                  key={status}
                  onClick={() => setStatusFilter(status)}
                  className={`rounded-lg border px-3 py-1.5 text-xs capitalize transition ${
                    statusFilter === status
                      ? "border-purple-500/50 bg-purple-500/20 text-purple-200"
                      : "border-white/[0.07] bg-[#0b0b12] text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {status.replace("_", " ")}
                </button>
              )
            )}
          </div>
        </div>
      </Card>

      {filteredRuns.length === 0 ? (
        <Card className="flex flex-col items-center justify-center p-12 text-center">
          <PiloMascot
            mood="empty"
            size="md"
            speech={
              runs.length === 0
                ? "No runs recorded in SQLite yet. Create your first mission in Task Workspace!"
                : "No task runs matched your search. Reset filters to view all runs."
            }
            animate={!settings.reducedMotion}
          />
          {runs.length > 0 && (
            <button
              onClick={() => {
                setSearch("");
                setStatusFilter("all");
              }}
              className="mt-4 rounded-xl border border-purple-500/40 bg-purple-500/15 px-4 py-2 text-xs font-medium text-purple-200"
            >
              Reset Filters
            </button>
          )}
        </Card>
      ) : (
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="space-y-3 lg:col-span-7">
            {filteredRuns.map((run) => {
              const isSelected = selectedRun?.id === run.id;
              return (
                <Card
                  key={run.id}
                  highlighted={isSelected}
                  className="cursor-pointer p-4 transition hover:border-purple-500/35"
                >
                  <div onClick={() => setSelectedRunId(run.id)} className="space-y-2.5">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs text-purple-300">{run.id}</span>
                        <span className="rounded bg-white/[0.05] px-2 py-0.5 text-[10px] text-slate-400">
                          {run.dry_run ? "Dry-Run" : "Live"}
                        </span>
                      </div>
                      <StatusBadge status={run.status} />
                    </div>

                    <p className="text-sm font-medium text-white">{run.instruction}</p>

                    <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
                      <span>
                        {run.plan.steps.length} steps &middot; {run.files_affected} files &middot;{" "}
                        {run.duration_ms} ms
                      </span>
                      <span>{new Date(run.created_at).toLocaleString()}</span>
                    </div>
                  </div>
                </Card>
              );
            })}
          </div>

          <Card className="p-5 lg:col-span-5">
            {!selectedRun ? (
              <p className="text-xs text-slate-400">Select a run to inspect details.</p>
            ) : (
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-white">Run Audit · {selectedRun.id}</h3>
                  <StatusBadge status={selectedRun.status} />
                </div>

                <p className="text-xs leading-relaxed text-slate-300">{selectedRun.instruction}</p>

                <div className="flex flex-wrap gap-2">
                  <button
                    onClick={() => {
                      setActiveRunId(selectedRun.id);
                      setActiveSection("monitor");
                    }}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-purple-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-purple-500"
                  >
                    <Eye className="h-3.5 w-3.5" />
                    Monitor
                  </button>
                  <button
                    onClick={() => cloneRunToWorkspace(selectedRun)}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-white/10 bg-[#101019] px-3 py-1.5 text-xs font-medium text-slate-300 hover:bg-white/5"
                  >
                    <Copy className="h-3.5 w-3.5" />
                    Clone
                  </button>
                  {(selectedRun.status === "planned" ||
                    selectedRun.status === "awaiting_approval") && (
                    <button
                      onClick={() => void cancelTask(selectedRun.id)}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-amber-500/35 bg-amber-500/10 px-3 py-1.5 text-xs font-medium text-amber-200 hover:bg-amber-500/20"
                    >
                      <Ban className="h-3.5 w-3.5" />
                      Cancel
                    </button>
                  )}
                  <button
                    onClick={() => void deleteTask(selectedRun.id)}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-rose-500/35 bg-rose-500/10 px-3 py-1.5 text-xs font-medium text-rose-300 hover:bg-rose-500/20"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    Delete
                  </button>
                </div>

                <div className="space-y-2 border-t border-white/[0.07] pt-3">
                  <span className="flex items-center gap-1.5 text-xs font-medium text-slate-300">
                    <ShieldCheck className="h-3.5 w-3.5 text-purple-400" />
                    Verification Summary
                  </span>
                  <p className="text-xs text-slate-400">
                    {selectedRun.verification?.summary ?? "Plan has not been executed yet."}
                  </p>
                  {selectedRun.verification?.checks.map((c, idx) => (
                    <div
                      key={`${c.step_key}-${idx}`}
                      className="rounded-lg border border-white/[0.06] bg-[#08080e] p-2 text-[11px]"
                    >
                      <span className={c.passed ? "text-emerald-400" : "text-rose-400"}>
                        {c.passed ? "PASS" : "FAIL"}
                      </span>{" "}
                      <span className="font-mono text-slate-300">{c.check_name}</span>:{" "}
                      <span className="text-slate-400">{c.message}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
