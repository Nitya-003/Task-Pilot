import { useMemo, useState } from "react";
import { Filter, Maximize2, Minimize2, Network, Search } from "lucide-react";
import { useTaskPilot } from "../../context/TaskPilotContext";
import { buildDynamicSemanticNetwork } from "../../data/plannerHelpers";
import type { SemanticNode, SemanticNodeKind } from "../../types/task";
import { PiloMascot } from "../mascot/PiloMascot";
import { Card, SectionHeader } from "../ui/Primitives";

const KIND_COLORS: Record<string, { fill: string; stroke: string; badge: string }> = {
  intent: {
    fill: "#2e1065",
    stroke: "#c084fc",
    badge: "border-purple-400/40 bg-purple-500/15 text-purple-200",
  },
  task: {
    fill: "#1a1333",
    stroke: "#a855f7",
    badge: "border-purple-400/40 bg-purple-500/15 text-purple-200",
  },
  action: {
    fill: "#17142b",
    stroke: "#8b5cf6",
    badge: "border-violet-400/40 bg-violet-500/15 text-violet-200",
  },
  folder: {
    fill: "#0f172a",
    stroke: "#38bdf8",
    badge: "border-sky-400/40 bg-sky-500/15 text-sky-200",
  },
  file: {
    fill: "#10241e",
    stroke: "#34d399",
    badge: "border-emerald-400/40 bg-emerald-500/15 text-emerald-200",
  },
  constraint: {
    fill: "#27101c",
    stroke: "#fb7185",
    badge: "border-rose-400/40 bg-rose-500/15 text-rose-200",
  },
};

const COLUMN_BY_KIND: Record<string, number> = {
  intent: 0,
  task: 1,
  action: 2,
  folder: 3,
  file: 3,
  constraint: 4,
};

interface PositionedNode extends SemanticNode {
  x: number;
  y: number;
}

export function SemanticExplorerView() {
  const { runs, activeRun, setActiveRunId, settings } = useTaskPilot();
  const [selectedNodeId, setSelectedNodeId] = useState<string>("intent_root");
  const [kindFilter, setKindFilter] = useState<SemanticNodeKind | "all">("all");
  const [searchQuery, setSearchQuery] = useState("");
  const [zoom, setZoom] = useState(1);

  const network = useMemo(() => {
    if (!activeRun) return null;
    if (activeRun.semantic_network && activeRun.semantic_network.nodes.length > 0) {
      return activeRun.semantic_network;
    }
    return buildDynamicSemanticNetwork(activeRun.plan, activeRun.intent_analysis);
  }, [activeRun]);

  const { positionedNodes, edges, canvasHeight } = useMemo(() => {
    if (!network) {
      return { positionedNodes: [] as PositionedNode[], edges: [], canvasHeight: 420 };
    }

    const buckets: Record<number, SemanticNode[]> = { 0: [], 1: [], 2: [], 3: [], 4: [] };
    for (const node of network.nodes) {
      const col = COLUMN_BY_KIND[node.kind] ?? 2;
      buckets[col].push(node);
    }

    const maxBucketSize = Math.max(1, ...Object.values(buckets).map((b) => b.length));
    const computedHeight = Math.max(400, maxBucketSize * 84 + 60);
    const colPositions = [105, 310, 520, 725, 920];

    const laidOut: PositionedNode[] = [];
    for (const [colStr, list] of Object.entries(buckets)) {
      const colIdx = Number(colStr);
      const count = list.length;
      const stepY = computedHeight / (count + 1);
      list.forEach((node, idx) => {
        laidOut.push({
          ...node,
          x: colPositions[colIdx] ?? 500,
          y: Math.round(stepY * (idx + 1)),
        });
      });
    }

    return {
      positionedNodes: laidOut,
      edges: network.edges,
      canvasHeight: computedHeight,
    };
  }, [network]);

  const filteredNodes = useMemo(() => {
    return positionedNodes.filter((n) => {
      const matchesKind = kindFilter === "all" || n.kind === kindFilter;
      const matchesSearch =
        !searchQuery.trim() ||
        n.label.toLowerCase().includes(searchQuery.toLowerCase()) ||
        n.description.toLowerCase().includes(searchQuery.toLowerCase());
      return matchesKind && matchesSearch;
    });
  }, [positionedNodes, kindFilter, searchQuery]);

  const visibleNodeIds = useMemo(() => new Set(filteredNodes.map((n) => n.id)), [filteredNodes]);

  const selectedNode = useMemo(
    () => positionedNodes.find((n) => n.id === selectedNodeId) ?? filteredNodes[0] ?? null,
    [positionedNodes, selectedNodeId, filteredNodes]
  );

  return (
    <div className="space-y-6 animate-fade-slide-up">
      <SectionHeader
        title="Semantic Network Explorer"
        subtitle="Dynamic NetworkX graph generated from the active task's intents, decomposed steps, workspace entities, and safety constraints."
      />

      {/* Active Run Selector */}
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs text-slate-400">Task Network:</span>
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
            {run.instruction.length > 30 ? run.instruction.slice(0, 30) + "…" : run.instruction}
          </button>
        ))}
      </div>

      {/* Filter Toolbar */}
      <Card className="p-3.5">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div className="flex flex-wrap items-center gap-2">
            <span className="mr-1 flex items-center gap-1.5 text-xs text-slate-400">
              <Filter className="h-3.5 w-3.5 text-purple-400" /> Nodes:
            </span>
            {(["all", "intent", "task", "action", "folder", "file", "constraint"] as const).map(
              (kind) => (
                <button
                  key={kind}
                  onClick={() => setKindFilter(kind)}
                  className={`rounded-lg border px-2.5 py-1 text-xs capitalize transition ${
                    kindFilter === kind
                      ? "border-purple-500/50 bg-purple-500/20 text-purple-200"
                      : "border-white/[0.07] bg-[#0b0b12] text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {kind}
                </button>
              )
            )}
          </div>

          <div className="flex items-center gap-2">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-500" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Filter nodes..."
                className="w-44 rounded-lg border border-white/10 bg-[#08080e] py-1.5 pl-8 pr-3 text-xs text-slate-200 placeholder-slate-500 focus:border-purple-500 focus:outline-none"
              />
            </div>
            <button
              onClick={() => setZoom((z) => Math.max(0.75, Number((z - 0.1).toFixed(2))))}
              className="rounded-lg border border-white/10 bg-[#0b0b12] p-1.5 text-slate-300 hover:bg-white/5"
              title="Zoom out"
            >
              <Minimize2 className="h-3.5 w-3.5" />
            </button>
            <button
              onClick={() => setZoom((z) => Math.min(1.3, Number((z + 0.1).toFixed(2))))}
              className="rounded-lg border border-white/10 bg-[#0b0b12] p-1.5 text-slate-300 hover:bg-white/5"
              title="Zoom in"
            >
              <Maximize2 className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </Card>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Dynamic SVG Graph Canvas */}
        <Card className="relative overflow-hidden p-4 lg:col-span-8">
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400">
            <span className="flex items-center gap-2">
              <Network className="h-3.5 w-3.5 text-purple-400" />
              NetworkX DiGraph &middot; {network?.metrics.node_count ?? 0} nodes &middot;{" "}
              {network?.metrics.edge_count ?? 0} edges &middot;{" "}
              <span className="text-emerald-400">
                {network?.metrics.is_dag ? "Acyclic DAG" : "Cyclic"}
              </span>
            </span>
            <span className="font-mono text-[11px]">
              Critical Path: {network?.metrics.critical_path.join(" → ") || "none"}
            </span>
          </div>

          {filteredNodes.length === 0 ? (
            <div className="flex h-[380px] flex-col items-center justify-center">
              <PiloMascot
                mood="empty"
                size="sm"
                speech="No semantic nodes match that filter. Try resetting or selecting another run!"
                animate={!settings.reducedMotion}
              />
            </div>
          ) : (
            <div className="overflow-auto rounded-xl border border-white/[0.06] bg-[#06060b]">
              <svg
                viewBox={`0 0 1030 ${canvasHeight}`}
                className="h-[400px] w-full min-w-[780px]"
                style={{ transform: `scale(${zoom})`, transformOrigin: "center center" }}
              >
                <defs>
                  <pattern id="grid-dots" width="24" height="24" patternUnits="userSpaceOnUse">
                    <circle cx="1.5" cy="1.5" r="1" fill="rgba(168,85,247,0.16)" />
                  </pattern>
                  <marker
                    id="arrow-purple"
                    viewBox="0 0 10 10"
                    refX="9"
                    refY="5"
                    markerWidth="6"
                    markerHeight="6"
                    orient="auto-start-reverse"
                  >
                    <path d="M 0 1 L 10 5 L 0 9 z" fill="#a855f7" />
                  </marker>
                </defs>

                <rect width="1030" height={canvasHeight} fill="url(#grid-dots)" />

                {edges.map((edge) => {
                  const src = positionedNodes.find((n) => n.id === edge.source);
                  const tgt = positionedNodes.find((n) => n.id === edge.target);
                  if (!src || !tgt) return null;
                  if (!visibleNodeIds.has(src.id) || !visibleNodeIds.has(tgt.id)) return null;
                  const isHighlighted =
                    selectedNode?.id === src.id || selectedNode?.id === tgt.id;

                  return (
                    <g key={edge.id}>
                      <line
                        x1={src.x}
                        y1={src.y}
                        x2={tgt.x}
                        y2={tgt.y}
                        stroke={isHighlighted ? "#c084fc" : "#4c1d95"}
                        strokeWidth={isHighlighted ? 2.4 : 1.4}
                        strokeDasharray={isHighlighted ? "6 4" : undefined}
                        className={isHighlighted && !settings.reducedMotion ? "animate-dash-flow" : ""}
                        markerEnd="url(#arrow-purple)"
                        opacity={isHighlighted ? 1 : 0.6}
                      />
                    </g>
                  );
                })}

                {filteredNodes.map((node) => {
                  const palette = KIND_COLORS[node.kind] ?? KIND_COLORS.action;
                  const isSelected = selectedNode?.id === node.id;
                  return (
                    <g
                      key={node.id}
                      onClick={() => setSelectedNodeId(node.id)}
                      className="cursor-pointer"
                    >
                      {isSelected && (
                        <rect
                          x={node.x - 82}
                          y={node.y - 28}
                          width="164"
                          height="56"
                          rx="16"
                          fill="none"
                          stroke="#c084fc"
                          strokeOpacity="0.45"
                          strokeWidth="4"
                        />
                      )}
                      <rect
                        x={node.x - 76}
                        y={node.y - 22}
                        width="152"
                        height="44"
                        rx="12"
                        fill={palette.fill}
                        stroke={isSelected ? "#e9d5ff" : palette.stroke}
                        strokeWidth={isSelected ? 2.2 : 1.5}
                      />
                      <text
                        x={node.x}
                        y={node.y - 2}
                        textAnchor="middle"
                        fill="#f8fafc"
                        fontSize="11"
                        fontWeight="600"
                        fontFamily="Inter, sans-serif"
                      >
                        {node.label.length > 21 ? node.label.slice(0, 20) + "…" : node.label}
                      </text>
                      <text
                        x={node.x}
                        y={node.y + 13}
                        textAnchor="middle"
                        fill="#94a3b8"
                        fontSize="9.5"
                        fontFamily="JetBrains Mono, monospace"
                      >
                        {node.kind}
                      </text>
                    </g>
                  );
                })}
              </svg>
            </div>
          )}
        </Card>

        {/* Node Inspector Panel */}
        <Card highlighted className="p-5 lg:col-span-4">
          <h3 className="text-sm font-semibold text-white">Graph Node Inspector</h3>
          {!selectedNode ? (
            <p className="mt-3 text-xs text-slate-400">Select a node in the graph to inspect it.</p>
          ) : (
            <div className="mt-4 space-y-4">
              <div>
                <span
                  className={`inline-block rounded-full border px-2.5 py-0.5 text-[11px] font-medium uppercase ${
                    (KIND_COLORS[selectedNode.kind] ?? KIND_COLORS.action).badge
                  }`}
                >
                  {selectedNode.kind}
                </span>
                <h4 className="mt-2 font-mono text-base font-semibold text-white">
                  {selectedNode.label}
                </h4>
                <p className="mt-1 text-xs leading-relaxed text-slate-400">
                  {selectedNode.description}
                </p>
              </div>

              <div className="grid grid-cols-3 gap-2">
                <div className="rounded-xl border border-white/[0.06] bg-[#090910] p-2.5 text-center">
                  <div className="text-[10px] text-slate-500">In-Degree</div>
                  <div className="mt-0.5 text-base font-bold text-white">
                    {selectedNode.in_degree}
                  </div>
                </div>
                <div className="rounded-xl border border-white/[0.06] bg-[#090910] p-2.5 text-center">
                  <div className="text-[10px] text-slate-500">Out-Degree</div>
                  <div className="mt-0.5 text-base font-bold text-white">
                    {selectedNode.out_degree}
                  </div>
                </div>
                <div className="rounded-xl border border-white/[0.06] bg-[#090910] p-2.5 text-center">
                  <div className="text-[10px] text-slate-500">Centrality</div>
                  <div className="mt-0.5 text-base font-bold text-purple-300">
                    {selectedNode.centrality}
                  </div>
                </div>
              </div>

              <div className="space-y-2">
                <span className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
                  Connected Edges
                </span>
                <div className="max-h-28 space-y-1 overflow-y-auto rounded-xl border border-white/[0.06] bg-[#08080e] p-2.5 font-mono text-[10px]">
                  {edges
                    .filter((e) => e.source === selectedNode.id || e.target === selectedNode.id)
                    .map((e) => (
                      <div key={e.id} className="truncate text-slate-300">
                        {e.source} <span className="text-purple-400">[{e.relation}]</span> &rarr;{" "}
                        {e.target}
                      </div>
                    ))}
                </div>
              </div>

              <div className="space-y-2">
                <span className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
                  Node Attributes
                </span>
                <div className="space-y-1.5 rounded-xl border border-white/[0.06] bg-[#08080e] p-3 font-mono text-[11px]">
                  {Object.entries(selectedNode.metadata).map(([k, v]) => (
                    <div key={k} className="flex items-center justify-between gap-2">
                      <span className="text-slate-500">{k}</span>
                      <span className="truncate text-purple-200">{v}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
