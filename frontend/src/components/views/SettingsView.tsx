import { useState } from "react";
import { Check, Cpu, RotateCcw, Shield, Sparkles } from "lucide-react";
import { useTaskPilot } from "../../context/TaskPilotContext";
import type { TaskPilotSettings } from "../../types/task";
import { PiloMascot } from "../mascot/PiloMascot";
import { Card, SectionHeader } from "../ui/Primitives";

export function SettingsView() {
  const { settings, backendWorkspaceRoot, backendConnected, updateSettings, resetSettings } =
    useTaskPilot();
  const [savedBanner, setSavedBanner] = useState(false);

  const handlePatch = (patch: Partial<TaskPilotSettings>) => {
    updateSettings(patch);
    setSavedBanner(true);
    setTimeout(() => setSavedBanner(false), 1600);
  };

  return (
    <div className="space-y-6 animate-fade-slide-up">
      <SectionHeader
        title="Settings"
        subtitle="Inspect server-enforced sandbox boundaries and configure active AI provider and UI preferences."
        actions={
          <div className="flex items-center gap-3">
            {savedBanner && (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-xs text-emerald-300">
                <Check className="h-3.5 w-3.5" /> Saved
              </span>
            )}
            <button
              onClick={resetSettings}
              className="inline-flex items-center gap-1.5 rounded-xl border border-white/10 bg-[#101019] px-3.5 py-2 text-xs font-medium text-slate-300 hover:bg-white/5"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Reset Defaults
            </button>
          </div>
        }
      />

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Server-Enforced Safety & Execution Defaults */}
        <Card className="space-y-5 p-5">
          <div className="flex items-center gap-2.5">
            <div className="rounded-lg bg-purple-500/15 p-2 text-purple-400">
              <Shield className="h-4 w-4" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-white">Workspace & Safety Policy</h3>
              <p className="text-xs text-slate-400">
                Enforced server-side by FastAPI (app/core/config.py &amp; safety.py)
              </p>
            </div>
          </div>

          <div className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-slate-300">
                Active Server WORKSPACE_ROOT ({backendConnected ? "Connected" : "Offline"})
              </label>
              <div className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#08080e] px-3 py-2 font-mono text-xs text-purple-200">
                {backendWorkspaceRoot}
              </div>
              <p className="mt-1 text-[11px] text-slate-500">
                Configured via <code className="font-mono">TASKPILOT_WORKSPACE_ROOT</code> in{" "}
                <code className="font-mono">.env</code> so the browser cannot weaken filesystem
                confinement.
              </p>
            </div>

            <div className="flex items-center justify-between rounded-xl border border-white/[0.06] bg-[#0a0a12] p-3">
              <div>
                <p className="text-xs font-medium text-white">Default Dry-Run Mode</p>
                <p className="text-[11px] text-slate-400">
                  Pre-select Dry-Run preview when composing new plans
                </p>
              </div>
              <input
                type="checkbox"
                checked={settings.dryRunDefault}
                onChange={(e) => handlePatch({ dryRunDefault: e.target.checked })}
                className="h-4 w-4 rounded border-purple-500/40 bg-[#0b0b12] text-purple-600"
              />
            </div>

            <div className="rounded-xl border border-emerald-500/20 bg-emerald-950/15 p-3 text-xs text-emerald-200/90">
              Path traversal blocking, shell-execution prohibition, and user approval for
              destructive actions are permanently active on the backend.
            </div>
          </div>
        </Card>

        {/* AI Provider Selection */}
        <Card className="space-y-5 p-5">
          <div className="flex items-center gap-2.5">
            <div className="rounded-lg bg-purple-500/15 p-2 text-purple-400">
              <Cpu className="h-4 w-4" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-white">AI Intent Provider</h3>
              <p className="text-xs text-slate-400">
                Sent to <code className="font-mono">POST /api/tasks/plan</code>; falls back to
                deterministic NLU if LLM keys are not configured on the backend
              </p>
            </div>
          </div>

          <div className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-slate-300">Requested Provider</label>
              <div className="mt-1.5 grid grid-cols-2 gap-2 sm:grid-cols-4">
                {(["rule_based", "openai", "gemini", "ollama"] as const).map((provider) => (
                  <button
                    key={provider}
                    type="button"
                    onClick={() => handlePatch({ aiProvider: provider })}
                    className={`rounded-xl border px-3 py-2 font-mono text-xs transition ${
                      settings.aiProvider === provider
                        ? "border-purple-500/50 bg-purple-500/20 text-purple-200"
                        : "border-white/[0.08] bg-[#0a0a12] text-slate-400 hover:text-white"
                    }`}
                  >
                    {provider}
                  </button>
                ))}
              </div>
            </div>

            <p className="text-[11px] leading-relaxed text-slate-400">
              To enable external LLM providers (<code className="font-mono">openai</code>,{" "}
              <code className="font-mono">gemini</code>, or local{" "}
              <code className="font-mono">ollama</code>), configure{" "}
              <code className="font-mono">TASKPILOT_LLM_MODEL</code> and{" "}
              <code className="font-mono">TASKPILOT_LLM_API_KEY</code> in the backend{" "}
              <code className="font-mono">.env</code> file.
            </p>
          </div>
        </Card>

        {/* Mascot & UI Preferences */}
        <Card highlighted className="p-5 lg:col-span-2">
          <div className="flex flex-col items-start justify-between gap-6 sm:flex-row sm:items-center">
            <div className="flex items-center gap-4">
              <PiloMascot size="sm" mood="idle" animate={!settings.reducedMotion} />
              <div>
                <h3 className="flex items-center gap-2 text-sm font-semibold text-white">
                  <Sparkles className="h-4 w-4 text-purple-400" />
                  Pilo Co-Pilot &amp; Interface Preferences
                </h3>
                <p className="mt-0.5 text-xs text-slate-400">
                  Customize Pilo&apos;s contextual tips and UI motion behavior.
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-6">
              <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-200">
                <input
                  type="checkbox"
                  checked={settings.showMascotHints}
                  onChange={(e) => handlePatch({ showMascotHints: e.target.checked })}
                  className="h-4 w-4 rounded border-purple-500/40 bg-[#0b0b12] text-purple-600"
                />
                Show Pilo contextual tips
              </label>

              <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-200">
                <input
                  type="checkbox"
                  checked={settings.reducedMotion}
                  onChange={(e) => handlePatch({ reducedMotion: e.target.checked })}
                  className="h-4 w-4 rounded border-purple-500/40 bg-[#0b0b12] text-purple-600"
                />
                Reduced motion
              </label>
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
}
