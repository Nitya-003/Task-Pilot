import networkx as nx

from app.schemas.task import (
    ActionType,
    ExecutionPlan,
    IntentAnalysis,
    SemanticEdge,
    SemanticNetwork,
    SemanticNetworkMetrics,
    SemanticNode,
)


class SemanticNetworkBuilder:
    def build(
        self,
        plan: ExecutionPlan,
        intent_analysis: IntentAnalysis | None = None,
    ) -> SemanticNetwork:
        graph = nx.DiGraph()
        edges: list[SemanticEdge] = []
        edge_counter = 0

        def ensure_node(
            node_id: str,
            label: str,
            kind: str,
            description: str,
            metadata: dict[str, str] | None = None,
        ) -> None:
            if node_id not in graph:
                graph.add_node(
                    node_id,
                    label=label,
                    kind=kind,
                    description=description,
                    metadata=metadata or {},
                )

        def add_edge(source: str, target: str, relation: str) -> None:
            nonlocal edge_counter
            if not graph.has_edge(source, target):
                edge_counter += 1
                graph.add_edge(source, target, relation=relation)
                edges.append(
                    SemanticEdge(
                        id=f"edge_{edge_counter}",
                        source=source,
                        target=target,
                        relation=relation,
                    )
                )

        intent_node_id = "intent_root"
        ensure_node(
            node_id=intent_node_id,
            label="User Intent",
            kind="intent",
            description=plan.instruction,
            metadata={
                "provider": intent_analysis.provider if intent_analysis else "rule_based",
                "clauses": str(len(intent_analysis.normalized_clauses)) if intent_analysis else "1",
            },
        )

        guard_node_id = "constraint:workspace_root"
        ensure_node(
            node_id=guard_node_id,
            label="WORKSPACE_ROOT Guard",
            kind="constraint",
            description="Confines every filesystem access inside the designated sandbox workspace.",
            metadata={"enforced_by": "app.executor.safety.resolve_safe_path"},
        )

        for step in plan.steps:
            task_node_id = f"task:{step.step_key}"
            ensure_node(
                node_id=task_node_id,
                label=f"{step.step_key}: {step.action.value}",
                kind="task",
                description=step.description,
                metadata={
                    "order_index": str(step.order_index),
                    "status": step.status.value,
                    "expected_outcome": step.expected_outcome,
                },
            )

            if not step.depends_on:
                add_edge(intent_node_id, task_node_id, "decomposes_to")
            else:
                for dep in step.depends_on:
                    dep_node_id = f"task:{dep}"
                    if dep_node_id in graph:
                        add_edge(dep_node_id, task_node_id, "depends_on")

            action_node_id = f"action:{step.action.value}"
            ensure_node(
                node_id=action_node_id,
                label=step.action.value,
                kind="action",
                description=f"Controlled executor capability '{step.action.value}'.",
                metadata={"registry": "ActionRegistry"},
            )
            add_edge(task_node_id, action_node_id, "performs")
            add_edge(action_node_id, guard_node_id, "constrained_by")

            if step.requires_approval or step.action == ActionType.DELETE_FILE:
                approval_node_id = "constraint:approval_required"
                ensure_node(
                    node_id=approval_node_id,
                    label="Approval Required",
                    kind="constraint",
                    description="Destructive actions halt in awaiting_approval until confirmed.",
                    metadata={"policy": "explicit_user_approval"},
                )
                add_edge(task_node_id, approval_node_id, "constrained_by")

            self._link_entity_nodes(step, task_node_id, ensure_node, add_edge)

        centrality_map = nx.degree_centrality(graph) if graph.number_of_nodes() > 1 else {}
        nodes: list[SemanticNode] = []
        for node_id, attrs in graph.nodes(data=True):
            nodes.append(
                SemanticNode(
                    id=node_id,
                    label=str(attrs["label"]),
                    kind=str(attrs["kind"]),
                    in_degree=int(graph.in_degree(node_id)),
                    out_degree=int(graph.out_degree(node_id)),
                    centrality=round(float(centrality_map.get(node_id, 0.0)), 3),
                    description=str(attrs["description"]),
                    metadata={str(k): str(v) for k, v in attrs.get("metadata", {}).items()},
                )
            )

        is_dag = nx.is_directed_acyclic_graph(graph)
        topological_order = list(nx.topological_sort(graph)) if is_dag else []
        critical_path = [
            node.removeprefix("task:")
            for node in (nx.dag_longest_path(graph) if is_dag and graph.number_of_nodes() > 0 else [])
            if node.startswith("task:")
        ]

        return SemanticNetwork(
            task_run_id=plan.task_run_id,
            nodes=nodes,
            edges=edges,
            metrics=SemanticNetworkMetrics(
                node_count=graph.number_of_nodes(),
                edge_count=graph.number_of_edges(),
                is_dag=is_dag,
                topological_order=topological_order,
                critical_path=critical_path,
            ),
        )

    def _link_entity_nodes(self, step, task_node_id: str, ensure_node, add_edge) -> None:
        params = step.params
        for key in ("source", "source_dir", "path", "target_dir", "destination", "target", "pattern"):
            if key not in params or not str(params[key]).strip():
                continue
            raw_val = str(params[key]).strip()
            is_folder = key in ("source_dir", "target_dir") or (
                key == "path"
                and step.action in (ActionType.CREATE_FOLDER, ActionType.LIST_DIR, ActionType.ORGANIZE_BY_EXTENSION)
            ) or (key == "destination" and "source_dir" in params)
            kind = "folder" if is_folder else "file"
            entity_id = f"{kind}:{raw_val}"
            ensure_node(
                node_id=entity_id,
                label=f"{raw_val}/" if is_folder and not raw_val.endswith("/") else raw_val,
                kind=kind,
                description=f"Workspace {kind} entity '{raw_val}'.",
                metadata={"param_key": key},
            )
            relation = (
                "produces"
                if (
                    step.action in (ActionType.CREATE_FOLDER, ActionType.CREATE_FILE, ActionType.WRITE_FILE)
                    and key == "path"
                )
                or key in ("destination", "target")
                else "targets"
            )
            add_edge(task_node_id, entity_id, relation)
