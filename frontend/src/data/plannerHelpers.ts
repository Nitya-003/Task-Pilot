import type {
  ActionType,
  ExecutionPlan,
  ExtractedEntity,
  IntentAnalysis,
  PlanEdge,
  PlanStep,
  SemanticEdge,
  SemanticNetwork,
  SemanticNode,
  TaskConstraint,
} from "../types/task";

export interface ParsedIntentSummary {
  detectedActions: ActionType[];
  entities: string[];
  safetyRisk: "low" | "blocked";
  safetyNote: string;
}

export function buildDynamicSemanticNetwork(
  plan: ExecutionPlan,
  analysis?: IntentAnalysis | null
): SemanticNetwork {
  const nodesMap = new Map<string, SemanticNode>();
  const edges: SemanticEdge[] = [];
  let edgeCounter = 0;

  const ensureNode = (node: Omit<SemanticNode, "in_degree" | "out_degree" | "centrality">) => {
    if (!nodesMap.has(node.id)) {
      nodesMap.set(node.id, { ...node, in_degree: 0, out_degree: 0, centrality: 0 });
    }
  };

  const addEdge = (source: string, target: string, relation: string) => {
    if (edges.some((e) => e.source === source && e.target === target)) return;
    edgeCounter += 1;
    edges.push({ id: `edge_${edgeCounter}`, source, target, relation });
  };

  ensureNode({
    id: "intent_root",
    label: "User Intent",
    kind: "intent",
    description: plan.instruction,
    metadata: {
      provider: analysis?.provider ?? "rule_based",
      clauses: String(analysis?.normalized_clauses.length ?? 1),
    },
  });

  ensureNode({
    id: "constraint:workspace_root",
    label: "WORKSPACE_ROOT Guard",
    kind: "constraint",
    description: "Confines every filesystem access inside the designated sandbox workspace.",
    metadata: { enforced_by: "resolve_safe_path" },
  });

  for (const step of plan.steps) {
    const taskId = `task:${step.step_key}`;
    ensureNode({
      id: taskId,
      label: `${step.step_key}: ${step.action}`,
      kind: "task",
      description: step.description,
      metadata: {
        order_index: String(step.order_index),
        status: step.status,
        expected_outcome: step.expected_outcome,
      },
    });

    if (step.depends_on.length === 0) {
      addEdge("intent_root", taskId, "decomposes_to");
    } else {
      for (const dep of step.depends_on) {
        addEdge(`task:${dep}`, taskId, "depends_on");
      }
    }

    const actionId = `action:${step.action}`;
    ensureNode({
      id: actionId,
      label: step.action,
      kind: "action",
      description: `Controlled executor capability '${step.action}'.`,
      metadata: { registry: "ActionRegistry" },
    });
    addEdge(taskId, actionId, "performs");
    addEdge(actionId, "constraint:workspace_root", "constrained_by");

    if (step.requires_approval || step.action === "delete_file") {
      ensureNode({
        id: "constraint:approval_required",
        label: "Approval Required",
        kind: "constraint",
        description: "Destructive actions require explicit user approval before disk mutation.",
        metadata: { policy: "explicit_user_approval" },
      });
      addEdge(taskId, "constraint:approval_required", "constrained_by");
    }

    for (const key of ["source", "source_dir", "path", "target_dir", "destination", "target", "pattern"]) {
      const rawVal = step.params[key];
      if (!rawVal || !String(rawVal).trim()) continue;
      const val = String(rawVal).trim();
      const isFolder =
        key === "source_dir" ||
        key === "target_dir" ||
        (key === "path" &&
          (step.action === "create_folder" ||
            step.action === "list_dir" ||
            step.action === "organize_by_extension")) ||
        (key === "destination" && "source_dir" in step.params);
      const kind = isFolder ? "folder" : "file";
      const entityId = `${kind}:${val}`;
      ensureNode({
        id: entityId,
        label: isFolder && !val.endsWith("/") ? `${val}/` : val,
        kind,
        description: `Workspace ${kind} entity '${val}'.`,
        metadata: { param_key: key },
      });
      const relation =
        (step.action === "create_folder" ||
          step.action === "create_file" ||
          step.action === "write_file") &&
        key === "path"
          ? "produces"
          : key === "destination" || key === "target"
            ? "produces"
            : "targets";
      addEdge(taskId, entityId, relation);
    }
  }

  for (const edge of edges) {
    const src = nodesMap.get(edge.source);
    const tgt = nodesMap.get(edge.target);
    if (src) src.out_degree += 1;
    if (tgt) tgt.in_degree += 1;
  }

  const totalNodes = Math.max(1, nodesMap.size - 1);
  const nodes = Array.from(nodesMap.values()).map((n) => ({
    ...n,
    centrality: Number(((n.in_degree + n.out_degree) / totalNodes).toFixed(3)),
  }));

  return {
    task_run_id: plan.task_run_id,
    nodes,
    edges,
    metrics: {
      node_count: nodes.length,
      edge_count: edges.length,
      is_dag: true,
      topological_order: nodes.map((n) => n.id),
      critical_path: plan.steps.map((s) => s.step_key),
    },
  };
}

export function simulatePlanFromInstruction(
  instruction: string,
  taskRunId: string
): {
  plan: ExecutionPlan;
  summary: ParsedIntentSummary;
  analysis: IntentAnalysis;
  semanticNetwork: SemanticNetwork;
} {
  const lower = instruction.toLowerCase();
  const steps: PlanStep[] = [];
  const edges: PlanEdge[] = [];
  const entities: ExtractedEntity[] = [];
  const constraints: TaskConstraint[] = [
    {
      constraint_type: "workspace_confinement",
      description: "All paths must resolve strictly inside WORKSPACE_ROOT.",
      target: "*",
    },
  ];

  if (lower.includes("..") || lower.includes("system32") || lower.includes("/etc")) {
    const step: PlanStep = {
      step_key: "step_1",
      order_index: 0,
      action: "move_file",
      description: `Blocked unsafe path reference in "${instruction}"`,
      params: { path: "../restricted" },
      depends_on: [],
      expected_outcome: "Rejected by WORKSPACE_ROOT confinement policy",
      status: "failed",
    };
    const plan: ExecutionPlan = { task_run_id: taskRunId, instruction, steps: [step], edges: [] };
    const analysis: IntentAnalysis = {
      raw_instruction: instruction,
      normalized_clauses: [instruction],
      detected_actions: ["move_file"],
      entities: [{ value: "../restricted", entity_type: "file" }],
      constraints,
      provider: "rule_based",
      used_fallback: false,
      confidence: 0.95,
      warnings: ["Path traversal blocked."],
    };
    return {
      plan,
      analysis,
      semanticNetwork: buildDynamicSemanticNetwork(plan, analysis),
      summary: {
        detectedActions: ["move_file"],
        entities: ["../restricted"],
        safetyRisk: "blocked",
        safetyNote: "Path escapes WORKSPACE_ROOT and will be rejected by safety.py.",
      },
    };
  }

  if (lower.includes("organize") || lower.includes("sort")) {
    const targetFolder = lower.includes("documents")
      ? "Documents"
      : lower.includes("screenshots")
        ? "Screenshots"
        : "Downloads";
    entities.push(
      { value: targetFolder, entity_type: "folder" },
      { value: "Documents/", entity_type: "folder" },
      { value: "Images/", entity_type: "folder" }
    );

    steps.push(
      {
        step_key: "step_1",
        order_index: 0,
        action: "list_dir",
        description: `Scan ${targetFolder}/ and detect file types`,
        params: { path: targetFolder },
        depends_on: [],
        expected_outcome: `File inventory built for ${targetFolder}/`,
        status: "planned",
      },
      {
        step_key: "step_2",
        order_index: 1,
        action: "organize_by_extension",
        description: `Categorize files in ${targetFolder}/ by detected type`,
        params: { target_dir: targetFolder },
        depends_on: ["step_1"],
        expected_outcome: `All files in ${targetFolder}/ organized by type`,
        status: "planned",
      }
    );
    edges.push({ source: "step_1", target: "step_2" });
  } else if (lower.includes("write") || (lower.includes("create") && lower.includes("file"))) {
    const fileMatch = instruction.match(/([A-Za-z0-9_./-]+\.[A-Za-z0-9]{1,8})/);
    const filePath = fileMatch?.[1] ?? "Briefs/summary.txt";
    const contentMatch = instruction.match(/(?:with content|content|write)\s+['"]([^'"]+)['"]/i);
    const content = contentMatch?.[1] ?? "Generated by TaskPilot";
    const parent = filePath.includes("/") ? filePath.split("/").slice(0, -1).join("/") : "";
    if (parent) {
      steps.push({
        step_key: "step_1",
        order_index: 0,
        action: "create_folder",
        description: `Ensure parent folder ${parent}/ exists`,
        params: { path: parent },
        depends_on: [],
        expected_outcome: `Directory ${parent}/ exists`,
        status: "planned",
      });
      entities.push({ value: parent, entity_type: "folder" });
    }
    const writeKey = parent ? "step_2" : "step_1";
    steps.push({
      step_key: writeKey,
      order_index: steps.length,
      action: "write_file",
      description: `Write content into ${filePath}`,
      params: { path: filePath, content, mode: "create" },
      depends_on: parent ? ["step_1"] : [],
      expected_outcome: `File ${filePath} written`,
      status: "planned",
    });
    entities.push({ value: filePath, entity_type: "file" });
    if (parent) edges.push({ source: "step_1", target: "step_2" });
  } else if (lower.includes("rename")) {
    entities.push(
      { value: "Downloads/meeting_notes_draft.txt", entity_type: "file" },
      { value: "Downloads/meeting_notes_final.txt", entity_type: "file" }
    );
    steps.push(
      {
        step_key: "step_1",
        order_index: 0,
        action: "list_dir",
        description: "Verify source file exists inside workspace",
        params: { path: "Downloads", pattern: "*.txt" },
        depends_on: [],
        expected_outcome: "Source file located",
        status: "planned",
      },
      {
        step_key: "step_2",
        order_index: 1,
        action: "rename_file",
        description: "Rename target file safely within workspace",
        params: { source: "Downloads/meeting_notes_draft.txt", target: "Downloads/meeting_notes_final.txt" },
        depends_on: ["step_1"],
        expected_outcome: "Target filename updated",
        status: "planned",
      }
    );
    edges.push({ source: "step_1", target: "step_2" });
  } else if (lower.includes("delete") || lower.includes("clean")) {
    const fileMatch = instruction.match(/([A-Za-z0-9_./-]+\.[A-Za-z0-9]{1,8})/);
    const targetFile = fileMatch?.[1] ?? "Screenshots/ui_capture_01_copy.png";
    entities.push({ value: targetFile, entity_type: "file" });
    constraints.push({
      constraint_type: "requires_approval",
      description: "User approval required before destructive deletion.",
      target: targetFile,
    });
    steps.push({
      step_key: "step_1",
      order_index: 0,
      action: "delete_file",
      description: `Delete ${targetFile} (requires user approval)`,
      params: { path: targetFile },
      depends_on: [],
      expected_outcome: `${targetFile} removed cleanly`,
      requires_approval: true,
      status: "awaiting_approval",
    });
  } else {
    const folderMatch =
      instruction.match(/(?:folder|directory)\s+(?:called|named)\s+['"]?([A-Za-z0-9_-]+)['"]?/i) ||
      instruction.match(/(?:create|make)\s+(?:a\s+)?['"]?([A-Za-z0-9_-]+)['"]?\s+(?:folder|directory)/i);
    const destFolder = folderMatch?.[1] ?? "Reports";
    const ext = lower.includes("png") || lower.includes("image") ? "*.png" : lower.includes("zip") ? "*.zip" : "*.pdf";
    const sourceDir = lower.includes("documents") ? "Documents" : lower.includes("screenshots") ? "Screenshots" : "Downloads";
    entities.push(
      { value: destFolder, entity_type: "folder" },
      { value: sourceDir, entity_type: "folder" },
      { value: ext, entity_type: "pattern" }
    );

    steps.push(
      {
        step_key: "step_1",
        order_index: 0,
        action: "list_dir",
        description: `Inspect ${sourceDir}/ for ${ext} files`,
        params: { path: sourceDir, pattern: ext },
        depends_on: [],
        expected_outcome: `Matching ${ext} items discovered`,
        status: "planned",
      },
      {
        step_key: "step_2",
        order_index: 1,
        action: "create_folder",
        description: `Create folder ${destFolder}/ inside workspace`,
        params: { path: destFolder },
        depends_on: [],
        expected_outcome: `Directory ${destFolder}/ exists`,
        status: "planned",
      },
      {
        step_key: "step_3",
        order_index: 2,
        action: "move_file",
        description: `Move ${ext} files from ${sourceDir}/ to ${destFolder}/`,
        params: { source_dir: sourceDir, pattern: ext, destination: destFolder },
        depends_on: ["step_1", "step_2"],
        expected_outcome: `All ${ext} files present in ${destFolder}/`,
        status: "planned",
      }
    );
    edges.push(
      { source: "step_1", target: "step_3" },
      { source: "step_2", target: "step_3" }
    );
  }

  const plan: ExecutionPlan = { task_run_id: taskRunId, instruction, steps, edges };
  const analysis: IntentAnalysis = {
    raw_instruction: instruction,
    normalized_clauses: [instruction],
    detected_actions: Array.from(new Set(steps.map((s) => s.action))),
    entities,
    constraints,
    provider: "rule_based",
    used_fallback: false,
    confidence: 0.92,
    warnings: [],
  };

  return {
    plan,
    analysis,
    semanticNetwork: buildDynamicSemanticNetwork(plan, analysis),
    summary: {
      detectedActions: analysis.detected_actions,
      entities: entities.map((e) => e.value),
      safetyRisk: "low",
      safetyNote: "All resolved paths stay strictly inside WORKSPACE_ROOT.",
    },
  };
}
