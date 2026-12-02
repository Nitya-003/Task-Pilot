import { useState } from "react";
import {
  Ban,
  Check,
  CheckCircle2,
  Code2,
  GitBranch,
  Layers,
  Play,
  ShieldCheck,
  SlidersHorizontal,
} from "lucide-react";
import { useTaskPilot } from "../../context/TaskPilotContext";
import { PiloMascot } from "../mascot/PiloMascot";
import { Card, SectionHeader, StatusBadge } from "../ui/Primitives";

export function ExecutionPlannerView() {
  const {
    runs,
    activeRun,
    setActiveRunId,
    setActiveSection,
    executeActiveRun,
    cancelTask,
    updateStepParams,
    settings,
  } = useTaskPilot();
  const [showJson, setShowJson] = useState(false);
  const [draftEdits, setDraftEdits] = useState<Record<string, Record<string, string>>>({});
  const [savedStepKey, setSavedStepKey] = useState<string | null>(null);

  const handleRunPlan = () => {
    setActiveSection("monitor");
    setTimeout(() => {
      void executeActiveRun();
    }, 60);
  };

  const handleSaveStep = async (stepKey: string) => {
    if (!activeRun || !draftEdits[stepKey]) return;
    await updateStepParams(activeRun.id, stepKey, draftEdits[stepKey]);
    setSavedStepKey(stepKey);
    setTimeout(() => setSavedStepKey(null), 1500);
  };

  const canCancel =
    activeRun?.status === "planned" || activeRun?.status === "awaiting_approval";

  return (
    <div className="space-y-6 animate-fade-slide-up">
      <SectionHeader
        title="Execution Planner"
        subtitle="Inspect dynamically generated NetworkX DAG steps, dependencies, and persisted parameters before execution."
        actions={
          activeRun && (
            <div className="flex flex-wrap items-center gap-2.5">
              <button
                onClick={() => setShowJson((v) => !v)}
                className="inline-flex items-center gap-2 rounded-xl border border-white/10 bg-[#101019] px-3.5 py-2 text-xs font-medium text-slate-300 hover:bg-white/5"
              >
                <Code2 className="h-3.5 w-3.5 text-purple-400" />
                {showJson ? "Visual DAG" : "Inspect JSON"}
              </button>
              {canCancel && (
                <button
                  onClick={() => void cancelTask(activeRun.id)}
                  className="inline-flex items-center gap-2 rounded-xl border border-rose-500/35 bg-rose-500/10 px-3.5 py-2 text-xs font-semibold text-rose-300 hover:bg-rose-500/20"
                >
                  <Ban className="h-3.5 w-3.5" />
                  Cancel Plan
                </button>
              )}
              {activeRun.status !== "cancelled" && (
                <button
                  onClick={handleRunPlan}
                  className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-purple-600 to-violet-600 px-4 py-2 text-xs font-semibold text-white shadow-purple-glow transition hover:from-purple-500 hover:to-violet-500"
                >
                  <Play className="h-3.5 w-3.5" />
                  Execute Plan
                </button>
              )}
            </div>
          )
        }
      />

      {/* Run selector bar */}
      {runs.length > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs text-slate-400">Selected Plan:</span>
          {runs.slice(0, 5).map((run) => (
            <button
              key={run.id}
              onClick={() => setActiveRunId(run.id)}
              className={`rounded-xl border px-3 py-1.5 text-xs transition ${
                activeRun?.id === run.id
                  ? "border-purple-500/50 bg-purple-500/20 text-purple-100"
                  : "border-white/[0.08] bg-[#0c0c14] text-slate-400 hover:text-slate-200"
              }`}
            >
              <span className="font-mono">{run.id}</span> ·{" "}
              {run.instruction.length > 28 ? run.instruction.slice(0, 28) + "…" : run.instruction}
            </button>
          ))}
        </div>
      )}

      {!activeRun ? (
        <Card className="flex flex-col items-center justify-center p-12 text-center">
          <PiloMascot
            mood="empty"
            size="md"
            speech="No execution plan selected yet. Head to Task Workspace to generate one!"
            animate={!settings.reducedMotion}
          />
          <button
            onClick={() => setActiveSection("workspace")}
            className="mt-4 rounded-xl bg-purple-600 px-4 py-2 text-xs font-semibold text-white"
          >
            Go to Task Workspace
          </button>
        </Card>
      ) : (
        <>
          <Card highlighted className="p-4 sm:p-5">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs text-purple-300">{activeRun.id}</span>
                  <StatusBadge status={activeRun.status} />
                  <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-[11px] text-emerald-300">
                    <CheckCircle2 className="h-3 w-3" />
                    Acyclic DAG Verified
                  </span>
                </div>
                <p className="text-sm font-medium text-white">{activeRun.instruction}</p>
              </div>
              <div className="flex items-center gap-4 text-xs text-slate-400">
                <span className="flex items-center gap-1.5">
                  <Layers className="h-3.5 w-3.5 text-purple-400" />
                  {activeRun.plan.steps.length} steps
                </span>
                <span className="flex items-center gap-1.5">
                  <GitBranch className="h-3.5 w-3.5 text-purple-400" />
                  {activeRun.plan.edges.length} edges
                </span>
              </div>
            </div>
          </Card>

          {showJson ? (
            <Card className="p-5">
              <pre className="max-h-[460px] overflow-auto rounded-xl bg-[#07070b] p-4 font-mono text-xs text-purple-200">
                {JSON.stringify(activeRun.plan, null, 2)}
              </pre>
            </Card>
          ) : (
            <div className="space-y-3">
              {activeRun.plan.steps.map((step) => {
                const editableEntries = Object.entries(step.params).filter(
                  ([, val]) => typeof val === "string" || typeof val === "number"
                );
                const hasPendingEdit = !!draftEdits[step.step_key];
                const editableLocked =
                  activeRun.status === "running" || activeRun.status === "cancelled";

                return (
                  <Card key={step.step_key} className="p-5">
                    <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
                      <div className="flex-1 space-y-2">
                        <div className="flex flex-wrap items-center gap-2.5">
                          <span className="flex h-6 w-6 items-center justify-center rounded-lg bg-purple-600/30 font-mono text-xs font-bold text-purple-200">
                            {step.order_index + 1}
                          </span>
                          <span className="font-mono text-xs text-slate-400">{step.step_key}</span>
                          <span className="rounded-md border border-purple-500/30 bg-purple-500/15 px-2 py-0.5 font-mono text-xs font-medium text-purple-300">
                            {step.action}
                          </span>
                          <StatusBadge status={step.status} />
                        </div>

                        <p className="text-sm font-medium text-white">{step.description}</p>

                        <div className="flex flex-wrap items-center gap-3 text-xs text-slate-400">
                          <span>
                            Depends on:{" "}
                            <span className="font-mono text-slate-200">
                              {step.depends_on.length > 0 ? step.depends_on.join(", ") : "none (root)"}
                            </span>
                          </span>
                          <span>&middot;</span>
                          <span className="flex items-center gap-1 text-emerald-300/90">
                            <ShieldCheck className="h-3.5 w-3.5" />
                            Expected: {step.expected_outcome}
                          </span>
                        </div>
                      </div>

                      <div className="w-full rounded-xl border border-white/[0.07] bg-[#08080e] p-3 md:w-80">
                        <div className="mb-2 flex items-center justify-between text-[11px] font-medium text-slate-400">
                          <span className="flex items-center gap-1.5">
                            <SlidersHorizontal className="h-3 w-3 text-purple-400" />
                            Step Parameters
                          </span>
                          {hasPendingEdit && !editableLocked && (
                            <button
                              type="button"
                              onClick={() => void handleSaveStep(step.step_key)}
                              className="rounded bg-purple-600 px-2 py-0.5 text-[10px] font-semibold text-white hover:bg-purple-500"
                            >
                              Save
                            </button>
                          )}
                          {savedStepKey === step.step_key && (
                            <span className="inline-flex items-center gap-1 text-[10px] text-emerald-300">
                              <Check className="h-3 w-3" /> Synced
                            </span>
                          )}
                        </div>
                        <div className="space-y-2">
                          {editableEntries.map(([key, value]) => (
                            <div key={key} className="flex items-center gap-2">
                              <span className="w-24 shrink-0 font-mono text-[11px] text-slate-500">
                                {key}
                              </span>
                              <input
                                type="text"
                                disabled={editableLocked}
                                value={
                                  draftEdits[step.step_key]?.[key] ?? String(value)
                                }
                                onChange={(e) =>
                                  setDraftEdits((prev) => ({
                                    ...prev,
                                    [step.step_key]: {
                                      ...prev[step.step_key],
                                      [key]: e.target.value,
                                    },
                                  }))
                                }
                                className="w-full rounded-lg border border-white/10 bg-[#10101a] px-2.5 py-1 font-mono text-[11px] text-purple-100 focus:border-purple-500 focus:outline-none disabled:opacity-50"
                              />
                            </div>
                          ))}
                        </div>
                      </div>
                    </div>
                  </Card>
                );
              })}
            </div>
          )}
        </>
      )}
    </div>
  );
}
