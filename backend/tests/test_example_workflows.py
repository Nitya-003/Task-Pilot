from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app


def test_workflow_1_student_manager_python_project_folders(
    isolated_environment: Path,
) -> None:
    workspace = isolated_environment
    instruction = (
        "Create a Python project named StudentManager with folders for src, tests and docs."
    )

    with TestClient(app) as client:
        plan_resp = client.post(
            "/api/tasks/plan",
            json={"instruction": instruction, "dry_run": False},
        )
        assert plan_resp.status_code == 201
        planned = plan_resp.json()
        task_id = planned["id"]
        assert len(planned["plan"]["steps"]) == 4
        assert planned["semantic_network"]["metrics"]["is_dag"] is True

        exec_resp = client.post(
            f"/api/tasks/{task_id}/execute",
            json={"dry_run": False},
        )
        assert exec_resp.status_code == 200
        executed = exec_resp.json()
        assert executed["status"] == "verified"
        assert executed["verification"]["passed"] is True

        assert (workspace / "StudentManager").is_dir()
        assert (workspace / "StudentManager" / "src").is_dir()
        assert (workspace / "StudentManager" / "tests").is_dir()
        assert (workspace / "StudentManager" / "docs").is_dir()


def test_workflow_2_reports_folder_and_generated_readme(
    isolated_environment: Path,
) -> None:
    workspace = isolated_environment
    instruction = (
        "Create a folder named Reports and generate a README.md file describing my project."
    )

    with TestClient(app) as client:
        plan_resp = client.post(
            "/api/tasks/plan",
            json={"instruction": instruction, "dry_run": False},
        )
        assert plan_resp.status_code == 201
        planned = plan_resp.json()
        task_id = planned["id"]
        actions = [step["action"] for step in planned["plan"]["steps"]]
        assert "create_folder" in actions
        assert "write_file" in actions

        exec_resp = client.post(
            f"/api/tasks/{task_id}/execute",
            json={"dry_run": False},
        )
        assert exec_resp.status_code == 200
        executed = exec_resp.json()
        assert executed["status"] == "verified"
        assert executed["verification"]["passed"] is True

        assert (workspace / "Reports").is_dir()
        readme_file = workspace / "README.md"
        assert readme_file.is_file()
        readme_content = readme_file.read_text(encoding="utf-8")
        assert "# Project Overview" in readme_content
        assert "my project" in readme_content.lower()


def test_workflow_3_organize_selected_documents_into_pdf_image_text(
    isolated_environment: Path,
) -> None:
    workspace = isolated_environment
    docs_dir = workspace / "Documents"
    docs_dir.mkdir(parents=True, exist_ok=True)

    pdf_file = docs_dir / "architecture.pdf"
    pdf_file.write_bytes(b"%PDF-1.7\n%sample")

    image_file = docs_dir / "diagram.png"
    image_file.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")

    text_file = docs_dir / "notes.txt"
    text_file.write_text("Selected project notes", encoding="utf-8")

    instruction = "Organize my selected documents into PDF, image and text folders."

    with TestClient(app) as client:
        plan_resp = client.post(
            "/api/tasks/plan",
            json={"instruction": instruction, "dry_run": False},
        )
        assert plan_resp.status_code == 201
        planned = plan_resp.json()
        task_id = planned["id"]

        exec_resp = client.post(
            f"/api/tasks/{task_id}/execute",
            json={"dry_run": False},
        )
        assert exec_resp.status_code == 200
        executed = exec_resp.json()
        assert executed["status"] == "verified"
        assert executed["verification"]["passed"] is True
        assert executed["files_affected"] == 3

        assert (docs_dir / "PDF" / "architecture.pdf").is_file()
        assert (docs_dir / "Image" / "diagram.png").is_file()
        assert (docs_dir / "Text" / "notes.txt").is_file()
        assert not pdf_file.exists()
        assert not image_file.exists()
        assert not text_file.exists()


def test_step_param_update_endpoint_persists_to_sqlite(
    isolated_environment: Path,
) -> None:
    workspace = isolated_environment
    with TestClient(app) as client:
        plan_resp = client.post(
            "/api/tasks/plan",
            json={"instruction": "Create folder Drafts", "dry_run": False},
        )
        assert plan_resp.status_code == 201
        task_id = plan_resp.json()["id"]

        patch_resp = client.patch(
            f"/api/tasks/{task_id}/steps/step_1",
            json={"params": {"path": "FinalReports"}},
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json()["plan"]["steps"][0]["params"]["path"] == "FinalReports"

        exec_resp = client.post(
            f"/api/tasks/{task_id}/execute",
            json={"dry_run": False},
        )
        assert exec_resp.status_code == 200
        assert exec_resp.json()["status"] == "verified"
        assert (workspace / "FinalReports").is_dir()
        assert not (workspace / "Drafts").exists()
