import { useMemo, useState, type FormEvent } from "react";
import {
  ArrowRight,
  ChevronDown,
  ChevronRight,
  File,
  Folder,
  FolderOpen,
  Play,
  RefreshCw,
  ShieldCheck,
  ShieldX,
  Sparkles,
  Wand2,
} from "lucide-react";
import { useTaskPilot } from "../../context/TaskPilotContext";
import { simulatePlanFromInstruction } from "../../data/plannerHelpers";
import { PiloMascot } from "../mascot/PiloMascot";
import { Card, SectionHeader } from "../ui/Primitives";

const PROMPT_TEMPLATES = [
  "Create a Python project named StudentManager with folders for src, tests and docs.",
  "Create a folder named Reports and generate a README.md file describing my project.",
  "Organize my selected documents into PDF, image and text folders.",
  "Create folder Briefs, write Briefs/summary.txt with content 'AI Ready', and read Briefs/summary.txt",
  "Copy Documents/budget_2026.csv into ../external_backup",
];

export function TaskWorkspaceView() {
  const {
    workspaceTree,
    backendWorkspaceRoot,
    refreshWorkspaceAndRuns,
    settings,
    draftInstruction,
    setDraftInstruction,
    createPlanRun,
    setActiveSection,
    executeActiveRun,
    backendConnected,
  } = useTaskPilot();

  const [dryRun, setDryRun] = useState(settings.dryRunDefault);
  const [expandedFolders, setExpandedFolders] = useState<Record<string, boolean>>({});
  const [isPlanning, setIsPlanning] = useState(false);

  const livePreview = useMemo(() => {
    if (!draftInstruction.trim()) return null;
    return simulatePlanFromInstruction(draftInstruction.trim(), "preview");
  }, [draftInstruction]);

  const toggleFolder = (id: string) => {
    setExpandedFolders((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const handleBuildPlan = async (e: FormEvent) => {
    e.preventDefault();
    if (!draftInstruction.trim() || isPlanning) return;
    setIsPlanning(true);
    const created = await createPlanRun(draftInstruction.trim(), dryRun);
    setIsPlanning(false);
    if (created) {
      setActiveSection("planner");
    }
  };

  const handlePlanAndExecute = async () => {
    if (!draftInstruction.trim() || isPlanning) return;
    setIsPlanning(true);
    const created = await createPlanRun(draftInstruction.trim(), dryRun);
    setIsPlanning(false);
    if (created) {
      setActiveSection("monitor");
      setTimeout(() => {
        void executeActiveRun(dryRun);
      }, 60);
    }
  };

  return (
    <div className="space-y-6 animate-fade-slide-up">
      <SectionHeader
        title="Task Workspace"
        subtitle="Submit natural-language instructions to the AI pipeline and inspect the live confined workspace."
      />

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Natural-Language Composer & Live Intent Preview */}
        <div className="space-y-6 lg:col-span-7">
          <Card highlighted className="p-5 sm:p-6">
            <form onSubmit={handleBuildPlan} className="space-y-4">
              <div className="flex items-center justify-between">
                <label
                  htmlFor="workspace-instruction"
                  className="flex items-center gap-2 text-sm font-semibold text-white"
                >
                  <Wand2 className="h-4 w-4 text-purple-400" />
                  Instruction Prompt
                </label>
                <span className="rounded-full border border-purple-500/30 bg-purple-500/10 px-2.5 py-0.5 font-mono text-[11px] text-purple-300">
                  {settings.aiProvider}
                </span>
              </div>

              <textarea
                id="workspace-instruction"
                rows={4}
                value={draftInstruction}
                onChange={(e) => setDraftInstruction(e.target.value)}
                placeholder='Describe your task, e.g. "Create a Python project named StudentManager with folders for src, tests and docs."'
                className="w-full rounded-xl border border-white/10 bg-[#07070c] p-3.5 text-sm text-slate-100 placeholder-slate-500 transition focus:border-purple-500 focus:outline-none focus:ring-2 focus:ring-purple-500/20"
              />

              <div className="space-y-1.5">
                <span className="text-[11px] font-medium text-slate-400">
                  Example workflows:
                </span>
                <div className="flex flex-wrap gap-1.5">
                  {PROMPT_TEMPLATES.map((tpl) => (
                    <button
                      key={tpl}
                      type="button"
                      onClick={() => setDraftInstruction(tpl)}
                      className="rounded-lg border border-white/[0.08] bg-[#11111b] px-2.5 py-1 text-[11px] text-slate-300 transition hover:border-purple-500/40 hover:text-purple-200"
                    >
                      {tpl.length > 48 ? tpl.slice(0, 48) + "…" : tpl}
                    </button>
                  ))}
                </div>
              </div>

              <div className="flex flex-col gap-3 border-t border-white/[0.07] pt-4 sm:flex-row sm:items-center sm:justify-between">
                <label className="flex cursor-pointer items-center gap-2.5 text-xs text-slate-300">
                  <input
                    type="checkbox"
                    checked={dryRun}
                    onChange={(e) => setDryRun(e.target.checked)}
                    className="h-4 w-4 rounded border-purple-500/40 bg-[#0b0b12] text-purple-600 focus:ring-purple-500"
                  />
                  Dry-Run Preview (validate without modifying disk)
                </label>

                <div className="flex flex-wrap items-center gap-2.5">
                  <button
                    type="submit"
                    disabled={!draftInstruction.trim() || isPlanning || !backendConnected}
                    className="inline-flex items-center gap-2 rounded-xl border border-purple-500/40 bg-purple-500/15 px-4 py-2 text-xs font-semibold text-purple-200 transition hover:bg-purple-500/25 disabled:opacity-40"
                  >
                    <Sparkles className="h-3.5 w-3.5" />
                    {isPlanning ? "Planning..." : "Build DAG Plan"}
                  </button>
                  <button
                    type="button"
                    onClick={() => void handlePlanAndExecute()}
                    disabled={!draftInstruction.trim() || isPlanning || !backendConnected}
                    className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-purple-600 to-violet-600 px-4 py-2 text-xs font-semibold text-white shadow-purple-glow transition hover:from-purple-500 hover:to-violet-500 disabled:opacity-40"
                  >
                    <Play className="h-3.5 w-3.5" />
                    Plan & Execute
                  </button>
                </div>
              </div>
            </form>
          </Card>

          {/* Live NLU Preview */}
          <Card className="p-5">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-white">Pre-Submission Safety & Intent Check</h3>
              {livePreview && (
                <span
                  className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${
                    livePreview.summary.safetyRisk === "blocked"
                      ? "border-rose-500/30 bg-rose-500/10 text-rose-300"
                      : "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                  }`}
                >
                  {livePreview.summary.safetyRisk === "blocked" ? (
                    <ShieldX className="h-3.5 w-3.5" />
                  ) : (
                    <ShieldCheck className="h-3.5 w-3.5" />
                  )}
                  {livePreview.summary.safetyRisk === "blocked"
                    ? "Path Traversal Detected"
                    : "Workspace Safe"}
                </span>
              )}
            </div>

            {!livePreview ? (
              <div className="flex flex-col items-center justify-center py-8 text-center">
                <PiloMascot
                  mood="empty"
                  size="sm"
                  speech="Enter a command above to decompose it via the FastAPI AI pipeline."
                  animate={!settings.reducedMotion}
                />
              </div>
            ) : (
              <div className="mt-4 space-y-3">
                <p className="text-xs text-slate-400">
                  Submitting sends this instruction to <code className="font-mono text-purple-300">POST /api/tasks/plan</code> for full NetworkX DAG planning, precondition validation, and Semantic Network generation.
                </p>
                <div className="flex items-center gap-2 text-xs text-slate-300">
                  <ArrowRight className="h-3.5 w-3.5 text-purple-400" />
                  <span>{livePreview.summary.safetyNote}</span>
                </div>
              </div>
            )}
          </Card>
        </div>

        {/* Right: Real Confined Sandbox Explorer */}
        <div className="space-y-6 lg:col-span-5">
          <Card className="p-5">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-sm font-semibold text-white">Live Workspace Filesystem</h3>
                <p className="font-mono text-[11px] text-purple-300/80">{backendWorkspaceRoot}</p>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => void refreshWorkspaceAndRuns()}
                  className="rounded-lg border border-white/10 bg-[#0d0d16] p-2 text-slate-300 hover:bg-white/5"
                  title="Refresh workspace tree from disk"
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                </button>
                <PiloMascot
                  size="xs"
                  mood={livePreview?.summary.safetyRisk === "blocked" ? "alert" : "thinking"}
                  animate={!settings.reducedMotion}
                />
              </div>
            </div>

            <div className="mt-4 space-y-1.5 rounded-xl border border-white/[0.06] bg-[#07070c] p-3">
              {workspaceTree.length === 0 ? (
                <p className="py-6 text-center text-xs text-slate-500">
                  {backendConnected
                    ? "Sandbox workspace is currently empty. Run an instruction to create files or folders."
                    : "Connect FastAPI backend to inspect live workspace files."}
                </p>
              ) : (
                workspaceTree.map((node) => {
                  if (node.kind === "file") {
                    return (
                      <div
                        key={node.id}
                        onClick={() => setDraftInstruction(`Detect file type and read ${node.path}`)}
                        className="flex cursor-pointer items-center justify-between rounded-md px-2 py-1 text-xs text-slate-300 hover:bg-purple-500/10"
                      >
                        <span className="flex items-center gap-2 truncate">
                          <File className="h-3.5 w-3.5 shrink-0 text-slate-500" />
                          <span className="truncate font-mono text-[11px]">{node.name}</span>
                        </span>
                        <span className="ml-2 shrink-0 text-[10px] text-slate-500">
                          {node.size_label ?? node.sizeLabel}
                        </span>
                      </div>
                    );
                  }

                  const isOpen = !!expandedFolders[node.id];
                  return (
                    <div key={node.id}>
                      <button
                        type="button"
                        onClick={() => toggleFolder(node.id)}
                        className="flex w-full items-center justify-between rounded-lg px-2 py-1.5 text-left text-xs font-medium text-slate-200 transition hover:bg-white/[0.05]"
                      >
                        <span className="flex items-center gap-2">
                          {isOpen ? (
                            <ChevronDown className="h-3.5 w-3.5 text-slate-500" />
                          ) : (
                            <ChevronRight className="h-3.5 w-3.5 text-slate-500" />
                          )}
                          {isOpen ? (
                            <FolderOpen className="h-4 w-4 text-purple-400" />
                          ) : (
                            <Folder className="h-4 w-4 text-purple-400" />
                          )}
                          <span>{node.name}/</span>
                        </span>
                        <span className="text-[10px] text-slate-500">
                          {node.children?.length ?? 0} items
                        </span>
                      </button>

                      {isOpen && node.children && (
                        <div className="ml-6 mt-1 space-y-1 border-l border-white/[0.06] pl-3">
                          {node.children.length === 0 ? (
                            <p className="py-1 text-[11px] italic text-slate-500">Empty directory</p>
                          ) : (
                            node.children.map((file) => (
                              <div
                                key={file.id}
                                onClick={() =>
                                  setDraftInstruction(`Detect file type and read ${file.path}`)
                                }
                                className="flex cursor-pointer items-center justify-between rounded-md px-2 py-1 text-xs text-slate-400 transition hover:bg-purple-500/10 hover:text-slate-200"
                              >
                                <span className="flex items-center gap-2 truncate">
                                  <File className="h-3.5 w-3.5 shrink-0 text-slate-500" />
                                  <span className="truncate font-mono text-[11px]">{file.name}</span>
                                </span>
                                <span className="ml-2 shrink-0 text-[10px] text-slate-500">
                                  {file.size_label ?? file.sizeLabel}
                                </span>
                              </div>
                            ))
                          )}
                        </div>
                      )}
                    </div>
                  );
                })
              )}
            </div>

            {settings.showMascotHints && (
              <div className="mt-4 rounded-xl border border-purple-500/20 bg-purple-950/20 p-3 text-xs text-purple-200/90">
                <span className="font-semibold text-purple-300">Pilo Tip:</span> Clicking any file
                in the workspace prepares a file-type detection & read command for you.
              </div>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}
