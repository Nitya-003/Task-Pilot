import json
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.models import (
    ActionLogRecord,
    PlanStepRecord,
    TaskRunRecord,
    VerificationReportRecord,
)
from app.schemas.task import (
    ActionLogEntry,
    ActionType,
    ExecutionPlan,
    IntentAnalysis,
    PlanEdge,
    PlanStep,
    RecoveryAttempt,
    SemanticNetwork,
    StepResult,
    TaskRunResponse,
    TaskStatus,
    VerificationCheck,
    VerificationReport,
)


class TaskRepository:
    def __init__(self, db_session: Session) -> None:
        self.db_session = db_session

    def create_task_run(
        self,
        task_run_id: str,
        instruction: str,
        ai_provider: str,
        dry_run: bool,
        plan: ExecutionPlan,
        requires_approval: bool = False,
        approval_reason: str = "",
        initial_status: TaskStatus = TaskStatus.PLANNED,
        intent_analysis: IntentAnalysis | None = None,
        semantic_network: SemanticNetwork | None = None,
    ) -> TaskRunRecord:
        record = TaskRunRecord(
            id=task_run_id,
            instruction=instruction,
            status=initial_status.value,
            ai_provider=ai_provider,
            dry_run=dry_run,
            approved=False,
            requires_approval=requires_approval,
            approval_reason=approval_reason,
            edges_json=json.dumps([edge.model_dump() for edge in plan.edges]),
            intent_analysis_json=intent_analysis.model_dump_json()
            if intent_analysis is not None
            else "",
            semantic_network_json=semantic_network.model_dump_json()
            if semantic_network is not None
            else "",
            recovery_attempts_json="[]",
        )
        self.db_session.add(record)

        for step in plan.steps:
            step_record = PlanStepRecord(
                task_run_id=task_run_id,
                step_key=step.step_key,
                order_index=step.order_index,
                action=step.action.value,
                description=step.description,
                params_json=json.dumps(step.params),
                depends_on_json=json.dumps(step.depends_on),
                expected_outcome=step.expected_outcome,
                requires_approval=step.requires_approval,
                status=step.status.value,
            )
            self.db_session.add(step_record)

        self.db_session.commit()
        return self.get_task_run(task_run_id)  # type: ignore[return-value]

    def get_task_run(self, task_run_id: str) -> TaskRunRecord | None:
        statement = (
            select(TaskRunRecord)
            .where(TaskRunRecord.id == task_run_id)
            .options(
                selectinload(TaskRunRecord.steps),
                selectinload(TaskRunRecord.logs),
                selectinload(TaskRunRecord.verification),
            )
        )
        return self.db_session.scalar(statement)

    def list_task_runs(
        self,
        status_filter: TaskStatus | None = None,
        limit: int = 50,
    ) -> list[TaskRunRecord]:
        statement = (
            select(TaskRunRecord)
            .options(
                selectinload(TaskRunRecord.steps),
                selectinload(TaskRunRecord.logs),
                selectinload(TaskRunRecord.verification),
            )
            .order_by(TaskRunRecord.created_at.desc())
            .limit(limit)
        )
        if status_filter is not None:
            statement = statement.where(TaskRunRecord.status == status_filter.value)
        return list(self.db_session.scalars(statement).all())

    def replace_plan_steps_and_network(
        self,
        task_run_id: str,
        plan: ExecutionPlan,
        semantic_network: SemanticNetwork | None = None,
    ) -> TaskRunRecord | None:
        record = self.get_task_run(task_run_id)
        if record is None:
            return None
        record.steps.clear()
        record.edges_json = json.dumps([edge.model_dump() for edge in plan.edges])
        if semantic_network is not None:
            record.semantic_network_json = semantic_network.model_dump_json()

        for step in plan.steps:
            record.steps.append(
                PlanStepRecord(
                    task_run_id=task_run_id,
                    step_key=step.step_key,
                    order_index=step.order_index,
                    action=step.action.value,
                    description=step.description,
                    params_json=json.dumps(step.params),
                    depends_on_json=json.dumps(step.depends_on),
                    expected_outcome=step.expected_outcome,
                    requires_approval=step.requires_approval,
                    status=step.status.value,
                )
            )
        self.db_session.commit()
        return self.get_task_run(task_run_id)

    def save_recovery_attempts(
        self,
        task_run_id: str,
        attempts: list[RecoveryAttempt],
    ) -> None:
        record = self.get_task_run(task_run_id)
        if record is None:
            return
        record.recovery_attempts_json = json.dumps(
            [attempt.model_dump() for attempt in attempts]
        )
        self.db_session.commit()

    def update_task_status(
        self,
        task_run_id: str,
        status: TaskStatus,
        dry_run: bool | None = None,
        files_affected: int | None = None,
        duration_ms: int | None = None,
        mark_completed: bool = False,
    ) -> TaskRunRecord | None:
        record = self.get_task_run(task_run_id)
        if record is None:
            return None
        record.status = status.value
        if dry_run is not None:
            record.dry_run = dry_run
        if files_affected is not None:
            record.files_affected = files_affected
        if duration_ms is not None:
            record.duration_ms = duration_ms
        if mark_completed:
            record.completed_at = datetime.now(UTC)
        self.db_session.commit()
        return self.get_task_run(task_run_id)

    def approve_task_run(self, task_run_id: str, approved: bool) -> TaskRunRecord | None:
        record = self.get_task_run(task_run_id)
        if record is None:
            return None
        record.approved = approved
        if approved and record.status == TaskStatus.AWAITING_APPROVAL.value:
            record.status = TaskStatus.PLANNED.value
        self.db_session.commit()
        return self.get_task_run(task_run_id)

    def update_step_status(self, task_run_id: str, step_key: str, status: TaskStatus) -> None:
        statement = select(PlanStepRecord).where(
            PlanStepRecord.task_run_id == task_run_id,
            PlanStepRecord.step_key == step_key,
        )
        step_record = self.db_session.scalar(statement)
        if step_record is not None:
            step_record.status = status.value
            self.db_session.commit()

    def update_step_params(
        self,
        task_run_id: str,
        step_key: str,
        params: dict,
    ) -> TaskRunRecord | None:
        statement = select(PlanStepRecord).where(
            PlanStepRecord.task_run_id == task_run_id,
            PlanStepRecord.step_key == step_key,
        )
        step_record = self.db_session.scalar(statement)
        if step_record is None:
            return None
        current = json.loads(step_record.params_json or "{}")
        current.update(params)
        step_record.params_json = json.dumps(current)
        self.db_session.commit()
        return self.get_task_run(task_run_id)

    def clear_execution_artifacts(self, task_run_id: str) -> None:
        record = self.get_task_run(task_run_id)
        if record is None:
            return
        record.logs = [
            log for log in record.logs if log.step_key in ("planner", "approval")
        ]
        record.recovery_attempts_json = "[]"
        if record.verification is not None:
            self.db_session.delete(record.verification)
        for step in record.steps:
            step.status = TaskStatus.PLANNED.value
        self.db_session.commit()

    def add_action_log(
        self,
        task_run_id: str,
        step_key: str,
        action: str,
        success: bool,
        dry_run: bool,
        message: str,
        details: dict | None = None,
        level: str = "INFO",
    ) -> ActionLogRecord:
        log_record = ActionLogRecord(
            task_run_id=task_run_id,
            step_key=step_key,
            action=action,
            level=level,
            success=success,
            dry_run=dry_run,
            message=message,
            details_json=json.dumps(details or {}),
        )
        self.db_session.add(log_record)
        self.db_session.commit()
        self.db_session.refresh(log_record)
        return log_record

    def list_action_logs(self, task_run_id: str) -> list[ActionLogEntry]:
        statement = (
            select(ActionLogRecord)
            .where(ActionLogRecord.task_run_id == task_run_id)
            .order_by(ActionLogRecord.id.asc())
        )
        rows = self.db_session.scalars(statement).all()
        return [
            ActionLogEntry(
                id=row.id,
                task_run_id=row.task_run_id,
                step_key=row.step_key,
                action=row.action,
                level=row.level,
                success=row.success,
                dry_run=row.dry_run,
                message=row.message,
                details=json.loads(row.details_json),
                created_at=row.created_at,
            )
            for row in rows
        ]

    def save_verification_report(
        self,
        task_run_id: str,
        report: VerificationReport,
    ) -> VerificationReportRecord:
        existing = self.db_session.scalar(
            select(VerificationReportRecord).where(
                VerificationReportRecord.task_run_id == task_run_id
            )
        )
        checks_serialized = json.dumps([check.model_dump() for check in report.checks])
        if existing is not None:
            existing.passed = report.passed
            existing.checks_json = checks_serialized
            existing.summary = report.summary
            self.db_session.commit()
            self.db_session.refresh(existing)
            return existing

        record = VerificationReportRecord(
            task_run_id=task_run_id,
            passed=report.passed,
            checks_json=checks_serialized,
            summary=report.summary,
        )
        self.db_session.add(record)
        self.db_session.commit()
        self.db_session.refresh(record)
        return record

    def delete_task_run(self, task_run_id: str) -> bool:
        record = self.get_task_run(task_run_id)
        if record is None:
            return False
        self.db_session.delete(record)
        self.db_session.commit()
        return True

    def to_response_schema(self, record: TaskRunRecord) -> TaskRunResponse:
        edges_raw = json.loads(record.edges_json or "[]")
        edges = [PlanEdge(**item) for item in edges_raw]
        steps = [
            PlanStep(
                step_key=step.step_key,
                order_index=step.order_index,
                action=ActionType(step.action),
                description=step.description,
                params=json.loads(step.params_json or "{}"),
                depends_on=json.loads(step.depends_on_json or "[]"),
                expected_outcome=step.expected_outcome,
                requires_approval=step.requires_approval,
                status=TaskStatus(step.status),
            )
            for step in record.steps
        ]
        plan = ExecutionPlan(
            task_run_id=record.id,
            instruction=record.instruction,
            steps=steps,
            edges=edges,
        )
        step_results = [
            StepResult(
                step_key=log.step_key,
                action=ActionType(log.action) if log.action else ActionType.LIST_DIR,
                success=log.success,
                dry_run=log.dry_run,
                message=log.message,
                timestamp=log.created_at.strftime("%H:%M:%S.%f")[:-3],
                details=json.loads(log.details_json or "{}"),
            )
            for log in record.logs
            if log.action in {action.value for action in ActionType}
        ]
        verification: VerificationReport | None = None
        if record.verification is not None:
            checks_raw = json.loads(record.verification.checks_json or "[]")
            verification = VerificationReport(
                task_run_id=record.id,
                passed=record.verification.passed,
                checks=[VerificationCheck(**item) for item in checks_raw],
                summary=record.verification.summary,
            )

        intent_analysis = (
            IntentAnalysis.model_validate_json(record.intent_analysis_json)
            if record.intent_analysis_json
            else None
        )
        semantic_network = (
            SemanticNetwork.model_validate_json(record.semantic_network_json)
            if record.semantic_network_json
            else None
        )
        recovery_attempts = [
            RecoveryAttempt(**item)
            for item in json.loads(record.recovery_attempts_json or "[]")
        ]

        return TaskRunResponse(
            id=record.id,
            instruction=record.instruction,
            status=TaskStatus(record.status),
            ai_provider=record.ai_provider,
            dry_run=record.dry_run,
            approved=record.approved,
            requires_approval=record.requires_approval,
            approval_reason=record.approval_reason,
            files_affected=record.files_affected,
            duration_ms=record.duration_ms,
            intent_analysis=intent_analysis,
            semantic_network=semantic_network,
            plan=plan,
            step_results=step_results,
            recovery_attempts=recovery_attempts,
            verification=verification,
            created_at=record.created_at,
            completed_at=record.completed_at,
        )
