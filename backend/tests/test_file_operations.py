from pathlib import Path

import pytest

from app.executor.file_type_detector import detect_file_type
from app.executor.runner import ExecutionRunner
from app.executor.safety import (
    ActionValidationError,
    ApprovalRequiredError,
    PathSafetyError,
    resolve_safe_path,
)
from app.planner.dag_planner import CyclicDependencyError, DAGPlanner
from app.schemas.task import ActionType, ParsedTask
from app.verifier.verifier import TaskVerifier


def test_create_write_append_and_read_real_file(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    planner = DAGPlanner()
    runner = ExecutionRunner()
    verifier = TaskVerifier()

    tasks = [
        ParsedTask(
            step_key="step_1",
            action=ActionType.CREATE_FOLDER,
            description="Create notes folder",
            params={"path": "notes"},
            depends_on=[],
        ),
        ParsedTask(
            step_key="step_2",
            action=ActionType.WRITE_FILE,
            description="Write initial text",
            params={"path": "notes/log.txt", "content": "line 1\n", "mode": "create"},
            depends_on=["step_1"],
        ),
        ParsedTask(
            step_key="step_3",
            action=ActionType.WRITE_FILE,
            description="Append second line",
            params={"path": "notes/log.txt", "content": "line 2", "mode": "append"},
            depends_on=["step_2"],
        ),
        ParsedTask(
            step_key="step_4",
            action=ActionType.READ_FILE,
            description="Read full file",
            params={"path": "notes/log.txt"},
            depends_on=["step_3"],
        ),
    ]

    plan = planner.build_plan("run-file-io", "Create and read notes", tasks)
    results = runner.run(plan, workspace_root=workspace, dry_run=False, approved=False)
    report = verifier.verify(plan, results, workspace_root=workspace, dry_run=False)

    created_file = workspace / "notes" / "log.txt"
    assert created_file.is_file()
    assert created_file.read_text(encoding="utf-8") == "line 1\nline 2"
    assert results[3].details["content"] == "line 1\nline 2"
    assert report.passed is True


def test_file_type_detection_and_extension_organization(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    downloads = workspace / "Downloads"
    downloads.mkdir(parents=True)

    pdf_file = downloads / "spec.pdf"
    pdf_file.write_bytes(b"%PDF-1.7\n%mock-header")

    png_file = downloads / "diagram.png"
    png_file.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")

    json_file = downloads / "config.json"
    json_file.write_text('{"agent": "TaskPilot"}', encoding="utf-8")

    disguised_file = downloads / "masked.txt"
    disguised_file.write_bytes(b"%PDF-1.4\nmasked-pdf")

    disguised_info = detect_file_type(disguised_file)
    assert disguised_info.detected_format == "PDF Document"
    assert disguised_info.extension_mismatch is True
    assert disguised_info.category == "Documents"

    json_info = detect_file_type(json_file)
    assert json_info.detected_format == "JSON Data"
    assert json_info.category == "Data"

    planner = DAGPlanner()
    runner = ExecutionRunner()
    verifier = TaskVerifier()
    plan = planner.build_plan(
        "run-org",
        "Organize Downloads",
        [
            ParsedTask(
                step_key="step_1",
                action=ActionType.ORGANIZE_BY_EXTENSION,
                description="Organize Downloads",
                params={"target_dir": "Downloads"},
            )
        ],
    )
    results = runner.run(plan, workspace_root=workspace, dry_run=False)
    report = verifier.verify(plan, results, workspace_root=workspace, dry_run=False)

    assert report.passed is True
    assert (downloads / "Documents" / "spec.pdf").is_file()
    assert (downloads / "Documents" / "masked.txt").is_file()
    assert (downloads / "Images" / "diagram.png").is_file()
    assert (downloads / "Data" / "config.json").is_file()
    assert not pdf_file.exists()


def test_move_copy_rename_and_delete_with_approval(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    source = workspace / "draft.txt"
    source.write_text("hello world", encoding="utf-8")

    planner = DAGPlanner()
    runner = ExecutionRunner()
    verifier = TaskVerifier()

    copy_rename_plan = planner.build_plan(
        "run-copy-rename",
        "Copy and rename",
        [
            ParsedTask(
                step_key="step_1",
                action=ActionType.COPY_FILE,
                description="Copy draft",
                params={"source": "draft.txt", "destination": "backup.txt"},
            ),
            ParsedTask(
                step_key="step_2",
                action=ActionType.RENAME_FILE,
                description="Rename draft to final",
                params={"source": "draft.txt", "target": "final.txt"},
                depends_on=["step_1"],
            ),
        ],
    )
    results = runner.run(copy_rename_plan, workspace_root=workspace, dry_run=False)
    report = verifier.verify(copy_rename_plan, results, workspace_root=workspace, dry_run=False)
    assert report.passed is True
    assert (workspace / "backup.txt").read_text(encoding="utf-8") == "hello world"
    assert (workspace / "final.txt").is_file()
    assert not source.exists()

    delete_plan = planner.build_plan(
        "run-delete",
        "Delete backup.txt",
        [
            ParsedTask(
                step_key="step_1",
                action=ActionType.DELETE_FILE,
                description="Delete backup",
                params={"path": "backup.txt"},
                requires_approval=True,
            )
        ],
    )

    with pytest.raises(ApprovalRequiredError):
        runner.run(delete_plan, workspace_root=workspace, dry_run=False, approved=False)
    assert (workspace / "backup.txt").is_file()

    del_results = runner.run(delete_plan, workspace_root=workspace, dry_run=False, approved=True)
    del_report = verifier.verify(delete_plan, del_results, workspace_root=workspace, dry_run=False)
    assert del_report.passed is True
    assert not (workspace / "backup.txt").exists()


def test_path_traversal_and_cycle_rejection(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()

    with pytest.raises(PathSafetyError):
        resolve_safe_path(workspace, "../secret.txt")

    with pytest.raises(PathSafetyError):
        resolve_safe_path(workspace, "C:\\Windows\\System32\\drivers\\etc\\hosts")

    with pytest.raises(PathSafetyError):
        resolve_safe_path(workspace, "sub/\x00bad.txt")

    planner = DAGPlanner()
    with pytest.raises(CyclicDependencyError):
        planner.build_plan(
            "run-cycle",
            "Cyclic plan",
            [
                ParsedTask(
                    step_key="a",
                    action=ActionType.CREATE_FOLDER,
                    description="A",
                    params={"path": "a"},
                    depends_on=["b"],
                ),
                ParsedTask(
                    step_key="b",
                    action=ActionType.CREATE_FOLDER,
                    description="B",
                    params={"path": "b"},
                    depends_on=["a"],
                ),
            ],
        )

    runner = ExecutionRunner()
    bad_plan = planner.build_plan(
        "run-missing",
        "Read missing file",
        [
            ParsedTask(
                step_key="step_1",
                action=ActionType.READ_FILE,
                description="Missing",
                params={"path": "does_not_exist.txt"},
            )
        ],
    )
    with pytest.raises(ActionValidationError):
        runner.run(bad_plan, workspace_root=workspace, dry_run=False)
