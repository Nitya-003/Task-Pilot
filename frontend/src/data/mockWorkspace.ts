import type { TaskPilotSettings } from "../types/task";

export const DEFAULT_SETTINGS: TaskPilotSettings = {
  workspaceRoot: "./sandbox_workspace",
  strictConfinement: true,
  dryRunDefault: false,
  autoVerify: true,
  collisionPolicy: "rename",
  aiProvider: "rule_based",
  llmModel: "gpt-4o-mini",
  llmApiKey: "",
  temperature: 0.1,
  maxPlanSteps: 12,
  showMascotHints: true,
  reducedMotion: false,
};
