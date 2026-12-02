from pathlib import Path

from app.executor.safety import PathSafetyError, resolve_safe_path
from app.schemas.task import (
    ActionType,
    ExecutionPlan,
    StepResult,
    VerificationCheck,
    VerificationReport,
)


class TaskVerifier:
    def verify(
        self,
        plan: ExecutionPlan,
        step_results: list[StepResult],
        workspace_root: Path,
        dry_run: bool = True,
    ) -> VerificationReport:
        if dry_run:
            checks = [
                VerificationCheck(
                    step_key=result.step_key,
                    check_name="dry_run_validation",
                    passed=result.success,
                    message=result.message,
                )
                for result in step_results
            ]
            all_passed = bool(checks) and all(check.passed for check in checks)
            return VerificationReport(
                task_run_id=plan.task_run_id,
                passed=all_passed,
                checks=checks,
                summary="Dry-run verification completed without disk modifications."
                if all_passed
                else "Dry-run validation failed.",
            )

        result_by_key = {result.step_key: result for result in step_results}
        checks: list[VerificationCheck] = []

        for step in plan.steps:
            result = result_by_key.get(step.step_key)
            if result is None:
                checks.append(
                    VerificationCheck(
                        step_key=step.step_key,
                        check_name="step_executed",
                        passed=False,
                        message="Step did not execute due to an earlier failure.",
                    )
                )
                continue

            if not result.success:
                checks.append(
                    VerificationCheck(
                        step_key=step.step_key,
                        check_name="execution_succeeded",
                        passed=False,
                        message=result.message,
                    )
                )
                continue

            checks.extend(self._verify_step_post_conditions(step, result, workspace_root))

        all_passed = bool(checks) and all(check.passed for check in checks)
        passed_count = sum(1 for check in checks if check.passed)
        return VerificationReport(
            task_run_id=plan.task_run_id,
            passed=all_passed,
            checks=checks,
            summary=f"Verified {passed_count}/{len(checks)} post-condition checks on workspace filesystem.",
        )

    def _verify_step_post_conditions(
        self,
        step,
        result: StepResult,
        workspace_root: Path,
    ) -> list[VerificationCheck]:
        checks: list[VerificationCheck] = []
        params = step.params

        try:
            if step.action == ActionType.CREATE_FOLDER:
                target = resolve_safe_path(workspace_root, str(params.get("path", "")))
                exists = target.is_dir()
                checks.append(
                    VerificationCheck(
                        step_key=step.step_key,
                        check_name="target_dir_exists",
                        passed=exists,
                        message=f"Directory '{params.get('path')}' exists."
                        if exists
                        else f"Directory '{params.get('path')}' missing.",
                    )
                )

            elif step.action in (ActionType.CREATE_FILE, ActionType.WRITE_FILE):
                target = resolve_safe_path(workspace_root, str(params.get("path", "")))
                exists = target.is_file()
                expected_content = str(params.get("content", ""))
                content_ok = exists and (
                    not expected_content or expected_content in target.read_text(encoding="utf-8")
                )
                checks.append(
                    VerificationCheck(
                        step_key=step.step_key,
                        check_name="file_written_verified",
                        passed=content_ok,
                        message=f"File '{params.get('path')}' exists with expected content."
                        if content_ok
                        else f"File '{params.get('path')}' failed content verification.",
                    )
                )

            elif step.action == ActionType.RENAME_FILE:
                source = resolve_safe_path(workspace_root, str(params.get("source", "")))
                target = resolve_safe_path(workspace_root, str(params.get("target", "")))
                passed = target.exists() and not source.exists()
                checks.append(
                    VerificationCheck(
                        step_key=step.step_key,
                        check_name="rename_completed",
                        passed=passed,
                        message=f"Renamed '{params.get('source')}' to '{params.get('target')}'."
                        if passed
                        else "Rename post-condition check failed.",
                    )
                )

            elif step.action == ActionType.COPY_FILE:
                dest_str = str(result.details.get("destination", params.get("destination", "")))
                source = resolve_safe_path(workspace_root, str(params.get("source", "")))
                dest = resolve_safe_path(workspace_root, dest_str)
                expected_size = result.details.get("size_bytes")
                if source.is_file():
                    passed = dest.is_file() and source.stat().st_size == dest.stat().st_size
                else:
                    passed = dest.is_file() and (
                        expected_size is None or dest.stat().st_size == expected_size
                    )
                checks.append(
                    VerificationCheck(
                        step_key=step.step_key,
                        check_name="copy_size_match",
                        passed=passed,
                        message=f"Copied file '{dest_str}' matches expected size."
                        if passed
                        else "Copied file missing or size mismatch.",
                    )
                )

            elif step.action == ActionType.MOVE_FILE:
                if "source_dir" in params:
                    dest = resolve_safe_path(workspace_root, str(params.get("destination", "")))
                    moved_files = result.details.get("moved_files", [])
                    all_present = dest.is_dir() and all((dest / name).is_file() for name in moved_files)
                    checks.append(
                        VerificationCheck(
                            step_key=step.step_key,
                            check_name="moved_files_present",
                            passed=all_present,
                            message=f"Confirmed {len(moved_files)} moved file(s) in '{params.get('destination')}'."
                            if all_present
                            else "One or more moved files missing at destination.",
                        )
                    )
                else:
                    dest_str = str(result.details.get("destination", params.get("destination", "")))
                    source = resolve_safe_path(workspace_root, str(params.get("source", "")))
                    dest = resolve_safe_path(workspace_root, dest_str)
                    passed = dest.exists() and not source.exists()
                    checks.append(
                        VerificationCheck(
                            step_key=step.step_key,
                            check_name="file_relocated",
                            passed=passed,
                            message=f"Moved file confirmed at '{dest_str}'."
                            if passed
                            else "Move post-condition failed.",
                        )
                    )

            elif step.action == ActionType.DELETE_FILE:
                target = resolve_safe_path(workspace_root, str(params.get("path", "")))
                passed = not target.exists()
                checks.append(
                    VerificationCheck(
                        step_key=step.step_key,
                        check_name="target_deleted",
                        passed=passed,
                        message=f"Confirmed '{params.get('path')}' removed."
                        if passed
                        else f"'{params.get('path')}' still exists.",
                    )
                )

            elif step.action == ActionType.ORGANIZE_BY_EXTENSION:
                target_dir = resolve_safe_path(workspace_root, str(params.get("target_dir", ".")))
                categories = result.details.get("categories", {})
                passed = all(
                    (target_dir / category).is_dir()
                    and all((target_dir / category / fname).is_file() for fname in files)
                    for category, files in categories.items()
                )
                checks.append(
                    VerificationCheck(
                        step_key=step.step_key,
                        check_name="categories_verified",
                        passed=passed,
                        message=f"Verified {len(categories)} organized category folder(s)."
                        if passed
                        else "Organized category structure verification failed.",
                    )
                )

            else:
                checks.append(
                    VerificationCheck(
                        step_key=step.step_key,
                        check_name="action_completed",
                        passed=result.success,
                        message=result.message,
                    )
                )
        except PathSafetyError as exc:
            checks.append(
                VerificationCheck(
                    step_key=step.step_key,
                    check_name="sandbox_confinement",
                    passed=False,
                    message=str(exc),
                )
            )

        return checks
