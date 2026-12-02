from pathlib import Path

from app.executor.base import ActionRegistry
from app.executor.file_actions import build_default_registry, current_timestamp
from app.executor.safety import (
    ActionValidationError,
    ApprovalRequiredError,
    PathSafetyError,
)
from app.executor.validator import ActionValidator
from app.schemas.task import ExecutionPlan, StepResult


class ExecutionRunner:
    def __init__(self, registry: ActionRegistry | None = None) -> None:
        self.registry = registry or build_default_registry()
        self.validator = ActionValidator(self.registry)

    def validate(
        self,
        plan: ExecutionPlan,
        workspace_root: Path,
        dry_run: bool = True,
        approved: bool = False,
    ) -> tuple[bool, list[str]]:
        return self.validator.validate_plan(
            plan=plan,
            workspace_root=workspace_root,
            dry_run=dry_run,
            approved=approved,
        )

    def run(
        self,
        plan: ExecutionPlan,
        workspace_root: Path,
        dry_run: bool = True,
        approved: bool = False,
    ) -> list[StepResult]:
        self.validate(
            plan=plan,
            workspace_root=workspace_root,
            dry_run=dry_run,
            approved=approved,
        )

        results: list[StepResult] = []
        for step in plan.steps:
            handler = self.registry.get(step.action)
            if handler is None:
                results.append(
                    StepResult(
                        step_key=step.step_key,
                        action=step.action,
                        success=False,
                        dry_run=dry_run,
                        timestamp=current_timestamp(),
                        message=f"No handler registered for action '{step.action.value}'.",
                    )
                )
                break

            try:
                result = handler.execute(
                    step_key=step.step_key,
                    params=step.params,
                    workspace_root=workspace_root,
                    dry_run=dry_run,
                    approved=approved,
                )
            except (PathSafetyError, ApprovalRequiredError, ActionValidationError) as exc:
                result = StepResult(
                    step_key=step.step_key,
                    action=step.action,
                    success=False,
                    dry_run=dry_run,
                    timestamp=current_timestamp(),
                    message=str(exc),
                )

            results.append(result)
            if not result.success:
                break

        return results
