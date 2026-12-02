import os
from pathlib import Path, PureWindowsPath
from typing import Any

from app.schemas.task import ActionType


class PathSafetyError(ValueError):
    pass


class ActionValidationError(ValueError):
    pass


class ApprovalRequiredError(PermissionError):
    pass


def resolve_safe_path(workspace_root: Path, relative_or_target: str) -> Path:
    if not relative_or_target or not isinstance(relative_or_target, str):
        raise PathSafetyError("Target path must be a non-empty string.")
    if "\x00" in relative_or_target:
        raise PathSafetyError("Null bytes are not permitted in paths.")

    normalized_raw = relative_or_target.strip()
    windows_path = PureWindowsPath(normalized_raw)
    if windows_path.drive or normalized_raw.startswith("\\\\"):
        raise PathSafetyError(
            f"Blocked absolute or drive-qualified path '{relative_or_target}'."
        )

    raw_path = Path(normalized_raw)
    if raw_path.is_absolute():
        root = workspace_root.resolve()
        candidate = raw_path.resolve()
        if candidate != root and not candidate.is_relative_to(root):
            raise PathSafetyError(
                f"Blocked absolute path '{relative_or_target}' outside workspace root '{root}'."
            )
        return candidate

    root = workspace_root.resolve()
    candidate = (root / raw_path).resolve()

    if candidate != root and not candidate.is_relative_to(root):
        raise PathSafetyError(
            f"Blocked unsafe path '{relative_or_target}' outside workspace root '{root}'."
        )

    probe = root
    for part in raw_path.parts:
        if part in ("", "."):
            continue
        if part == "..":
            probe = probe.parent
            if probe != root and not probe.is_relative_to(root):
                raise PathSafetyError(
                    f"Blocked traversal sequence in path '{relative_or_target}'."
                )
            continue
        probe = probe / part
        if probe.is_symlink():
            symlink_target = probe.resolve()
            if symlink_target != root and not symlink_target.is_relative_to(root):
                raise PathSafetyError(
                    f"Blocked symlink '{probe}' pointing outside workspace root."
                )

    return candidate


def evaluate_destructive_action(
    action: ActionType,
    params: dict[str, Any],
    workspace_root: Path,
) -> tuple[bool, str]:
    if action == ActionType.DELETE_FILE:
        target = params.get("path", "")
        return True, f"Deleting '{target}' is a destructive operation."

    if action == ActionType.WRITE_FILE:
        mode = str(params.get("mode", "create")).lower()
        target_str = str(params.get("path", ""))
        if mode == "overwrite":
            try:
                resolved = resolve_safe_path(workspace_root, target_str)
                if resolved.exists():
                    return True, f"Overwriting existing file '{target_str}' requires approval."
            except PathSafetyError:
                return False, ""

    if action == ActionType.CREATE_FILE and bool(params.get("overwrite", False)):
        target_str = str(params.get("path", ""))
        try:
            resolved = resolve_safe_path(workspace_root, target_str)
            if resolved.exists():
                return True, f"Overwriting existing file '{target_str}' requires approval."
        except PathSafetyError:
            return False, ""

    if action in (ActionType.MOVE_FILE, ActionType.COPY_FILE, ActionType.RENAME_FILE):
        if bool(params.get("overwrite", False)):
            return True, f"Overwriting destination in {action.value} requires approval."

    if os.environ.get("TASKPILOT_ALLOW_SHELL", "0") == "1":
        raise ActionValidationError("Shell execution is permanently disabled in TaskPilot.")

    return False, ""
