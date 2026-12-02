from pathlib import Path

from app.executor.runner import ExecutionRunner
from app.executor.safety import (
    ActionValidationError,
    ApprovalRequiredError,
    PathSafetyError,
    resolve_safe_path,
)
from app.planner.dag_planner import DAGPlanner
from app.schemas.task import (
    ActionType,
    ExecutionPlan,
    ParsedTask,
    PlanStep,
    RecoveryAttempt,
    StepResult,
)


class FailureRecoveryService:
    def __init__(self, planner: DAGPlanner, runner: ExecutionRunner) -> None:
        self.planner = planner
        self.runner = runner

    def attempt_validation_recovery(
        self,
        plan: ExecutionPlan,
        validation_error: str,
        workspace_root: Path,
        dry_run: bool,
        approved: bool,
    ) -> tuple[bool, ExecutionPlan, list[RecoveryAttempt]]:
        state_summary = self._reassess_workspace_state(workspace_root)
        target_step = self._identify_failing_step_from_message(plan, validation_error)
        if target_step is None:
            return False, plan, []

        updated_tasks = self._build_recovery_tasks(
            plan=plan,
            failed_step=target_step,
            failure_reason=validation_error,
            workspace_root=workspace_root,
        )
        if updated_tasks is None:
            return (
                False,
                plan,
                [
                    RecoveryAttempt(
                        attempt_number=1,
                        failed_step_key=target_step.step_key,
                        failure_reason=validation_error,
                        reassessed_state=state_summary,
                        strategy="no_safe_recovery",
                        updated_step_keys=[],
                        recovered=False,
                    )
                ],
            )

        strategy, candidate_tasks = updated_tasks
        try:
            recovered_plan = self.planner.build_plan(
                task_run_id=plan.task_run_id,
                instruction=plan.instruction,
                parsed_tasks=candidate_tasks,
            )
            self.runner.validate(
                plan=recovered_plan,
                workspace_root=workspace_root,
                dry_run=dry_run,
                approved=approved,
            )
            return (
                True,
                recovered_plan,
                [
                    RecoveryAttempt(
                        attempt_number=1,
                        failed_step_key=target_step.step_key,
                        failure_reason=validation_error,
                        reassessed_state=state_summary,
                        strategy=strategy,
                        updated_step_keys=[s.step_key for s in recovered_plan.steps],
                        recovered=True,
                    )
                ],
            )
        except (PathSafetyError, ApprovalRequiredError, ActionValidationError, ValueError):
            return (
                False,
                plan,
                [
                    RecoveryAttempt(
                        attempt_number=1,
                        failed_step_key=target_step.step_key,
                        failure_reason=validation_error,
                        reassessed_state=state_summary,
                        strategy=strategy,
                        updated_step_keys=[],
                        recovered=False,
                    )
                ],
            )

    def attempt_recovery(
        self,
        plan: ExecutionPlan,
        initial_results: list[StepResult],
        workspace_root: Path,
        dry_run: bool,
        approved: bool,
    ) -> tuple[bool, ExecutionPlan, list[RecoveryAttempt], list[StepResult]]:
        failed_result = next((res for res in initial_results if not res.success), None)
        if failed_result is None:
            return True, plan, [], initial_results

        failed_step = next(
            (step for step in plan.steps if step.step_key == failed_result.step_key),
            None,
        )
        if failed_step is None:
            return False, plan, [], initial_results

        state_summary = self._reassess_workspace_state(workspace_root)
        updated_tasks = self._build_recovery_tasks(
            plan=plan,
            failed_step=failed_step,
            failure_reason=failed_result.message,
            workspace_root=workspace_root,
        )

        if updated_tasks is None:
            attempt = RecoveryAttempt(
                attempt_number=1,
                failed_step_key=failed_step.step_key,
                failure_reason=failed_result.message,
                reassessed_state=state_summary,
                strategy="no_safe_recovery",
                updated_step_keys=[],
                recovered=False,
            )
            return False, plan, [attempt], initial_results

        strategy, candidate_tasks = updated_tasks
        try:
            recovered_plan = self.planner.build_plan(
                task_run_id=plan.task_run_id,
                instruction=plan.instruction,
                parsed_tasks=candidate_tasks,
            )
            completed_keys = {res.step_key for res in initial_results if res.success}
            remaining_steps = [
                step for step in recovered_plan.steps if step.step_key not in completed_keys
            ]
            remaining_plan = ExecutionPlan(
                task_run_id=recovered_plan.task_run_id,
                instruction=recovered_plan.instruction,
                steps=remaining_steps,
                edges=recovered_plan.edges,
            )
            retry_results = self.runner.run(
                plan=remaining_plan,
                workspace_root=workspace_root,
                dry_run=dry_run,
                approved=approved,
            )
        except (PathSafetyError, ApprovalRequiredError, ActionValidationError, ValueError) as exc:
            attempt = RecoveryAttempt(
                attempt_number=1,
                failed_step_key=failed_step.step_key,
                failure_reason=failed_result.message,
                reassessed_state=state_summary,
                strategy=strategy,
                updated_step_keys=[],
                recovered=False,
            )
            failed_retry = StepResult(
                step_key="recovery",
                action=failed_step.action,
                success=False,
                dry_run=dry_run,
                message=f"Recovery strategy '{strategy}' failed: {exc}",
            )
            return False, plan, [attempt], [*initial_results, failed_retry]

        prior_successes = [res for res in initial_results if res.success]
        combined_results = [*prior_successes, *retry_results]
        recovered_ok = bool(retry_results) and all(res.success for res in retry_results)

        attempt = RecoveryAttempt(
            attempt_number=1,
            failed_step_key=failed_step.step_key,
            failure_reason=failed_result.message,
            reassessed_state=state_summary,
            strategy=strategy,
            updated_step_keys=[step.step_key for step in remaining_steps],
            recovered=recovered_ok,
        )
        return recovered_ok, recovered_plan, [attempt], combined_results

    def _identify_failing_step_from_message(
        self,
        plan: ExecutionPlan,
        validation_error: str,
    ) -> PlanStep | None:
        for step in plan.steps:
            for key in ("source", "source_dir", "path", "target_dir"):
                val = str(step.params.get(key, "")).strip()
                if val and val in validation_error:
                    return step
        return plan.steps[0] if plan.steps else None

    def _reassess_workspace_state(self, workspace_root: Path) -> str:
        root = workspace_root.resolve()
        if not root.exists():
            return "Workspace root does not exist."
        dir_count = sum(1 for item in root.rglob("*") if item.is_dir())
        file_count = sum(1 for item in root.rglob("*") if item.is_file())
        return f"Workspace contains {dir_count} folder(s) and {file_count} file(s)."

    def _build_recovery_tasks(
        self,
        plan: ExecutionPlan,
        failed_step: PlanStep,
        failure_reason: str,
        workspace_root: Path,
    ) -> tuple[str, list[ParsedTask]] | None:
        reason_low = failure_reason.lower()
        if "outside workspace" in reason_low or "approval" in reason_low or "traversal" in reason_low:
            return None

        tasks = [
            ParsedTask(
                step_key=step.step_key,
                action=step.action,
                description=step.description,
                params=dict(step.params),
                depends_on=list(step.depends_on),
                expected_outcome=step.expected_outcome,
                requires_approval=step.requires_approval,
            )
            for step in plan.steps
        ]

        if failed_step.action in (
            ActionType.READ_FILE,
            ActionType.DETECT_FILE_TYPE,
            ActionType.COPY_FILE,
            ActionType.MOVE_FILE,
            ActionType.RENAME_FILE,
        ) and "does not exist" in reason_low:
            source_key = "source" if "source" in failed_step.params else "path"
            missing_value = str(failed_step.params.get(source_key, "")).strip()
            if missing_value:
                relocated = self._find_unique_file_in_workspace(
                    workspace_root, Path(missing_value).name
                )
                if relocated is not None:
                    for task in tasks:
                        if task.step_key == failed_step.step_key:
                            task.params[source_key] = relocated
                    return "relocated_missing_source", tasks

        if failed_step.action in (
            ActionType.MOVE_FILE,
            ActionType.COPY_FILE,
            ActionType.WRITE_FILE,
            ActionType.CREATE_FILE,
        ):
            dest_raw = str(
                failed_step.params.get("destination") or failed_step.params.get("path") or ""
            ).strip()
            if dest_raw:
                try:
                    resolved = resolve_safe_path(workspace_root, dest_raw)
                    folder_to_create = (
                        dest_raw
                        if failed_step.action == ActionType.MOVE_FILE
                        and "source_dir" in failed_step.params
                        else str(Path(dest_raw).parent.as_posix())
                    )
                    if folder_to_create not in ("", ".") and not resolved.parent.exists():
                        recovery_key = f"recover_mkdir_{failed_step.step_key}"
                        recovery_task = ParsedTask(
                            step_key=recovery_key,
                            action=ActionType.CREATE_FOLDER,
                            description=f"Recovery: create missing folder '{folder_to_create}'",
                            params={"path": folder_to_create},
                            depends_on=list(failed_step.depends_on),
                            expected_outcome=f"Directory '{folder_to_create}' created for recovery",
                        )
                        for task in tasks:
                            if task.step_key == failed_step.step_key:
                                task.depends_on = [*task.depends_on, recovery_key]
                        tasks.append(recovery_task)
                        return "create_missing_parent", tasks
                except PathSafetyError:
                    return None

        return None

    def _find_unique_file_in_workspace(
        self,
        workspace_root: Path,
        filename: str,
    ) -> str | None:
        if not filename:
            return None
        root = workspace_root.resolve()
        matches = [
            item.resolve().relative_to(root).as_posix()
            for item in root.rglob(filename)
            if item.is_file()
        ]
        if len(matches) == 1:
            return matches[0]
        return None
