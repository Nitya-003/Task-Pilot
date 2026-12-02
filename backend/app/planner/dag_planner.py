from pathlib import Path

import networkx as nx

from app.schemas.task import ActionType, ExecutionPlan, ParsedTask, PlanEdge, PlanStep


class CyclicDependencyError(ValueError):
    pass


class DAGPlanner:
    def build_plan(
        self,
        task_run_id: str,
        instruction: str,
        parsed_tasks: list[ParsedTask],
    ) -> ExecutionPlan:
        inferred_tasks = self._infer_dependencies(parsed_tasks)
        graph = nx.DiGraph()

        for task in inferred_tasks:
            graph.add_node(task.step_key, task=task)

        edges: list[PlanEdge] = []
        for task in inferred_tasks:
            for dependency_key in task.depends_on:
                if dependency_key not in graph:
                    raise ValueError(
                        f"Step '{task.step_key}' references unknown dependency '{dependency_key}'."
                    )
                if not graph.has_edge(dependency_key, task.step_key):
                    graph.add_edge(dependency_key, task.step_key)
                    edges.append(PlanEdge(source=dependency_key, target=task.step_key))

        if not nx.is_directed_acyclic_graph(graph):
            raise CyclicDependencyError("Task dependencies contain a cycle.")

        ordered_keys = list(nx.topological_sort(graph))
        steps: list[PlanStep] = []
        for order_index, key in enumerate(ordered_keys):
            task: ParsedTask = graph.nodes[key]["task"]
            steps.append(
                PlanStep(
                    step_key=key,
                    order_index=order_index,
                    action=task.action,
                    description=task.description,
                    params=task.params,
                    depends_on=list(graph.predecessors(key)),
                    expected_outcome=task.expected_outcome,
                    requires_approval=task.requires_approval,
                )
            )

        return ExecutionPlan(
            task_run_id=task_run_id,
            instruction=instruction,
            steps=steps,
            edges=edges,
        )

    def _infer_dependencies(self, parsed_tasks: list[ParsedTask]) -> list[ParsedTask]:
        cloned = [
            ParsedTask(
                step_key=t.step_key,
                action=t.action,
                description=t.description,
                params=dict(t.params),
                depends_on=list(t.depends_on),
                expected_outcome=t.expected_outcome,
                requires_approval=t.requires_approval,
            )
            for t in parsed_tasks
        ]

        for idx_b, task_b in enumerate(cloned):
            consumed_b = self._consumed_paths(task_b)
            dest_dirs_b = self._destination_folder_targets(task_b)

            for idx_a, task_a in enumerate(cloned):
                if idx_a == idx_b:
                    continue
                if task_b.step_key in task_a.depends_on:
                    continue

                produced_a = self._produced_paths(task_a)
                inspected_a = self._inspected_paths(task_a)

                should_depend = False
                for prod in produced_a:
                    for cons in consumed_b | dest_dirs_b:
                        if self._paths_overlap_or_parent(prod, cons):
                            should_depend = True
                            break
                    if should_depend:
                        break

                if not should_depend and idx_a < idx_b:
                    if task_a.action in (
                        ActionType.LIST_DIR,
                        ActionType.DETECT_FILE_TYPE,
                        ActionType.COPY_FILE,
                        ActionType.READ_FILE,
                    ):
                        mutated_b = self._mutated_paths(task_b)
                        for insp in inspected_a:
                            for mut in mutated_b:
                                if self._paths_overlap_or_parent(insp, mut):
                                    should_depend = True
                                    break
                            if should_depend:
                                break

                if should_depend and task_a.step_key not in task_b.depends_on:
                    task_b.depends_on.append(task_a.step_key)

        return cloned

    def _normalize_rel(self, value: str) -> str:
        return Path(value.strip()).as_posix().rstrip("/")

    def _paths_overlap_or_parent(self, candidate_parent: str, candidate_child: str) -> bool:
        if not candidate_parent or not candidate_child:
            return False
        if candidate_parent == candidate_child:
            return True
        return candidate_child.startswith(f"{candidate_parent}/")

    def _produced_paths(self, task: ParsedTask) -> set[str]:
        p = task.params
        if task.action in (ActionType.CREATE_FOLDER, ActionType.CREATE_FILE):
            val = str(p.get("path", "")).strip()
            return {self._normalize_rel(val)} if val else set()
        if task.action == ActionType.WRITE_FILE and str(p.get("mode", "create")).lower() == "create":
            val = str(p.get("path", "")).strip()
            return {self._normalize_rel(val)} if val else set()
        if task.action in (ActionType.COPY_FILE, ActionType.MOVE_FILE):
            val = str(p.get("destination", "")).strip()
            return {self._normalize_rel(val)} if val else set()
        if task.action == ActionType.RENAME_FILE:
            val = str(p.get("target", "")).strip()
            return {self._normalize_rel(val)} if val else set()
        return set()

    def _consumed_paths(self, task: ParsedTask) -> set[str]:
        p = task.params
        paths: set[str] = set()
        if task.action in (
            ActionType.READ_FILE,
            ActionType.DETECT_FILE_TYPE,
            ActionType.DELETE_FILE,
            ActionType.LIST_DIR,
        ):
            val = str(p.get("path", "")).strip()
            if val:
                paths.add(self._normalize_rel(val))
        elif task.action == ActionType.WRITE_FILE:
            val = str(p.get("path", "")).strip()
            if val:
                paths.add(self._normalize_rel(val))
        elif task.action == ActionType.ORGANIZE_BY_EXTENSION:
            val = str(p.get("target_dir", "")).strip()
            if val:
                paths.add(self._normalize_rel(val))
        elif task.action in (ActionType.MOVE_FILE, ActionType.COPY_FILE, ActionType.RENAME_FILE):
            for key in ("source", "source_dir"):
                val = str(p.get(key, "")).strip()
                if val:
                    paths.add(self._normalize_rel(val))
        return paths

    def _destination_folder_targets(self, task: ParsedTask) -> set[str]:
        p = task.params
        targets: set[str] = set()
        for key in ("path", "destination", "target"):
            val = str(p.get(key, "")).strip()
            if val:
                normalized = self._normalize_rel(val)
                targets.add(normalized)
                parent = str(Path(normalized).parent.as_posix())
                if parent not in ("", "."):
                    targets.add(parent)
        return targets

    def _inspected_paths(self, task: ParsedTask) -> set[str]:
        p = task.params
        if task.action in (ActionType.LIST_DIR, ActionType.DETECT_FILE_TYPE, ActionType.READ_FILE):
            val = str(p.get("path", "")).strip()
            return {self._normalize_rel(val)} if val else set()
        if task.action == ActionType.COPY_FILE:
            val = str(p.get("source", "")).strip()
            return {self._normalize_rel(val)} if val else set()
        return set()

    def _mutated_paths(self, task: ParsedTask) -> set[str]:
        p = task.params
        paths: set[str] = set()
        for key in ("source", "source_dir", "target_dir", "path"):
            val = str(p.get(key, "")).strip()
            if val:
                paths.add(self._normalize_rel(val))
        return paths
