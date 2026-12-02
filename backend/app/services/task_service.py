from pathlib import Path
from time import perf_counter
from uuid import uuid4

from sqlalchemy.orm import Session

from app.ai.factory import get_intent_parser
from app.ai.rule_parser import RuleBasedIntentParser
from app.ai.semantic_network import SemanticNetworkBuilder
from app.core.config import settings
from app.db.repository import TaskRepository
from app.executor.runner import ExecutionRunner
from app.executor.safety import (
    ActionValidationError,
    ApprovalRequiredError,
    PathSafetyError,
)
from app.planner.dag_planner import CyclicDependencyError, DAGPlanner
from app.schemas.task import (
    ActionLogEntry,
    CreatePlanRequest,
    ExecutePlanRequest,
    RecoveryAttempt,
    SemanticNetwork,
    TaskRunResponse,
    TaskStatus,
)
from app.services.recovery_service import FailureRecoveryService
from app.verifier.verifier import TaskVerifier


class TaskNotFoundError(LookupError):
    pass


class InvalidTaskStateError(ValueError):
    pass


class TaskOrchestrationService:
    def __init__(
        self,
        db_session: Session,
        workspace_root: Path | None = None,
    ) -> None:
        self.repository = TaskRepository(db_session)
        self.workspace_root = (workspace_root or settings.workspace_root).resolve()
        self.workspace_root.mkdir(parents=True, exist_ok=True)
        self.planner = DAGPlanner()
        self.runner = ExecutionRunner()
        self.verifier = TaskVerifier()
        self.semantic_builder = SemanticNetworkBuilder()
        self.recovery_service = FailureRecoveryService(self.planner, self.runner)

    def create_plan(self, request: CreatePlanRequest) -> TaskRunResponse:
        task_run_id = f"run-{uuid4().hex[:8]}"
        parser = get_intent_parser(provider_override=request.ai_provider)
        analyzer = RuleBasedIntentParser()

        if request.tasks is not None:
            parsed_tasks = request.tasks
            provider_name = "explicit_tasks"
            intent_analysis = analyzer.analyze_intent(
                instruction=request.instruction,
                clauses=[request.instruction],
                tasks=parsed_tasks,
                provider=provider_name,
                used_fallback=False,
                warnings=[],
            )
        else:
            parse_result = parser.parse(
                instruction=request.instruction,
                workspace_root=self.workspace_root,
            )
            parsed_tasks = parse_result.tasks
            provider_name = parse_result.provider
            intent_analysis = parse_result.analysis or analyzer.analyze_intent(
                instruction=request.instruction,
                clauses=[request.instruction],
                tasks=parsed_tasks,
                provider=provider_name,
                used_fallback=False,
                warnings=parse_result.warnings,
            )

        try:
            plan = self.planner.build_plan(
                task_run_id=task_run_id,
                instruction=request.instruction,
                parsed_tasks=parsed_tasks,
            )
        except (CyclicDependencyError, ValueError) as exc:
            raise ActionValidationError(str(exc)) from exc

        semantic_network = self.semantic_builder.build(
            plan=plan,
            intent_analysis=intent_analysis,
        )

        requires_approval = False
        approval_reason = ""
        initial_status = TaskStatus.PLANNED

        try:
            requires_approval, reasons = self.runner.validate(
                plan=plan,
                workspace_root=self.workspace_root,
                dry_run=True,
                approved=False,
            )
            if requires_approval:
                approval_reason = "; ".join(reasons)
                if not request.dry_run:
                    initial_status = TaskStatus.AWAITING_APPROVAL
        except (PathSafetyError, ActionValidationError) as exc:
            self.repository.create_task_run(
                task_run_id=task_run_id,
                instruction=request.instruction,
                ai_provider=provider_name,
                dry_run=request.dry_run,
                plan=plan,
                requires_approval=False,
                approval_reason="",
                initial_status=TaskStatus.FAILED,
                intent_analysis=intent_analysis,
                semantic_network=semantic_network,
            )
            self.repository.add_action_log(
                task_run_id=task_run_id,
                step_key="validation",
                action="validate",
                success=False,
                dry_run=request.dry_run,
                message=str(exc),
                level="ERROR",
            )
            raise ActionValidationError(str(exc)) from exc

        record = self.repository.create_task_run(
            task_run_id=task_run_id,
            instruction=request.instruction,
            ai_provider=provider_name,
            dry_run=request.dry_run,
            plan=plan,
            requires_approval=requires_approval,
            approval_reason=approval_reason,
            initial_status=initial_status,
            intent_analysis=intent_analysis,
            semantic_network=semantic_network,
        )
        self.repository.add_action_log(
            task_run_id=task_run_id,
            step_key="planner",
            action="plan",
            success=True,
            dry_run=request.dry_run,
            message=(
                f"Built DAG plan ({len(plan.steps)} step(s)) and Semantic Network "
                f"({semantic_network.metrics.node_count} nodes, {semantic_network.metrics.edge_count} edges)."
            ),
            level="INFO",
        )
        return self.repository.to_response_schema(record)

    def approve_task(self, task_id: str, approved: bool = True) -> TaskRunResponse:
        record = self.repository.get_task_run(task_id)
        if record is None:
            raise TaskNotFoundError(f"Task '{task_id}' not found.")
        if record.status == TaskStatus.CANCELLED.value:
            raise InvalidTaskStateError(f"Cancelled task '{task_id}' cannot be approved.")

        updated = self.repository.approve_task_run(task_id, approved=approved)
        self.repository.add_action_log(
            task_run_id=task_id,
            step_key="approval",
            action="approve",
            success=True,
            dry_run=updated.dry_run,  # type: ignore[union-attr]
            message="User approval granted for destructive operations."
            if approved
            else "User approval revoked.",
            level="INFO",
        )
        return self.repository.to_response_schema(updated)  # type: ignore[arg-type]

    def execute_task(
        self,
        task_id: str,
        request: ExecutePlanRequest,
    ) -> TaskRunResponse:
        record = self.repository.get_task_run(task_id)
        if record is None:
            raise TaskNotFoundError(f"Task '{task_id}' not found.")
        if record.status == TaskStatus.CANCELLED.value:
            raise InvalidTaskStateError(f"Task '{task_id}' is cancelled and cannot run.")

        effective_dry_run = record.dry_run if request.dry_run is None else request.dry_run
        effective_approved = record.approved or request.approved
        if request.approved and not record.approved:
            self.repository.approve_task_run(task_id, approved=True)

        schema_before = self.repository.to_response_schema(record)
        plan = schema_before.plan
        recovery_attempts: list[RecoveryAttempt] = []

        try:
            self.runner.validate(
                plan=plan,
                workspace_root=self.workspace_root,
                dry_run=effective_dry_run,
                approved=effective_approved,
            )
        except ApprovalRequiredError as exc:
            self.repository.update_task_status(
                task_id,
                status=TaskStatus.AWAITING_APPROVAL,
                dry_run=effective_dry_run,
            )
            self.repository.add_action_log(
                task_id,
                step_key="approval",
                action="validate",
                success=False,
                dry_run=effective_dry_run,
                message=str(exc),
                level="WARN",
            )
            raise
        except PathSafetyError as exc:
            self.repository.update_task_status(
                task_id,
                status=TaskStatus.FAILED,
                dry_run=effective_dry_run,
                mark_completed=True,
            )
            self.repository.add_action_log(
                task_id,
                step_key="validation",
                action="validate",
                success=False,
                dry_run=effective_dry_run,
                message=str(exc),
                level="ERROR",
            )
            raise
        except ActionValidationError as exc:
            recovered_val = False
            if request.enable_recovery and not effective_dry_run:
                recovered_val, updated_plan, attempts = (
                    self.recovery_service.attempt_validation_recovery(
                        plan=plan,
                        validation_error=str(exc),
                        workspace_root=self.workspace_root,
                        dry_run=effective_dry_run,
                        approved=effective_approved,
                    )
                )
                recovery_attempts.extend(attempts)
                if recovered_val:
                    plan = updated_plan
                    new_network = self.semantic_builder.build(
                        plan=plan,
                        intent_analysis=schema_before.intent_analysis,
                    )
                    self.repository.replace_plan_steps_and_network(
                        task_id,
                        plan=plan,
                        semantic_network=new_network,
                    )
                    self.repository.add_action_log(
                        task_id,
                        step_key="recovery",
                        action="recover",
                        success=True,
                        dry_run=effective_dry_run,
                        message=f"Recovered pre-execution failure via '{attempts[0].strategy}'.",
                        details=attempts[0].model_dump(),
                        level="WARN",
                    )

            if not recovered_val:
                self.repository.save_recovery_attempts(task_id, recovery_attempts)
                self.repository.update_task_status(
                    task_id,
                    status=TaskStatus.FAILED,
                    dry_run=effective_dry_run,
                    mark_completed=True,
                )
                self.repository.add_action_log(
                    task_id,
                    step_key="validation",
                    action="validate",
                    success=False,
                    dry_run=effective_dry_run,
                    message=str(exc),
                    level="ERROR",
                )
                raise

        self.repository.clear_execution_artifacts(task_id)
        self.repository.update_task_status(
            task_id,
            status=TaskStatus.RUNNING,
            dry_run=effective_dry_run,
        )

        started_at = perf_counter()
        step_results = self.runner.run(
            plan=plan,
            workspace_root=self.workspace_root,
            dry_run=effective_dry_run,
            approved=effective_approved,
        )

        if request.enable_recovery and any(not res.success for res in step_results):
            recovered_exec, updated_plan, exec_attempts, combined_results = (
                self.recovery_service.attempt_recovery(
                    plan=plan,
                    initial_results=step_results,
                    workspace_root=self.workspace_root,
                    dry_run=effective_dry_run,
                    approved=effective_approved,
                )
            )
            recovery_attempts.extend(exec_attempts)
            step_results = combined_results
            if exec_attempts:
                self.repository.add_action_log(
                    task_id,
                    step_key="recovery",
                    action="recover",
                    success=recovered_exec,
                    dry_run=effective_dry_run,
                    message=(
                        f"Recovery strategy '{exec_attempts[0].strategy}' "
                        f"{'succeeded' if recovered_exec else 'could not recover'}."
                    ),
                    details=exec_attempts[0].model_dump(),
                    level="INFO" if recovered_exec else "ERROR",
                )
            if recovered_exec:
                plan = updated_plan
                new_network = self.semantic_builder.build(
                    plan=plan,
                    intent_analysis=schema_before.intent_analysis,
                )
                self.repository.replace_plan_steps_and_network(
                    task_id,
                    plan=plan,
                    semantic_network=new_network,
                )

        if recovery_attempts:
            self.repository.save_recovery_attempts(task_id, recovery_attempts)

        files_affected = 0
        execution_failed = False
        for result in step_results:
            step_status = TaskStatus.COMPLETED if result.success else TaskStatus.FAILED
            self.repository.update_step_status(task_id, result.step_key, step_status)
            self.repository.add_action_log(
                task_run_id=task_id,
                step_key=result.step_key,
                action=result.action.value,
                success=result.success,
                dry_run=result.dry_run,
                message=result.message,
                details=result.details,
                level="INFO" if result.success else "ERROR",
            )
            files_affected += int(result.details.get("files_affected", 0))
            if not result.success:
                execution_failed = True

        verification = self.verifier.verify(
            plan=plan,
            step_results=step_results,
            workspace_root=self.workspace_root,
            dry_run=effective_dry_run,
        )
        self.repository.save_verification_report(task_id, verification)

        if verification.passed and not execution_failed:
            for result in step_results:
                self.repository.update_step_status(task_id, result.step_key, TaskStatus.VERIFIED)
            final_status = TaskStatus.VERIFIED
        else:
            final_status = TaskStatus.FAILED

        duration_ms = max(1, int((perf_counter() - started_at) * 1000))
        updated_record = self.repository.update_task_status(
            task_id,
            status=final_status,
            dry_run=effective_dry_run,
            files_affected=files_affected,
            duration_ms=duration_ms,
            mark_completed=True,
        )
        return self.repository.to_response_schema(updated_record)  # type: ignore[arg-type]

    def update_step_params(
        self,
        task_id: str,
        step_key: str,
        params: dict,
    ) -> TaskRunResponse:
        record = self.repository.get_task_run(task_id)
        if record is None:
            raise TaskNotFoundError(f"Task '{task_id}' not found.")
        if record.status in (TaskStatus.RUNNING.value, TaskStatus.CANCELLED.value):
            raise InvalidTaskStateError(
                f"Cannot edit step parameters while task is '{record.status}'."
            )
        updated = self.repository.update_step_params(task_id, step_key, params)
        if updated is None:
            raise TaskNotFoundError(f"Step '{step_key}' not found in task '{task_id}'.")
        response_schema = self.repository.to_response_schema(updated)
        rebuilt_network = self.semantic_builder.build(
            plan=response_schema.plan,
            intent_analysis=response_schema.intent_analysis,
        )
        self.repository.replace_plan_steps_and_network(
            task_id,
            plan=response_schema.plan,
            semantic_network=rebuilt_network,
        )
        return self.get_task(task_id)

    def get_semantic_network(self, task_id: str) -> SemanticNetwork:
        task_run = self.get_task(task_id)
        if task_run.semantic_network is not None:
            return task_run.semantic_network
        return self.semantic_builder.build(
            plan=task_run.plan,
            intent_analysis=task_run.intent_analysis,
        )

    def update_status(self, task_id: str, new_status: TaskStatus) -> TaskRunResponse:
        record = self.repository.get_task_run(task_id)
        if record is None:
            raise TaskNotFoundError(f"Task '{task_id}' not found.")

        allowed_transitions: dict[TaskStatus, set[TaskStatus]] = {
            TaskStatus.PLANNED: {TaskStatus.CANCELLED, TaskStatus.AWAITING_APPROVAL},
            TaskStatus.AWAITING_APPROVAL: {TaskStatus.CANCELLED, TaskStatus.PLANNED},
            TaskStatus.FAILED: {TaskStatus.PLANNED, TaskStatus.CANCELLED},
            TaskStatus.VERIFIED: set(),
            TaskStatus.COMPLETED: {TaskStatus.VERIFIED},
            TaskStatus.RUNNING: {TaskStatus.FAILED, TaskStatus.CANCELLED},
            TaskStatus.CANCELLED: set(),
        }
        current_status = TaskStatus(record.status)
        if new_status != current_status and new_status not in allowed_transitions[current_status]:
            raise InvalidTaskStateError(
                f"Cannot transition task from '{current_status.value}' to '{new_status.value}'."
            )

        updated = self.repository.update_task_status(task_id, status=new_status)
        return self.repository.to_response_schema(updated)  # type: ignore[arg-type]

    def get_task(self, task_id: str) -> TaskRunResponse:
        record = self.repository.get_task_run(task_id)
        if record is None:
            raise TaskNotFoundError(f"Task '{task_id}' not found.")
        return self.repository.to_response_schema(record)

    def list_tasks(
        self,
        status_filter: TaskStatus | None = None,
        limit: int = 50,
    ) -> list[TaskRunResponse]:
        records = self.repository.list_task_runs(status_filter=status_filter, limit=limit)
        return [self.repository.to_response_schema(record) for record in records]

    def get_task_logs(self, task_id: str) -> list[ActionLogEntry]:
        record = self.repository.get_task_run(task_id)
        if record is None:
            raise TaskNotFoundError(f"Task '{task_id}' not found.")
        return self.repository.list_action_logs(task_id)

    def delete_task(self, task_id: str) -> None:
        deleted = self.repository.delete_task_run(task_id)
        if not deleted:
            raise TaskNotFoundError(f"Task '{task_id}' not found.")
