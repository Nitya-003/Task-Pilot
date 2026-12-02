import {
  Ban,
  CheckCircle2,
  Loader2,
  Play,
  RefreshCw,
  RotateCcw,
  ShieldAlert,
  ShieldCheck,
  Terminal,
  XCircle,
} from "lucide-react";
import { useTaskPilot } from "../../context/TaskPilotContext";
import { PiloMascot, type MascotMood } from "../mascot/PiloMascot";
import { Card, SectionHeader, StatusBadge } from "../ui/Primitives";

export function LiveMonitorView() {
  const {
    activeRun,
    activeRunLogs,
    isExecuting,
    executeActiveRun,
    approveAndExecuteActiveRun,
    cancelTask,
    setActiveSection,
    settings,
  } = useTaskPilot();

  const completedSteps =
    activeRun?.plan.steps.filter((s) => s.status === "completed" || s.status === "verified")
      .length ?? 0;
  const totalSteps = activeRun?.plan.steps.length ?? 0;
  const progressPct = totalSteps > 0 ? Math.round((completedSteps / totalSteps) * 100) : 0;

  const awaitingApproval = activeRun?.status === "awaiting_approval";
  const canCancel =
    activeRun?.status === "planned" || activeRun?.status === "awaiting_approval";
  const isCancelled = activeRun?.status === "cancelled";

  const mascotMood: MascotMood = isExecuting
    ? "working"
    : activeRun?.status === "verified"
      ? "verified"
      : activeRun?.status === "failed" || awaitingApproval || isCancelled
        ? "alert"
        : "idle";

  const mascotSpeech = isExecuting
    ? "Executing topological steps on real workspace filesystem..."
    : awaitingApproval
      ? "Destructive operation detected! User approval required before continuing."
      : isCancelled
        ? "This task run was cancelled before execution."
        : activeRun?.status === "verified"
          ? "Execution complete! Every filesystem post-condition passed."
          : activeRun?.status === "failed"
            ? "Execution failed or halted by workspace safety guard."
            : "Ready to execute this plan inside WORKSPACE_ROOT.";

  return (
    <div className="space-y-6 animate-fade-slide-up">
      <SectionHeader
        title="Live Execution Monitor"
        subtitle="Real execution status, SQLite audit logs, failure recovery, cancellation, and verification checks."
        actions={
          activeRun &&
          !isCancelled && (
            <div className="flex flex-wrap items-center gap-2.5">
              {canCancel && (
                <button
                  onClick={() => void cancelTask(activeRun.id)}
                  disabled={isExecuting}
                  className="inline-flex items-center gap-2 rounded-xl border border-rose-500/35 bg-rose-500/10 px-3.5 py-2 text-xs font-semibold text-rose-300 transition hover:bg-rose-500/20 disabled:opacity-40"
                >
                  <Ban className="h-3.5 w-3.5" />
                  Cancel Task
                </button>
              )}
              <button
                onClick={() => void executeActiveRun(true)}
                disabled={isExecuting}
                className="inline-flex items-center gap-2 rounded-xl border border-purple-500/35 bg-purple-500/10 px-3.5 py-2 text-xs font-semibold text-purple-200 transition hover:bg-purple-500/20 disabled:opacity-40"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Run Dry-Run
              </button>
              {awaitingApproval ? (
                <button
                  onClick={() => void approveAndExecuteActiveRun(false)}
                  disabled={isExecuting}
                  className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-amber-500 to-rose-600 px-4 py-2 text-xs font-semibold text-white shadow-purple-glow transition hover:from-amber-400 hover:to-rose-500 disabled:opacity-40"
                >
                  <ShieldCheck className="h-3.5 w-3.5" />
                  Approve & Execute Live
                </button>
              ) : (
                <button
                  onClick={() => void executeActiveRun(false)}
                  disabled={isExecuting}
                  className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-purple-600 to-violet-600 px-4 py-2 text-xs font-semibold text-white shadow-purple-glow transition hover:from-purple-500 hover:to-violet-500 disabled:opacity-40"
                >
                  {isExecuting ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Play className="h-3.5 w-3.5" />
                  )}
                  {isExecuting ? "Executing..." : "Execute Live"}
                </button>
              )}
            </div>
          )
        }
      />

      {!activeRun ? (
        <Card className="flex flex-col items-center justify-center p-12 text-center">
          <PiloMascot
            mood="empty"
            size="md"
            speech="No active task run loaded. Start from Task Workspace or Task History!"
            animate={!settings.reducedMotion}
          />
          <button
            onClick={() => setActiveSection("workspace")}
            className="mt-4 rounded-xl bg-purple-600 px-4 py-2 text-xs font-semibold text-white"
          >
            Open Task Workspace
          </button>
        </Card>
      ) : (
        <>
          <Card highlighted className="p-5">
            <div className="flex flex-col items-center justify-between gap-6 md:flex-row">
              <div className="w-full flex-1 space-y-3">
                <div className="flex flex-wrap items-center gap-2.5">
                  <span className="font-mono text-xs text-purple-300">{activeRun.id}</span>
                  <StatusBadge status={activeRun.status} />
                  <span className="rounded-full border border-white/10 bg-white/[0.04] px-2.5 py-0.5 text-[11px] text-slate-300">
                    {activeRun.dry_run ? "Dry-Run Mode" : "Live Filesystem"}
                  </span>
                  {activeRun.intent_analysis?.used_fallback && (
                    <span className="rounded-full border border-amber-400/30 bg-amber-400/10 px-2.5 py-0.5 text-[11px] text-amber-200">
                      Deterministic Fallback
                    </span>
                  )}
                </div>

                <h2 className="text-base font-semibold text-white">{activeRun.instruction}</h2>

                {awaitingApproval && activeRun.approval_reason && (
                  <div className="rounded-xl border border-amber-400/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
                    <strong>Approval Required:</strong> {activeRun.approval_reason}
                  </div>
                )}

                <div className="space-y-1.5">
                  <div className="flex items-center justify-between text-xs text-slate-400">
                    <span>
                      Pipeline Progress ({completedSteps}/{totalSteps} steps)
                    </span>
                    <span className="font-mono text-purple-300">{progressPct}%</span>
                  </div>
                  <div className="h-2.5 w-full overflow-hidden rounded-full bg-[#090910]">
                    <div
                      className={`h-full rounded-full transition-all duration-500 ${
                        activeRun.status === "failed"
                          ? "bg-gradient-to-r from-rose-600 to-rose-400"
                          : "bg-gradient-to-r from-purple-600 via-violet-500 to-emerald-400"
                      }`}
                      style={{ width: `${activeRun.status === "failed" ? 100 : progressPct}%` }}
                    />
                  </div>
                </div>
              </div>

              <div className="shrink-0">
                <PiloMascot
                  size="sm"
                  mood={mascotMood}
                  speech={mascotSpeech}
                  animate={!settings.reducedMotion}
                />
              </div>
            </div>
          </Card>

          <div className="grid gap-6 lg:grid-cols-12">
            {/* Step Execution Pipeline */}
            <Card className="p-5 lg:col-span-6">
              <h3 className="text-sm font-semibold text-white">Step Execution Pipeline</h3>
              <div className="mt-4 space-y-3">
                {activeRun.plan.steps.map((step) => {
                  const isRunning = step.status === "running";
                  const isVerified = step.status === "verified" || step.status === "completed";
                  const isFailed = step.status === "failed";
                  return (
                    <div
                      key={step.step_key}
                      className={`rounded-xl border p-3.5 transition-all duration-300 ${
                        isRunning
                          ? "border-purple-500/50 bg-purple-500/10 shadow-purple-glow"
                          : isFailed
                            ? "border-rose-500/35 bg-rose-500/10"
                            : isVerified
                              ? "border-emerald-500/25 bg-[#0b1212]"
                              : "border-white/[0.06] bg-[#0b0b13]"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2.5">
                          {isRunning ? (
                            <Loader2 className="h-4 w-4 animate-spin text-purple-400" />
                          ) : isVerified ? (
                            <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                          ) : isFailed ? (
                            <XCircle className="h-4 w-4 text-rose-400" />
                          ) : (
                            <span className="h-2.5 w-2.5 rounded-full bg-slate-600" />
                          )}
                          <span className="font-mono text-xs text-purple-300">{step.step_key}</span>
                          <span className="font-mono text-xs font-semibold text-white">
                            {step.action}
                          </span>
                        </div>
                        <StatusBadge status={step.status} />
                      </div>
                      <p className="mt-2 text-xs text-slate-300">{step.description}</p>
                    </div>
                  );
                })}
              </div>
            </Card>

            {/* Right: SQLite Logs, Failure Recovery & Post-Condition Verifier */}
            <div className="space-y-6 lg:col-span-6">
              {activeRun.recovery_attempts && activeRun.recovery_attempts.length > 0 && (
                <Card className="border-amber-400/30 p-5">
                  <div className="flex items-center justify-between">
                    <h3 className="flex items-center gap-2 text-sm font-semibold text-white">
                      <RefreshCw className="h-4 w-4 text-amber-400" />
                      Failure Recovery Engine
                    </h3>
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                        activeRun.recovery_attempts[0].recovered
                          ? "bg-emerald-500/15 text-emerald-300"
                          : "bg-rose-500/15 text-rose-300"
                      }`}
                    >
                      {activeRun.recovery_attempts[0].recovered ? "RECOVERED" : "UNRECOVERED"}
                    </span>
                  </div>
                  <div className="mt-3 space-y-2 text-xs">
                    {activeRun.recovery_attempts.map((att) => (
                      <div
                        key={att.attempt_number}
                        className="space-y-1 rounded-lg border border-white/[0.06] bg-[#0a0a12] p-3"
                      >
                        <div className="font-mono text-[11px] text-amber-300">
                          Strategy: {att.strategy} (step: {att.failed_step_key})
                        </div>
                        <div className="text-slate-300">Reason: {att.failure_reason}</div>
                        <div className="text-slate-400">Reassessment: {att.reassessed_state}</div>
                      </div>
                    ))}
                  </div>
                </Card>
              )}

              <Card className="p-5">
                <div className="flex items-center justify-between">
                  <h3 className="flex items-center gap-2 text-sm font-semibold text-white">
                    <Terminal className="h-4 w-4 text-purple-400" />
                    SQLite Execution Logs
                  </h3>
                  <span className="font-mono text-[11px] text-slate-500">
                    {activeRunLogs.length} events
                  </span>
                </div>

                <div className="mt-3 max-h-60 space-y-2 overflow-y-auto rounded-xl border border-white/[0.06] bg-[#06060a] p-3 font-mono text-[11px]">
                  {activeRunLogs.length === 0 ? (
                    <p className="text-slate-500">
                      No execution events recorded yet. Trigger &quot;Execute Live&quot; or
                      &quot;Run Dry-Run&quot;.
                    </p>
                  ) : (
                    activeRunLogs.map((log) => (
                      <div key={log.id} className="leading-relaxed">
                        <span className="text-slate-500">
                          [{new Date(log.created_at).toLocaleTimeString()}]
                        </span>{" "}
                        <span className={log.success ? "text-emerald-400" : "text-rose-400"}>
                          {log.success ? "PASS" : "FAIL"}
                        </span>{" "}
                        <span className="text-purple-300">{log.step_key}</span>{" "}
                        <span className="text-slate-200">{log.message}</span>
                      </div>
                    ))
                  )}
                </div>
              </Card>

              <Card className="p-5">
                <div className="flex items-center justify-between">
                  <h3 className="flex items-center gap-2 text-sm font-semibold text-white">
                    {activeRun.verification?.passed === false ? (
                      <ShieldAlert className="h-4 w-4 text-rose-400" />
                    ) : (
                      <ShieldCheck className="h-4 w-4 text-emerald-400" />
                    )}
                    Post-Condition Verification
                  </h3>
                  {activeRun.verification && (
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                        activeRun.verification.passed
                          ? "bg-emerald-500/15 text-emerald-300"
                          : "bg-rose-500/15 text-rose-300"
                      }`}
                    >
                      {activeRun.verification.passed ? "VERIFIED" : "FAILED"}
                    </span>
                  )}
                </div>

                {!activeRun.verification ? (
                  <p className="mt-3 text-xs text-slate-400">
                    TaskVerifier will assert filesystem post-conditions once execution completes.
                  </p>
                ) : (
                  <div className="mt-3 space-y-2.5">
                    <p className="text-xs text-slate-300">{activeRun.verification.summary}</p>
                    {activeRun.verification.checks.map((chk, idx) => (
                      <div
                        key={`${chk.step_key}-${idx}`}
                        className="flex items-start justify-between gap-3 rounded-lg border border-white/[0.06] bg-[#0a0a12] p-2.5 text-xs"
                      >
                        <div>
                          <div className="font-mono text-[11px] text-purple-300">
                            {chk.check_name} ({chk.step_key})
                          </div>
                          <div className="mt-0.5 text-slate-400">{chk.message}</div>
                        </div>
                        {chk.passed ? (
                          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
                        ) : (
                          <XCircle className="h-4 w-4 shrink-0 text-rose-400" />
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </Card>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
