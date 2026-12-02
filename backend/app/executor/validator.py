from pathlib import Path

from app.executor.base import ActionRegistry
from app.executor.safety import (
    ActionValidationError,
    ApprovalRequiredError,
    evaluate_destructive_action,
    resolve_safe_path,
)
from app.schemas.task import ActionType, ExecutionPlan, PlanStep


class ActionValidator:
    def __init__(self, registry: ActionRegistry) -> None:
        self.registry = registry

    def validate_plan(
        self,
        plan: ExecutionPlan,
        workspace_root: Path,
        dry_run: bool,
        approved: bool,
    ) -> tuple[bool, list[str]]:
        if not plan.steps:
            raise ActionValidationError("Execution plan contains zero steps.")

        virtual_created_paths: set[Path] = set()
        approval_reasons: list[str] = []

        for step in plan.steps:
            self._validate_step(step, workspace_root, virtual_created_paths)
            needs_approval, reason = evaluate_destructive_action(
                step.action, step.params, workspace_root
            )
            if needs_approval or step.requires_approval:
                approval_reasons.append(
                    reason or f"Step '{step.step_key}' ({step.action.value}) requires user approval."
                )

        requires_approval = len(approval_reasons) > 0
        if requires_approval and not dry_run and not approved:
            raise ApprovalRequiredError("; ".join(approval_reasons))

        return requires_approval, approval_reasons

    def _validate_step(
        self,
        step: PlanStep,
        workspace_root: Path,
        virtual_created_paths: set[Path],
    ) -> None:
        if self.registry.get(step.action) is None:
            raise ActionValidationError(
                f"Action '{step.action.value}' in step '{step.step_key}' is not supported."
            )

        params = step.params

        if step.action == ActionType.LIST_DIR:
            target_dir = resolve_safe_path(workspace_root, str(params.get("path", ".")))
            if target_dir not in virtual_created_paths and not target_dir.exists():
                raise ActionValidationError(
                    f"Directory '{params.get('path', '.')}' does not exist in workspace."
                )

        elif step.action == ActionType.CREATE_FOLDER:
            raw_path = str(params.get("path", "")).strip()
            if not raw_path:
                raise ActionValidationError("create_folder requires a non-empty 'path' parameter.")
            target_dir = resolve_safe_path(workspace_root, raw_path)
            virtual_created_paths.add(target_dir)

        elif step.action == ActionType.CREATE_FILE:
            raw_path = str(params.get("path", "")).strip()
            if not raw_path:
                raise ActionValidationError("create_file requires a non-empty 'path' parameter.")
            target_file = resolve_safe_path(workspace_root, raw_path)
            overwrite = bool(params.get("overwrite", False))
            if target_file.exists() and not overwrite:
                raise ActionValidationError(
                    f"File '{raw_path}' already exists; set overwrite=true with approval or use write_file."
                )
            virtual_created_paths.add(target_file)

        elif step.action == ActionType.WRITE_FILE:
            raw_path = str(params.get("path", "")).strip()
            if not raw_path:
                raise ActionValidationError("write_file requires a non-empty 'path' parameter.")
            mode = str(params.get("mode", "create")).lower()
            if mode not in ("create", "overwrite", "append"):
                raise ActionValidationError(
                    f"write_file mode '{mode}' must be one of: create, overwrite, append."
                )
            target_file = resolve_safe_path(workspace_root, raw_path)
            if mode == "create" and target_file.exists() and target_file not in virtual_created_paths:
                raise ActionValidationError(
                    f"File '{raw_path}' already exists; use mode='overwrite' (with approval) or mode='append'."
                )
            virtual_created_paths.add(target_file)

        elif step.action in (ActionType.READ_FILE, ActionType.DETECT_FILE_TYPE):
            raw_path = str(params.get("path", "")).strip()
            if not raw_path:
                raise ActionValidationError(
                    f"{step.action.value} requires a non-empty 'path' parameter."
                )
            target_file = resolve_safe_path(workspace_root, raw_path)
            if target_file not in virtual_created_paths and not target_file.is_file():
                raise ActionValidationError(
                    f"Target file '{raw_path}' does not exist in workspace."
                )

        elif step.action == ActionType.MOVE_FILE:
            destination = str(params.get("destination", "")).strip()
            if not destination:
                raise ActionValidationError("move_file requires a 'destination' parameter.")
            dest_path = resolve_safe_path(workspace_root, destination)

            if "source_dir" in params:
                source_dir = resolve_safe_path(workspace_root, str(params["source_dir"]))
                if source_dir not in virtual_created_paths and not source_dir.is_dir():
                    raise ActionValidationError(
                        f"Source directory '{params['source_dir']}' does not exist."
                    )
            else:
                raw_source = str(params.get("source", "")).strip()
                if not raw_source:
                    raise ActionValidationError("move_file requires 'source' or 'source_dir'.")
                source_path = resolve_safe_path(workspace_root, raw_source)
                if source_path not in virtual_created_paths and not source_path.exists():
                    raise ActionValidationError(f"Source path '{raw_source}' does not exist.")
            virtual_created_paths.add(dest_path)

        elif step.action == ActionType.COPY_FILE:
            raw_source = str(params.get("source", "")).strip()
            raw_dest = str(params.get("destination", "")).strip()
            if not raw_source or not raw_dest:
                raise ActionValidationError("copy_file requires both 'source' and 'destination'.")
            source_path = resolve_safe_path(workspace_root, raw_source)
            dest_path = resolve_safe_path(workspace_root, raw_dest)
            if source_path not in virtual_created_paths and not source_path.is_file():
                raise ActionValidationError(f"Source file '{raw_source}' does not exist.")
            virtual_created_paths.add(dest_path)

        elif step.action == ActionType.RENAME_FILE:
            raw_source = str(params.get("source", "")).strip()
            raw_target = str(params.get("target", "")).strip()
            if not raw_source or not raw_target:
                raise ActionValidationError("rename_file requires both 'source' and 'target'.")
            source_path = resolve_safe_path(workspace_root, raw_source)
            target_path = resolve_safe_path(workspace_root, raw_target)
            if source_path not in virtual_created_paths and not source_path.exists():
                raise ActionValidationError(f"Source '{raw_source}' does not exist.")
            if target_path.exists() and not bool(params.get("overwrite", False)):
                raise ActionValidationError(f"Target '{raw_target}' already exists.")
            virtual_created_paths.add(target_path)

        elif step.action == ActionType.DELETE_FILE:
            raw_path = str(params.get("path", "")).strip()
            if not raw_path:
                raise ActionValidationError("delete_file requires a non-empty 'path' parameter.")
            target = resolve_safe_path(workspace_root, raw_path)
            if target == workspace_root.resolve():
                raise ActionValidationError("Deleting the workspace root itself is forbidden.")
            if target not in virtual_created_paths and not target.exists():
                raise ActionValidationError(f"Target '{raw_path}' does not exist.")

        elif step.action == ActionType.ORGANIZE_BY_EXTENSION:
            raw_dir = str(params.get("target_dir", ".")).strip()
            target_dir = resolve_safe_path(workspace_root, raw_dir)
            if target_dir not in virtual_created_paths and not target_dir.is_dir():
                raise ActionValidationError(f"Target directory '{raw_dir}' does not exist.")
