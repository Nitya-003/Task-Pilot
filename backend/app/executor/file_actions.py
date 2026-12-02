import fnmatch
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.executor.base import ActionRegistry, BaseAction
from app.executor.file_type_detector import detect_file_type
from app.executor.safety import (
    ApprovalRequiredError,
    PathSafetyError,
    evaluate_destructive_action,
    resolve_safe_path,
)
from app.schemas.task import ActionType, StepResult


def current_timestamp() -> str:
    return datetime.now(UTC).strftime("%H:%M:%S.%f")[:-3]


def relative_to_root(path: Path, workspace_root: Path) -> str:
    root = workspace_root.resolve()
    resolved = path.resolve()
    if resolved == root:
        return "."
    return resolved.relative_to(root).as_posix()


class ListDirAction(BaseAction):
    action_type = ActionType.LIST_DIR

    def execute(
        self,
        step_key: str,
        params: dict[str, Any],
        workspace_root: Path,
        dry_run: bool = True,
        approved: bool = False,
    ) -> StepResult:
        target_dir = resolve_safe_path(workspace_root, str(params.get("path", ".")))
        if not target_dir.is_dir():
            return StepResult(
                step_key=step_key,
                action=self.action_type,
                success=False,
                dry_run=dry_run,
                timestamp=current_timestamp(),
                message=f"Directory '{params.get('path', '.')}' does not exist.",
            )

        pattern = str(params.get("pattern", "*"))
        entries: list[dict[str, Any]] = []
        for entry in sorted(target_dir.iterdir(), key=lambda item: (item.is_file(), item.name.lower())):
            if pattern != "*" and entry.is_file() and not fnmatch.fnmatch(entry.name, pattern):
                continue
            if entry.is_file():
                type_info = detect_file_type(entry)
                entries.append(
                    {
                        "name": entry.name,
                        "kind": "file",
                        "size_bytes": entry.stat().st_size,
                        "detected_format": type_info.detected_format,
                        "category": type_info.category,
                        "mime_type": type_info.mime_type,
                    }
                )
            else:
                entries.append({"name": entry.name, "kind": "folder"})

        return StepResult(
            step_key=step_key,
            action=self.action_type,
            success=True,
            dry_run=dry_run,
            timestamp=current_timestamp(),
            message=f"Listed {len(entries)} item(s) in '{relative_to_root(target_dir, workspace_root)}'.",
            details={"entries": entries, "count": len(entries)},
        )


class CreateFolderAction(BaseAction):
    action_type = ActionType.CREATE_FOLDER

    def execute(
        self,
        step_key: str,
        params: dict[str, Any],
        workspace_root: Path,
        dry_run: bool = True,
        approved: bool = False,
    ) -> StepResult:
        raw_path = str(params.get("path", ""))
        target_dir = resolve_safe_path(workspace_root, raw_path)
        rel_path = relative_to_root(target_dir, workspace_root)

        if dry_run:
            return StepResult(
                step_key=step_key,
                action=self.action_type,
                success=True,
                dry_run=True,
                timestamp=current_timestamp(),
                message=f"[Dry-Run] Would create folder '{rel_path}'.",
                details={"target": rel_path},
            )

        target_dir.mkdir(parents=True, exist_ok=True)
        return StepResult(
            step_key=step_key,
            action=self.action_type,
            success=True,
            dry_run=False,
            timestamp=current_timestamp(),
            message=f"Created folder '{rel_path}'.",
            details={"target": rel_path},
        )


class CreateFileAction(BaseAction):
    action_type = ActionType.CREATE_FILE

    def execute(
        self,
        step_key: str,
        params: dict[str, Any],
        workspace_root: Path,
        dry_run: bool = True,
        approved: bool = False,
    ) -> StepResult:
        raw_path = str(params.get("path", ""))
        content = str(params.get("content", ""))
        overwrite = bool(params.get("overwrite", False))
        target_file = resolve_safe_path(workspace_root, raw_path)
        rel_path = relative_to_root(target_file, workspace_root)

        encoded = content.encode("utf-8")
        if len(encoded) > settings.max_file_write_bytes:
            return StepResult(
                step_key=step_key,
                action=self.action_type,
                success=False,
                dry_run=dry_run,
                timestamp=current_timestamp(),
                message="Content exceeds max_file_write_bytes limit.",
            )

        if target_file.exists() and not overwrite:
            return StepResult(
                step_key=step_key,
                action=self.action_type,
                success=False,
                dry_run=dry_run,
                timestamp=current_timestamp(),
                message=f"File '{rel_path}' already exists.",
            )

        needs_approval, reason = evaluate_destructive_action(
            self.action_type, params, workspace_root
        )
        if needs_approval and not dry_run and not approved:
            raise ApprovalRequiredError(reason)

        if dry_run:
            return StepResult(
                step_key=step_key,
                action=self.action_type,
                success=True,
                dry_run=True,
                timestamp=current_timestamp(),
                message=f"[Dry-Run] Would create file '{rel_path}' ({len(encoded)} bytes).",
                details={"target": rel_path, "bytes": len(encoded)},
            )

        target_file.parent.mkdir(parents=True, exist_ok=True)
        target_file.write_text(content, encoding="utf-8")
        return StepResult(
            step_key=step_key,
            action=self.action_type,
            success=True,
            dry_run=False,
            timestamp=current_timestamp(),
            message=f"Created file '{rel_path}' ({len(encoded)} bytes).",
            details={"target": rel_path, "bytes": len(encoded)},
        )


class WriteFileAction(BaseAction):
    action_type = ActionType.WRITE_FILE

    def execute(
        self,
        step_key: str,
        params: dict[str, Any],
        workspace_root: Path,
        dry_run: bool = True,
        approved: bool = False,
    ) -> StepResult:
        raw_path = str(params.get("path", ""))
        content = str(params.get("content", ""))
        mode = str(params.get("mode", "create")).lower()
        target_file = resolve_safe_path(workspace_root, raw_path)
        rel_path = relative_to_root(target_file, workspace_root)

        encoded = content.encode("utf-8")
        if len(encoded) > settings.max_file_write_bytes:
            return StepResult(
                step_key=step_key,
                action=self.action_type,
                success=False,
                dry_run=dry_run,
                timestamp=current_timestamp(),
                message="Content exceeds max_file_write_bytes limit.",
            )

        needs_approval, reason = evaluate_destructive_action(
            self.action_type, params, workspace_root
        )
        if needs_approval and not dry_run and not approved:
            raise ApprovalRequiredError(reason)

        if mode == "create" and target_file.exists():
            return StepResult(
                step_key=step_key,
                action=self.action_type,
                success=False,
                dry_run=dry_run,
                timestamp=current_timestamp(),
                message=f"File '{rel_path}' already exists; use mode='overwrite' or 'append'.",
            )

        if dry_run:
            return StepResult(
                step_key=step_key,
                action=self.action_type,
                success=True,
                dry_run=True,
                timestamp=current_timestamp(),
                message=f"[Dry-Run] Would {mode} '{rel_path}' ({len(encoded)} bytes).",
                details={"target": rel_path, "mode": mode, "bytes": len(encoded)},
            )

        target_file.parent.mkdir(parents=True, exist_ok=True)
        if mode == "append" and target_file.exists():
            with target_file.open("a", encoding="utf-8") as handle:
                handle.write(content)
        else:
            target_file.write_text(content, encoding="utf-8")

        return StepResult(
            step_key=step_key,
            action=self.action_type,
            success=True,
            dry_run=False,
            timestamp=current_timestamp(),
            message=f"Wrote {len(encoded)} bytes to '{rel_path}' (mode={mode}).",
            details={
                "target": rel_path,
                "mode": mode,
                "bytes_written": len(encoded),
                "total_size_bytes": target_file.stat().st_size,
            },
        )


class ReadFileAction(BaseAction):
    action_type = ActionType.READ_FILE

    def execute(
        self,
        step_key: str,
        params: dict[str, Any],
        workspace_root: Path,
        dry_run: bool = True,
        approved: bool = False,
    ) -> StepResult:
        raw_path = str(params.get("path", ""))
        target_file = resolve_safe_path(workspace_root, raw_path)
        rel_path = relative_to_root(target_file, workspace_root)

        if not target_file.is_file():
            return StepResult(
                step_key=step_key,
                action=self.action_type,
                success=False,
                dry_run=dry_run,
                timestamp=current_timestamp(),
                message=f"File '{rel_path}' does not exist.",
            )

        size_bytes = target_file.stat().st_size
        if size_bytes > settings.max_file_read_bytes:
            return StepResult(
                step_key=step_key,
                action=self.action_type,
                success=False,
                dry_run=dry_run,
                timestamp=current_timestamp(),
                message=f"File '{rel_path}' exceeds max_file_read_bytes limit.",
            )

        type_info = detect_file_type(target_file)
        if not type_info.is_text:
            return StepResult(
                step_key=step_key,
                action=self.action_type,
                success=False,
                dry_run=dry_run,
                timestamp=current_timestamp(),
                message=f"File '{rel_path}' is binary ({type_info.detected_format}) and cannot be read as text.",
                details={"detected_format": type_info.detected_format},
            )

        content = target_file.read_text(encoding="utf-8")
        return StepResult(
            step_key=step_key,
            action=self.action_type,
            success=True,
            dry_run=dry_run,
            timestamp=current_timestamp(),
            message=f"Read {len(content)} characters from '{rel_path}'.",
            details={
                "target": rel_path,
                "content": content,
                "size_bytes": size_bytes,
                "detected_format": type_info.detected_format,
            },
        )


class DetectFileTypeAction(BaseAction):
    action_type = ActionType.DETECT_FILE_TYPE

    def execute(
        self,
        step_key: str,
        params: dict[str, Any],
        workspace_root: Path,
        dry_run: bool = True,
        approved: bool = False,
    ) -> StepResult:
        raw_path = str(params.get("path", ""))
        target_file = resolve_safe_path(workspace_root, raw_path)
        rel_path = relative_to_root(target_file, workspace_root)

        if not target_file.is_file():
            return StepResult(
                step_key=step_key,
                action=self.action_type,
                success=False,
                dry_run=dry_run,
                timestamp=current_timestamp(),
                message=f"File '{rel_path}' does not exist.",
            )

        info = detect_file_type(target_file)
        return StepResult(
            step_key=step_key,
            action=self.action_type,
            success=True,
            dry_run=dry_run,
            timestamp=current_timestamp(),
            message=f"Detected '{rel_path}' as {info.detected_format} ({info.mime_type}).",
            details={
                "target": rel_path,
                "extension": info.extension,
                "mime_type": info.mime_type,
                "detected_format": info.detected_format,
                "category": info.category,
                "is_text": info.is_text,
                "signature_matched": info.signature_matched,
                "extension_mismatch": info.extension_mismatch,
            },
        )


class MoveFileAction(BaseAction):
    action_type = ActionType.MOVE_FILE

    def execute(
        self,
        step_key: str,
        params: dict[str, Any],
        workspace_root: Path,
        dry_run: bool = True,
        approved: bool = False,
    ) -> StepResult:
        overwrite = bool(params.get("overwrite", False))
        needs_approval, reason = evaluate_destructive_action(
            self.action_type, params, workspace_root
        )
        if needs_approval and not dry_run and not approved:
            raise ApprovalRequiredError(reason)

        dest_path = resolve_safe_path(workspace_root, str(params.get("destination", "")))
        rel_dest = relative_to_root(dest_path, workspace_root)

        if "source_dir" in params:
            source_dir = resolve_safe_path(workspace_root, str(params["source_dir"]))
            pattern = str(params.get("pattern", "*"))
            if not source_dir.is_dir():
                return StepResult(
                    step_key=step_key,
                    action=self.action_type,
                    success=False,
                    dry_run=dry_run,
                    timestamp=current_timestamp(),
                    message=f"Source directory '{params['source_dir']}' does not exist.",
                )

            matching_files = [
                entry
                for entry in sorted(source_dir.iterdir())
                if entry.is_file() and fnmatch.fnmatch(entry.name, pattern)
            ]

            if dry_run:
                return StepResult(
                    step_key=step_key,
                    action=self.action_type,
                    success=True,
                    dry_run=True,
                    timestamp=current_timestamp(),
                    message=f"[Dry-Run] Would move {len(matching_files)} file(s) matching '{pattern}' to '{rel_dest}'.",
                    details={"matched_files": [f.name for f in matching_files], "destination": rel_dest},
                )

            dest_path.mkdir(parents=True, exist_ok=True)
            moved_names: list[str] = []
            for file_item in matching_files:
                target_file = resolve_safe_path(workspace_root, f"{rel_dest}/{file_item.name}")
                if target_file.exists() and not overwrite:
                    continue
                shutil.move(str(file_item), str(target_file))
                moved_names.append(file_item.name)

            return StepResult(
                step_key=step_key,
                action=self.action_type,
                success=True,
                dry_run=False,
                timestamp=current_timestamp(),
                message=f"Moved {len(moved_names)} file(s) into '{rel_dest}'.",
                details={"moved_files": moved_names, "destination": rel_dest, "files_affected": len(moved_names)},
            )

        source_path = resolve_safe_path(workspace_root, str(params.get("source", "")))
        rel_source = relative_to_root(source_path, workspace_root)
        if not source_path.exists():
            return StepResult(
                step_key=step_key,
                action=self.action_type,
                success=False,
                dry_run=dry_run,
                timestamp=current_timestamp(),
                message=f"Source '{rel_source}' does not exist.",
            )

        final_dest = dest_path / source_path.name if dest_path.is_dir() else dest_path
        final_rel_dest = relative_to_root(final_dest, workspace_root)

        if final_dest.exists() and not overwrite:
            return StepResult(
                step_key=step_key,
                action=self.action_type,
                success=False,
                dry_run=dry_run,
                timestamp=current_timestamp(),
                message=f"Destination '{final_rel_dest}' already exists.",
            )

        if dry_run:
            return StepResult(
                step_key=step_key,
                action=self.action_type,
                success=True,
                dry_run=True,
                timestamp=current_timestamp(),
                message=f"[Dry-Run] Would move '{rel_source}' to '{final_rel_dest}'.",
                details={"source": rel_source, "destination": final_rel_dest},
            )

        final_dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(source_path), str(final_dest))
        return StepResult(
            step_key=step_key,
            action=self.action_type,
            success=True,
            dry_run=False,
            timestamp=current_timestamp(),
            message=f"Moved '{rel_source}' to '{final_rel_dest}'.",
            details={"source": rel_source, "destination": final_rel_dest, "files_affected": 1},
        )


class CopyFileAction(BaseAction):
    action_type = ActionType.COPY_FILE

    def execute(
        self,
        step_key: str,
        params: dict[str, Any],
        workspace_root: Path,
        dry_run: bool = True,
        approved: bool = False,
    ) -> StepResult:
        overwrite = bool(params.get("overwrite", False))
        needs_approval, reason = evaluate_destructive_action(
            self.action_type, params, workspace_root
        )
        if needs_approval and not dry_run and not approved:
            raise ApprovalRequiredError(reason)

        source_path = resolve_safe_path(workspace_root, str(params.get("source", "")))
        dest_path = resolve_safe_path(workspace_root, str(params.get("destination", "")))
        rel_source = relative_to_root(source_path, workspace_root)

        if not source_path.is_file():
            return StepResult(
                step_key=step_key,
                action=self.action_type,
                success=False,
                dry_run=dry_run,
                timestamp=current_timestamp(),
                message=f"Source file '{rel_source}' does not exist.",
            )

        final_dest = dest_path / source_path.name if dest_path.is_dir() else dest_path
        rel_dest = relative_to_root(final_dest, workspace_root)
        if final_dest.exists() and not overwrite:
            return StepResult(
                step_key=step_key,
                action=self.action_type,
                success=False,
                dry_run=dry_run,
                timestamp=current_timestamp(),
                message=f"Destination '{rel_dest}' already exists.",
            )

        if dry_run:
            return StepResult(
                step_key=step_key,
                action=self.action_type,
                success=True,
                dry_run=True,
                timestamp=current_timestamp(),
                message=f"[Dry-Run] Would copy '{rel_source}' to '{rel_dest}'.",
                details={"source": rel_source, "destination": rel_dest},
            )

        final_dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(source_path), str(final_dest))
        return StepResult(
            step_key=step_key,
            action=self.action_type,
            success=True,
            dry_run=False,
            timestamp=current_timestamp(),
            message=f"Copied '{rel_source}' to '{rel_dest}'.",
            details={
                "source": rel_source,
                "destination": rel_dest,
                "size_bytes": final_dest.stat().st_size,
                "files_affected": 1,
            },
        )


class RenameFileAction(BaseAction):
    action_type = ActionType.RENAME_FILE

    def execute(
        self,
        step_key: str,
        params: dict[str, Any],
        workspace_root: Path,
        dry_run: bool = True,
        approved: bool = False,
    ) -> StepResult:
        overwrite = bool(params.get("overwrite", False))
        needs_approval, reason = evaluate_destructive_action(
            self.action_type, params, workspace_root
        )
        if needs_approval and not dry_run and not approved:
            raise ApprovalRequiredError(reason)

        source_path = resolve_safe_path(workspace_root, str(params.get("source", "")))
        target_path = resolve_safe_path(workspace_root, str(params.get("target", "")))
        rel_source = relative_to_root(source_path, workspace_root)
        rel_target = relative_to_root(target_path, workspace_root)

        if not source_path.exists():
            return StepResult(
                step_key=step_key,
                action=self.action_type,
                success=False,
                dry_run=dry_run,
                timestamp=current_timestamp(),
                message=f"Source '{rel_source}' does not exist.",
            )

        if target_path.exists() and not overwrite:
            return StepResult(
                step_key=step_key,
                action=self.action_type,
                success=False,
                dry_run=dry_run,
                timestamp=current_timestamp(),
                message=f"Target '{rel_target}' already exists.",
            )

        if dry_run:
            return StepResult(
                step_key=step_key,
                action=self.action_type,
                success=True,
                dry_run=True,
                timestamp=current_timestamp(),
                message=f"[Dry-Run] Would rename '{rel_source}' to '{rel_target}'.",
                details={"source": rel_source, "target": rel_target},
            )

        target_path.parent.mkdir(parents=True, exist_ok=True)
        source_path.replace(target_path)
        return StepResult(
            step_key=step_key,
            action=self.action_type,
            success=True,
            dry_run=False,
            timestamp=current_timestamp(),
            message=f"Renamed '{rel_source}' to '{rel_target}'.",
            details={"source": rel_source, "target": rel_target, "files_affected": 1},
        )


class DeleteFileAction(BaseAction):
    action_type = ActionType.DELETE_FILE

    def execute(
        self,
        step_key: str,
        params: dict[str, Any],
        workspace_root: Path,
        dry_run: bool = True,
        approved: bool = False,
    ) -> StepResult:
        raw_path = str(params.get("path", ""))
        target = resolve_safe_path(workspace_root, raw_path)
        rel_path = relative_to_root(target, workspace_root)

        if target == workspace_root.resolve():
            raise PathSafetyError("Deleting workspace root is forbidden.")

        if not dry_run and not approved:
            raise ApprovalRequiredError(
                f"Deleting '{rel_path}' requires explicit user approval."
            )

        if not target.exists():
            return StepResult(
                step_key=step_key,
                action=self.action_type,
                success=False,
                dry_run=dry_run,
                timestamp=current_timestamp(),
                message=f"Target '{rel_path}' does not exist.",
            )

        if dry_run:
            return StepResult(
                step_key=step_key,
                action=self.action_type,
                success=True,
                dry_run=True,
                timestamp=current_timestamp(),
                message=f"[Dry-Run] Would delete '{rel_path}' (requires approval in live mode).",
                details={"target": rel_path},
            )

        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink()

        return StepResult(
            step_key=step_key,
            action=self.action_type,
            success=True,
            dry_run=False,
            timestamp=current_timestamp(),
            message=f"Deleted '{rel_path}' from workspace.",
            details={"target": rel_path, "files_affected": 1},
        )


class OrganizeByExtensionAction(BaseAction):
    action_type = ActionType.ORGANIZE_BY_EXTENSION

    def execute(
        self,
        step_key: str,
        params: dict[str, Any],
        workspace_root: Path,
        dry_run: bool = True,
        approved: bool = False,
    ) -> StepResult:
        target_dir = resolve_safe_path(workspace_root, str(params.get("target_dir", ".")))
        rel_dir = relative_to_root(target_dir, workspace_root)
        custom_map = params.get("category_map") or {}

        if not target_dir.is_dir():
            return StepResult(
                step_key=step_key,
                action=self.action_type,
                success=False,
                dry_run=dry_run,
                timestamp=current_timestamp(),
                message=f"Target directory '{rel_dir}' does not exist.",
            )

        planned_moves: list[dict[str, str]] = []
        for entry in sorted(target_dir.iterdir()):
            if not entry.is_file():
                continue
            type_info = detect_file_type(entry)
            category_folder = self._resolve_category_folder(type_info, custom_map)
            planned_moves.append(
                {
                    "file": entry.name,
                    "category": category_folder,
                    "detected_format": type_info.detected_format,
                }
            )

        if dry_run:
            return StepResult(
                step_key=step_key,
                action=self.action_type,
                success=True,
                dry_run=True,
                timestamp=current_timestamp(),
                message=f"[Dry-Run] Would organize {len(planned_moves)} file(s) in '{rel_dir}'.",
                details={"target_dir": rel_dir, "planned_moves": planned_moves},
            )

        moved_by_category: dict[str, list[str]] = {}
        for move in planned_moves:
            source_file = target_dir / move["file"]
            category_dir = resolve_safe_path(
                workspace_root,
                f"{rel_dir}/{move['category']}" if rel_dir != "." else move["category"],
            )
            category_dir.mkdir(parents=True, exist_ok=True)
            destination_file = category_dir / move["file"]
            if destination_file.exists():
                continue
            shutil.move(str(source_file), str(destination_file))
            moved_by_category.setdefault(move["category"], []).append(move["file"])

        total_moved = sum(len(names) for names in moved_by_category.values())
        return StepResult(
            step_key=step_key,
            action=self.action_type,
            success=True,
            dry_run=False,
            timestamp=current_timestamp(),
            message=f"Organized {total_moved} file(s) in '{rel_dir}' into {len(moved_by_category)} categories.",
            details={
                "target_dir": rel_dir,
                "categories": moved_by_category,
                "files_affected": total_moved,
            },
        )

    def _resolve_category_folder(
        self,
        type_info,
        custom_map: dict[str, str],
    ) -> str:
        ext = type_info.extension.lower()
        if ext and ext in custom_map:
            return str(custom_map[ext])
        if type_info.is_text and "Text" in custom_map and type_info.detected_format != "PDF Document":
            return str(custom_map["Text"])
        if type_info.category in custom_map:
            return str(custom_map[type_info.category])
        return type_info.category


def build_default_registry() -> ActionRegistry:
    registry = ActionRegistry()
    registry.register(ListDirAction())
    registry.register(CreateFolderAction())
    registry.register(CreateFileAction())
    registry.register(WriteFileAction())
    registry.register(ReadFileAction())
    registry.register(DetectFileTypeAction())
    registry.register(MoveFileAction())
    registry.register(CopyFileAction())
    registry.register(RenameFileAction())
    registry.register(DeleteFileAction())
    registry.register(OrganizeByExtensionAction())
    return registry
