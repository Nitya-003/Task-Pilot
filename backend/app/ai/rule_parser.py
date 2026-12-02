import re
from pathlib import Path

from app.ai.base import IntentParser
from app.schemas.task import (
    ActionType,
    ExtractedEntity,
    IntentAnalysis,
    IntentParseResult,
    ParsedTask,
    TaskConstraint,
)

ACTION_VERB_PATTERN = (
    r"(?:create|make|mkdir|generate|write|append|overwrite|read|detect|identify|move|copy|rename|delete|remove|organize|sort|categorize|list|inspect)"
)


class RuleBasedIntentParser(IntentParser):
    provider_name = "rule_based"

    def parse(
        self,
        instruction: str,
        workspace_root: Path | None = None,
    ) -> IntentParseResult:
        cleaned_instruction = instruction.strip()
        clauses = self._split_into_clauses(cleaned_instruction)
        tasks: list[ParsedTask] = []
        warnings: list[str] = []

        if len(clauses) == 1 and self._contains_create_folder_and_move(clauses[0].lower()):
            tasks.extend(self._build_create_folder_and_move_tasks(clauses[0], clauses[0].lower()))
        else:
            for clause in clauses:
                lowered = clause.lower()
                if self._contains_project_with_subfolders(lowered):
                    clause_tasks = self._build_project_scaffold_tasks(clause)
                elif self._contains_create_folder_and_move(lowered):
                    clause_tasks = self._build_create_folder_and_move_tasks(clause, lowered)
                elif self._contains_organize_command(lowered):
                    clause_tasks = self._build_organize_tasks(clause, lowered, workspace_root)
                elif self._contains_write_or_create_file(lowered):
                    clause_tasks = self._build_file_creation_or_write_tasks(clause, lowered)
                elif self._contains_read_command(lowered):
                    clause_tasks = self._build_read_tasks(clause)
                elif self._contains_detect_type_command(lowered):
                    clause_tasks = self._build_detect_type_tasks(clause)
                elif self._contains_rename_command(lowered):
                    clause_tasks = self._build_rename_tasks(clause)
                elif self._contains_copy_command(lowered):
                    clause_tasks = self._build_copy_tasks(clause)
                elif self._contains_move_command(lowered):
                    clause_tasks = self._build_move_tasks(clause, lowered)
                elif self._contains_delete_command(lowered):
                    clause_tasks = self._build_delete_tasks(clause)
                elif self._contains_create_folder_only(lowered):
                    clause_tasks = self._build_create_folder_tasks(clause)
                else:
                    target_dir = self._extract_directory_token(clause) or "."
                    clause_tasks = [
                        ParsedTask(
                            step_key="step_1",
                            action=ActionType.LIST_DIR,
                            description=f"Inspect directory {target_dir}",
                            params={"path": target_dir},
                            depends_on=[],
                            expected_outcome=f"Listed contents of {target_dir}",
                        )
                    ]
                    warnings.append(
                        f"Clause '{clause}' did not match a mutation rule; defaulted to list_dir."
                    )

                self._append_renumbered_tasks(tasks, clause_tasks)

        analysis = self.analyze_intent(
            instruction=cleaned_instruction,
            clauses=clauses,
            tasks=tasks,
            provider=self.provider_name,
            used_fallback=False,
            warnings=warnings,
        )

        return IntentParseResult(
            instruction=cleaned_instruction,
            provider=self.provider_name,
            tasks=tasks,
            warnings=warnings,
            analysis=analysis,
        )

    def analyze_intent(
        self,
        instruction: str,
        clauses: list[str],
        tasks: list[ParsedTask],
        provider: str,
        used_fallback: bool,
        warnings: list[str],
    ) -> IntentAnalysis:
        detected_actions: list[ActionType] = []
        entities: list[ExtractedEntity] = []
        seen_entities: set[tuple[str, str]] = set()
        constraints: list[TaskConstraint] = [
            TaskConstraint(
                constraint_type="workspace_confinement",
                description="All paths must resolve strictly inside WORKSPACE_ROOT.",
                target="*",
            )
        ]

        for task in tasks:
            if task.action not in detected_actions:
                detected_actions.append(task.action)

            for key, entity_type in (
                (
                    "path",
                    "folder"
                    if task.action
                    in (ActionType.CREATE_FOLDER, ActionType.LIST_DIR, ActionType.ORGANIZE_BY_EXTENSION)
                    else "file",
                ),
                ("target_dir", "folder"),
                ("source_dir", "folder"),
                ("destination", "folder" if "source_dir" in task.params else "file"),
                ("source", "file"),
                ("target", "file"),
                ("pattern", "pattern"),
            ):
                if key in task.params and str(task.params[key]).strip():
                    val = str(task.params[key]).strip()
                    pair = (val, entity_type)
                    if pair not in seen_entities:
                        seen_entities.add(pair)
                        entities.append(ExtractedEntity(value=val, entity_type=entity_type))

            if task.requires_approval or task.action == ActionType.DELETE_FILE:
                constraints.append(
                    TaskConstraint(
                        constraint_type="requires_approval",
                        description=f"Explicit user approval required before {task.action.value}.",
                        target=str(task.params.get("path", task.step_key)),
                    )
                )

            if task.action in (
                ActionType.READ_FILE,
                ActionType.MOVE_FILE,
                ActionType.COPY_FILE,
                ActionType.RENAME_FILE,
            ):
                constraints.append(
                    TaskConstraint(
                        constraint_type="precondition",
                        description=f"Source must exist before {task.action.value}.",
                        target=str(
                            task.params.get("source")
                            or task.params.get("source_dir")
                            or task.params.get("path")
                            or ""
                        ),
                    )
                )

        confidence = 0.94 if not warnings else 0.72
        return IntentAnalysis(
            raw_instruction=instruction,
            normalized_clauses=clauses,
            detected_actions=detected_actions,
            entities=entities,
            constraints=constraints,
            provider=provider,
            used_fallback=used_fallback,
            confidence=confidence,
            warnings=warnings,
        )

    def _split_into_clauses(self, instruction: str) -> list[str]:
        protected = self._protect_quoted_segments(instruction)
        raw_parts = re.split(
            rf"\s*(?:;\s*|,\s*then\s+|\s+then\s+|,\s*and\s+(?={ACTION_VERB_PATTERN}\b)|,\s+(?={ACTION_VERB_PATTERN}\b)|\s+and\s+(?={ACTION_VERB_PATTERN}\b))\s*",
            protected[0],
            flags=re.IGNORECASE,
        )
        restored = [
            self._restore_quoted_segments(part.strip(), protected[1])
            for part in raw_parts
            if part.strip()
        ]
        if len(restored) == 2:
            first_low = restored[0].lower()
            second_low = restored[1].lower()
            if (
                ("create" in first_low or "make" in first_low)
                and ("folder" in first_low or "directory" in first_low)
                and "move" in second_low
                and "into it" in second_low
            ):
                return [instruction]
        return restored or [instruction]

    def _protect_quoted_segments(self, text: str) -> tuple[str, dict[str, str]]:
        mapping: dict[str, str] = {}

        def replace_match(match: re.Match[str]) -> str:
            token = f"__QUOTED_{len(mapping)}__"
            mapping[token] = match.group(0)
            return token

        replaced = re.sub(r"(['\"])(?:\\.|(?!\1).)*\1", replace_match, text)
        return replaced, mapping

    def _restore_quoted_segments(self, text: str, mapping: dict[str, str]) -> str:
        result = text
        for token, original in mapping.items():
            result = result.replace(token, original)
        return result

    def _append_renumbered_tasks(
        self,
        existing_tasks: list[ParsedTask],
        clause_tasks: list[ParsedTask],
    ) -> None:
        offset = len(existing_tasks)
        key_remap: dict[str, str] = {}
        for idx, task in enumerate(clause_tasks):
            new_key = f"step_{offset + idx + 1}"
            key_remap[task.step_key] = new_key

        for task in clause_tasks:
            remapped_deps = [key_remap.get(dep, dep) for dep in task.depends_on]
            existing_tasks.append(
                ParsedTask(
                    step_key=key_remap[task.step_key],
                    action=task.action,
                    description=task.description,
                    params=task.params,
                    depends_on=remapped_deps,
                    expected_outcome=task.expected_outcome,
                    requires_approval=task.requires_approval,
                )
            )

    def _contains_project_with_subfolders(self, lowered: str) -> bool:
        has_create = "create" in lowered or "make" in lowered or "setup" in lowered
        has_folders_list = "folders for" in lowered or "subfolders" in lowered or "directories for" in lowered
        return has_create and (has_folders_list or ("project" in lowered and "folder" in lowered))

    def _contains_create_folder_and_move(self, lowered: str) -> bool:
        has_create_folder = ("create" in lowered or "make" in lowered) and (
            "folder" in lowered or "directory" in lowered
        )
        return has_create_folder and "move" in lowered

    def _contains_organize_command(self, lowered: str) -> bool:
        return "organize" in lowered or "sort" in lowered or "categorize" in lowered

    def _contains_write_or_create_file(self, lowered: str) -> bool:
        has_write = (
            "write" in lowered
            or "append" in lowered
            or "save" in lowered
            or "overwrite" in lowered
            or "generate" in lowered
        )
        has_create_file = ("create" in lowered or "make" in lowered) and "file" in lowered
        return has_write or has_create_file

    def _contains_read_command(self, lowered: str) -> bool:
        return "read" in lowered or "open file" in lowered or "show content" in lowered

    def _contains_detect_type_command(self, lowered: str) -> bool:
        return "detect" in lowered or "file type" in lowered or "mime" in lowered or "identify" in lowered

    def _contains_rename_command(self, lowered: str) -> bool:
        return "rename" in lowered

    def _contains_copy_command(self, lowered: str) -> bool:
        return "copy" in lowered

    def _contains_move_command(self, lowered: str) -> bool:
        return "move" in lowered

    def _contains_delete_command(self, lowered: str) -> bool:
        return "delete" in lowered or "remove" in lowered

    def _contains_create_folder_only(self, lowered: str) -> bool:
        return ("create" in lowered or "make" in lowered or "mkdir" in lowered) and (
            "folder" in lowered or "directory" in lowered or "mkdir" in lowered
        )

    def _build_project_scaffold_tasks(self, instruction: str) -> list[ParsedTask]:
        project_match = re.search(
            r"(?:project|folder|directory)\s+(?:named|called)\s+['\"]?([A-Za-z0-9_.-]+)['\"]?",
            instruction,
            flags=re.IGNORECASE,
        )
        project_name = project_match.group(1) if project_match else "NewProject"

        subfolders_match = re.search(
            r"(?:folders|subfolders|directories)\s+(?:for|named|called)?\s*(.+?)(?:\.|$)",
            instruction,
            flags=re.IGNORECASE,
        )
        subfolders: list[str] = []
        if subfolders_match:
            raw_list = subfolders_match.group(1)
            parts = re.split(r"\s*(?:,|\band\b)\s*", raw_list, flags=re.IGNORECASE)
            for item in parts:
                cleaned = re.sub(r"[^A-Za-z0-9_.-]", "", item.strip())
                if cleaned and cleaned.lower() not in {"folders", "folder", "for", "with"}:
                    subfolders.append(cleaned)

        if not subfolders:
            subfolders = ["src", "tests", "docs"]

        tasks: list[ParsedTask] = [
            ParsedTask(
                step_key="step_1",
                action=ActionType.CREATE_FOLDER,
                description=f"Create project root folder {project_name}",
                params={"path": project_name},
                depends_on=[],
                expected_outcome=f"Project folder {project_name} exists",
            )
        ]

        for idx, subfolder in enumerate(subfolders, start=2):
            sub_path = f"{project_name}/{subfolder}"
            tasks.append(
                ParsedTask(
                    step_key=f"step_{idx}",
                    action=ActionType.CREATE_FOLDER,
                    description=f"Create subfolder {sub_path}",
                    params={"path": sub_path},
                    depends_on=["step_1"],
                    expected_outcome=f"Subfolder {sub_path} exists",
                )
            )
        return tasks

    def _build_create_folder_and_move_tasks(
        self,
        instruction: str,
        lowered: str,
    ) -> list[ParsedTask]:
        destination_folder = self._extract_folder_name(instruction) or "Reports"
        source_dir = self._extract_source_directory(instruction) or "Downloads"
        pattern = self._extract_extension_pattern(lowered)

        return [
            ParsedTask(
                step_key="step_1",
                action=ActionType.LIST_DIR,
                description=f"Inspect {source_dir} for {pattern} files",
                params={"path": source_dir, "pattern": pattern},
                depends_on=[],
                expected_outcome=f"Discovered matching {pattern} files in {source_dir}",
            ),
            ParsedTask(
                step_key="step_2",
                action=ActionType.CREATE_FOLDER,
                description=f"Create folder {destination_folder}",
                params={"path": destination_folder},
                depends_on=[],
                expected_outcome=f"Directory {destination_folder} exists",
            ),
            ParsedTask(
                step_key="step_3",
                action=ActionType.MOVE_FILE,
                description=f"Move {pattern} files from {source_dir} to {destination_folder}",
                params={
                    "source_dir": source_dir,
                    "pattern": pattern,
                    "destination": destination_folder,
                },
                depends_on=["step_1", "step_2"],
                expected_outcome=f"All {pattern} files moved into {destination_folder}",
            ),
        ]

    def _build_organize_tasks(
        self,
        instruction: str,
        lowered: str,
        workspace_root: Path | None = None,
    ) -> list[ParsedTask]:
        target_dir = "."
        for candidate in ("documents", "screenshots", "downloads", "archive"):
            if candidate in lowered:
                if workspace_root is None or (workspace_root / candidate.capitalize()).is_dir():
                    target_dir = candidate.capitalize()
                elif (workspace_root / candidate).is_dir():
                    target_dir = candidate
                break

        category_map: dict[str, str] = {}
        buckets_match = re.search(
            r"\binto\s+(.+?)\s+(?:folders?|directories?)",
            instruction,
            flags=re.IGNORECASE,
        )
        if buckets_match:
            raw_buckets = buckets_match.group(1)
            bucket_tokens = re.split(r"\s*(?:,|\band\b)\s*", raw_buckets, flags=re.IGNORECASE)
            for token in bucket_tokens:
                clean = token.strip().lower()
                if not clean:
                    continue
                if "pdf" in clean:
                    category_map["Documents"] = "PDF"
                    category_map["pdf"] = "PDF"
                elif "image" in clean or "img" in clean or "photo" in clean:
                    folder_label = "Image" if clean == "image" else "Images"
                    category_map["Images"] = folder_label
                    category_map["image"] = folder_label
                elif "text" in clean or "txt" in clean or "doc" in clean:
                    category_map["Text"] = "Text"
                    category_map["text"] = "Text"
                    category_map["txt"] = "Text"
                    category_map["md"] = "Text"
                elif "archive" in clean or "zip" in clean:
                    category_map["Archives"] = "Archives"
                elif "data" in clean:
                    category_map["Data"] = "Data"

        params: dict[str, object] = {"target_dir": target_dir}
        if category_map:
            params["category_map"] = category_map

        return [
            ParsedTask(
                step_key="step_1",
                action=ActionType.LIST_DIR,
                description=f"Scan files in {target_dir}",
                params={"path": target_dir},
                depends_on=[],
                expected_outcome=f"Inventory built for {target_dir}",
            ),
            ParsedTask(
                step_key="step_2",
                action=ActionType.ORGANIZE_BY_EXTENSION,
                description=f"Organize {target_dir} by detected file type and extension",
                params=params,
                depends_on=["step_1"],
                expected_outcome=f"Files in {target_dir} grouped into category subfolders",
            ),
        ]

    def _build_file_creation_or_write_tasks(
        self,
        instruction: str,
        lowered: str,
    ) -> list[ParsedTask]:
        file_path = self._extract_file_path(instruction) or "notes.txt"
        content_match = re.search(
            r"(?:with content|content|text|containing|write)\s+['\"]([^'\"]+)['\"]",
            instruction,
            flags=re.IGNORECASE,
        )
        content = content_match.group(1) if content_match else ""
        if not content and ("generate" in lowered or "describing" in lowered or file_path.lower().endswith("readme.md")):
            topic_match = re.search(
                r"(?:describing|about|for)\s+(.+?)(?:\.|$)",
                instruction,
                flags=re.IGNORECASE,
            )
            topic = topic_match.group(1).strip() if topic_match else "the project"
            content = (
                f"# Project Overview\n\n"
                f"This document provides an overview {('of ' + topic) if not topic.startswith('of ') else topic}.\n\n"
                f"## Structure\n"
                f"- Automated and verified by TaskPilot.\n"
            )

        parent_folder = str(Path(file_path).parent)
        tasks: list[ParsedTask] = []
        depends: list[str] = []

        if parent_folder not in ("", "."):
            tasks.append(
                ParsedTask(
                    step_key="step_1",
                    action=ActionType.CREATE_FOLDER,
                    description=f"Ensure parent folder {parent_folder} exists",
                    params={"path": parent_folder},
                    depends_on=[],
                    expected_outcome=f"Folder {parent_folder} exists",
                )
            )
            depends.append("step_1")

        next_key = f"step_{len(tasks) + 1}"
        if "append" in lowered:
            tasks.append(
                ParsedTask(
                    step_key=next_key,
                    action=ActionType.WRITE_FILE,
                    description=f"Append content to {file_path}",
                    params={"path": file_path, "content": content, "mode": "append"},
                    depends_on=depends,
                    expected_outcome=f"Content appended to {file_path}",
                )
            )
        elif "overwrite" in lowered:
            tasks.append(
                ParsedTask(
                    step_key=next_key,
                    action=ActionType.WRITE_FILE,
                    description=f"Overwrite content in {file_path}",
                    params={"path": file_path, "content": content, "mode": "overwrite"},
                    depends_on=depends,
                    expected_outcome=f"Content written to {file_path}",
                    requires_approval=True,
                )
            )
        elif content:
            tasks.append(
                ParsedTask(
                    step_key=next_key,
                    action=ActionType.WRITE_FILE,
                    description=f"Create and write content into {file_path}",
                    params={"path": file_path, "content": content, "mode": "create"},
                    depends_on=depends,
                    expected_outcome=f"File {file_path} created with content",
                )
            )
        else:
            tasks.append(
                ParsedTask(
                    step_key=next_key,
                    action=ActionType.CREATE_FILE,
                    description=f"Create file {file_path}",
                    params={"path": file_path, "content": ""},
                    depends_on=depends,
                    expected_outcome=f"File {file_path} created",
                )
            )
        return tasks

    def _build_read_tasks(self, instruction: str) -> list[ParsedTask]:
        file_path = self._extract_file_path(instruction) or "notes.txt"
        return [
            ParsedTask(
                step_key="step_1",
                action=ActionType.DETECT_FILE_TYPE,
                description=f"Detect file type for {file_path}",
                params={"path": file_path},
                depends_on=[],
                expected_outcome=f"File type identified for {file_path}",
            ),
            ParsedTask(
                step_key="step_2",
                action=ActionType.READ_FILE,
                description=f"Read contents of {file_path}",
                params={"path": file_path},
                depends_on=["step_1"],
                expected_outcome=f"Read contents from {file_path}",
            ),
        ]

    def _build_detect_type_tasks(self, instruction: str) -> list[ParsedTask]:
        file_path = self._extract_file_path(instruction) or "notes.txt"
        return [
            ParsedTask(
                step_key="step_1",
                action=ActionType.DETECT_FILE_TYPE,
                description=f"Detect file type and signature for {file_path}",
                params={"path": file_path},
                depends_on=[],
                expected_outcome=f"Detected MIME type and category for {file_path}",
            )
        ]

    def _build_rename_tasks(self, instruction: str) -> list[ParsedTask]:
        paths = self._extract_all_paths(instruction)
        source = paths[0] if len(paths) >= 1 else "source.txt"
        target = paths[1] if len(paths) >= 2 else "renamed.txt"
        return [
            ParsedTask(
                step_key="step_1",
                action=ActionType.RENAME_FILE,
                description=f"Rename {source} to {target}",
                params={"source": source, "target": target},
                depends_on=[],
                expected_outcome=f"{source} renamed to {target}",
            )
        ]

    def _build_copy_tasks(self, instruction: str) -> list[ParsedTask]:
        paths = self._extract_all_paths(instruction)
        source = paths[0] if len(paths) >= 1 else "source.txt"
        destination = paths[1] if len(paths) >= 2 else "copy_target.txt"
        return [
            ParsedTask(
                step_key="step_1",
                action=ActionType.COPY_FILE,
                description=f"Copy {source} to {destination}",
                params={"source": source, "destination": destination},
                depends_on=[],
                expected_outcome=f"Copied {source} to {destination}",
            )
        ]

    def _build_move_tasks(self, instruction: str, lowered: str) -> list[ParsedTask]:
        paths = self._extract_all_paths(instruction)
        if len(paths) >= 2 and "*" not in instruction and "all " not in lowered:
            return [
                ParsedTask(
                    step_key="step_1",
                    action=ActionType.MOVE_FILE,
                    description=f"Move {paths[0]} to {paths[1]}",
                    params={"source": paths[0], "destination": paths[1]},
                    depends_on=[],
                    expected_outcome=f"Moved {paths[0]} to {paths[1]}",
                )
            ]
        source_dir = self._extract_source_directory(instruction) or "Downloads"
        dest_match = re.search(
            r"\b(?:to|into)\s+['\"]?([A-Za-z0-9_./-]+)['\"]?",
            instruction,
            flags=re.IGNORECASE,
        )
        destination = dest_match.group(1) if dest_match else (paths[-1] if paths else "Archive")
        pattern = self._extract_extension_pattern(lowered)
        return [
            ParsedTask(
                step_key="step_1",
                action=ActionType.MOVE_FILE,
                description=f"Move {pattern} from {source_dir} to {destination}",
                params={"source_dir": source_dir, "pattern": pattern, "destination": destination},
                depends_on=[],
                expected_outcome=f"Moved {pattern} files to {destination}",
            )
        ]

    def _build_delete_tasks(self, instruction: str) -> list[ParsedTask]:
        file_path = self._extract_file_path(instruction) or "temp.txt"
        return [
            ParsedTask(
                step_key="step_1",
                action=ActionType.DELETE_FILE,
                description=f"Delete {file_path} (requires user approval)",
                params={"path": file_path},
                depends_on=[],
                expected_outcome=f"{file_path} deleted from workspace",
                requires_approval=True,
            )
        ]

    def _build_create_folder_tasks(self, instruction: str) -> list[ParsedTask]:
        folder_path = self._extract_folder_name(instruction) or "NewFolder"
        return [
            ParsedTask(
                step_key="step_1",
                action=ActionType.CREATE_FOLDER,
                description=f"Create folder {folder_path}",
                params={"path": folder_path},
                depends_on=[],
                expected_outcome=f"Directory {folder_path} exists",
            )
        ]

    def _extract_folder_name(self, instruction: str) -> str | None:
        named_match = re.search(
            r"(?:folder|directory)\s+(?:called|named)\s+['\"]?([A-Za-z0-9_./-]+)['\"]?",
            instruction,
            flags=re.IGNORECASE,
        )
        if named_match:
            return named_match.group(1)

        before_match = re.search(
            r"(?:create|make)\s+(?:a\s+|an\s+|the\s+)?['\"]?([A-Za-z0-9_./-]+)['\"]?\s+(?:folder|directory)",
            instruction,
            flags=re.IGNORECASE,
        )
        if before_match and before_match.group(1).lower() not in {"new", "empty"}:
            return before_match.group(1)

        after_match = re.search(
            r"(?:folder|directory|mkdir)\s+['\"]?([A-Za-z0-9_./-]+)['\"]?",
            instruction,
            flags=re.IGNORECASE,
        )
        stop_words = {"and", "in", "to", "into", "for", "with", "from", "called", "named"}
        if after_match and after_match.group(1).lower() not in stop_words:
            return after_match.group(1)
        return None

    def _extract_source_directory(self, instruction: str) -> str | None:
        match = re.search(r"\bfrom\s+['\"]?([A-Za-z0-9_./-]+)['\"]?", instruction, re.IGNORECASE)
        return match.group(1) if match else None

    def _extract_directory_token(self, instruction: str) -> str | None:
        match = re.search(
            r"\b(?:in|list|inspect)\s+['\"]?([A-Za-z0-9_./-]+)['\"]?",
            instruction,
            re.IGNORECASE,
        )
        return match.group(1) if match else None

    def _extract_extension_pattern(self, lowered: str) -> str:
        for ext in ("pdf", "png", "jpg", "jpeg", "txt", "md", "csv", "json", "zip", "py"):
            if ext in lowered:
                return f"*.{ext}"
        return "*"

    def _extract_file_path(self, instruction: str) -> str | None:
        matches = re.findall(
            r"['\"]?((?:\.\./|[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+\.[A-Za-z0-9]{1,8})['\"]?",
            instruction,
        )
        return matches[0] if matches else None

    def _extract_all_paths(self, instruction: str) -> list[str]:
        candidates = re.findall(
            r"['\"]?((?:\.\./|[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+(?:\.[A-Za-z0-9]{1,8})?)['\"]?",
            instruction,
        )
        skip = {
            "move", "copy", "rename", "from", "to", "into", "the", "a", "an",
            "file", "files", "folder", "directory", "all", "and", "then",
        }
        return [item for item in candidates if item.lower() not in skip]
