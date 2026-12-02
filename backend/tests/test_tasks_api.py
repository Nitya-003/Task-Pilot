from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app


def test_task_lifecycle_plan_execute_logs_history_and_workspace_tree(
    isolated_environment: Path,
) -> None:
    workspace = isolated_environment
    downloads = workspace / "Downloads"
    downloads.mkdir(parents=True, exist_ok=True)
    pdf_one = downloads / "paper_one.pdf"
    pdf_one.write_bytes(b"%PDF-1.5\ncontent-one")
    txt_note = downloads / "readme.txt"
    txt_note.write_text("keep in downloads", encoding="utf-8")

    with TestClient(app) as client:
        plan_resp = client.post(
            "/api/tasks/plan",
            json={
                "instruction": "Create a Reports folder and move all PDF files from Downloads into it",
                "dry_run": False,
            },
        )
        assert plan_resp.status_code == 201
        planned = plan_resp.json()
        task_id = planned["id"]
        assert planned["status"] == "planned"
        assert len(planned["plan"]["steps"]) == 3

        exec_resp = client.post(
            f"/api/tasks/{task_id}/execute",
            json={"dry_run": False},
        )
        assert exec_resp.status_code == 200
        executed = exec_resp.json()
        assert executed["status"] == "verified"
        assert executed["verification"]["passed"] is True
        assert executed["files_affected"] == 1
        assert (workspace / "Reports" / "paper_one.pdf").is_file()
        assert not pdf_one.exists()
        assert txt_note.is_file()

        logs_resp = client.get(f"/api/tasks/{task_id}/logs")
        assert logs_resp.status_code == 200
        logs = logs_resp.json()
        assert len(logs) >= 4

        history_resp = client.get("/api/tasks")
        assert history_resp.status_code == 200
        history = history_resp.json()
        assert any(item["id"] == task_id and item["status"] == "verified" for item in history)

        tree_resp = client.get("/api/workspace/tree")
        assert tree_resp.status_code == 200
        tree = tree_resp.json()
        folder_names = [node["name"] for node in tree]
        assert "Reports" in folder_names
        assert "Downloads" in folder_names


def test_destructive_task_requires_approval_before_execution(
    isolated_environment: Path,
) -> None:
    workspace = isolated_environment
    target = workspace / "obsolete.txt"
    target.write_text("delete me", encoding="utf-8")

    with TestClient(app) as client:
        plan_resp = client.post(
            "/api/tasks/plan",
            json={
                "instruction": "Delete obsolete.txt",
                "dry_run": False,
            },
        )
        assert plan_resp.status_code == 201
        planned = plan_resp.json()
        task_id = planned["id"]
        assert planned["status"] == "awaiting_approval"
        assert planned["requires_approval"] is True

        blocked_exec = client.post(
            f"/api/tasks/{task_id}/execute",
            json={"dry_run": False, "approved": False},
        )
        assert blocked_exec.status_code == 409
        assert target.is_file()

        approve_resp = client.post(
            f"/api/tasks/{task_id}/approve",
            json={"approved": True, "note": "Confirmed by user"},
        )
        assert approve_resp.status_code == 200
        assert approve_resp.json()["approved"] is True
        assert approve_resp.json()["status"] == "planned"

        exec_resp = client.post(
            f"/api/tasks/{task_id}/execute",
            json={"dry_run": False},
        )
        assert exec_resp.status_code == 200
        assert exec_resp.json()["status"] == "verified"
        assert not target.exists()


def test_write_file_create_and_read_via_api_and_cancel_status(
    isolated_environment: Path,
) -> None:
    workspace = isolated_environment

    with TestClient(app) as client:
        create_resp = client.post(
            "/api/tasks",
            json={
                "instruction": "Create file summary.txt with content 'Hello TaskPilot'",
                "dry_run": False,
                "execute_immediately": True,
            },
        )
        assert create_resp.status_code == 201
        created = create_resp.json()
        assert created["status"] == "verified"
        assert (workspace / "summary.txt").read_text(encoding="utf-8") == "Hello TaskPilot"

        cancel_plan = client.post(
            "/api/tasks/plan",
            json={"instruction": "Create folder Temp", "dry_run": True},
        )
        assert cancel_plan.status_code == 201
        cancel_id = cancel_plan.json()["id"]

        patch_resp = client.patch(
            f"/api/tasks/{cancel_id}/status",
            json={"status": "cancelled"},
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json()["status"] == "cancelled"

        del_resp = client.delete(f"/api/tasks/{cancel_id}")
        assert del_resp.status_code == 204
        assert client.get(f"/api/tasks/{cancel_id}").status_code == 404


def test_traversal_instruction_rejected_with_400(isolated_environment: Path) -> None:
    with TestClient(app) as client:
        resp = client.post(
            "/api/tasks/plan",
            json={
                "instruction": "Delete ../outside_secret.txt",
                "dry_run": False,
            },
        )
        assert resp.status_code == 400
