from pathlib import Path

from fastapi.testclient import TestClient

from app.ai.factory import HybridIntentParser
from app.ai.llm_adapter import LLMIntentAdapter
from app.main import app
from app.planner.dag_planner import DAGPlanner
from app.schemas.task import ActionType, ParsedTask


def test_multiclause_nlu_decomposition_semantic_network_and_execution(
    isolated_environment: Path,
) -> None:
    workspace = isolated_environment
    instruction = (
        "Create folder Briefs, write Briefs/summary.txt with content 'AI Ready', "
        "and read Briefs/summary.txt"
    )

    with TestClient(app) as client:
        plan_resp = client.post(
            "/api/tasks/plan",
            json={"instruction": instruction, "dry_run": False},
        )
        assert plan_resp.status_code == 201
        planned = plan_resp.json()
        task_id = planned["id"]

        analysis = planned["intent_analysis"]
        assert analysis is not None
        assert len(analysis["normalized_clauses"]) == 3
        assert "create_folder" in analysis["detected_actions"]
        assert "write_file" in analysis["detected_actions"]
        assert "read_file" in analysis["detected_actions"]
        assert any(e["value"] == "Briefs" for e in analysis["entities"])
        assert any(c["constraint_type"] == "workspace_confinement" for c in analysis["constraints"])

        network = planned["semantic_network"]
        assert network is not None
        assert network["metrics"]["is_dag"] is True
        assert network["metrics"]["node_count"] >= 7
        assert network["metrics"]["edge_count"] >= 7
        node_ids = {n["id"] for n in network["nodes"]}
        assert "intent_root" in node_ids
        assert "folder:Briefs/" in node_ids or "folder:Briefs" in node_ids
        assert "file:Briefs/summary.txt" in node_ids
        assert "constraint:workspace_root" in node_ids

        network_resp = client.get(f"/api/tasks/{task_id}/semantic-network")
        assert network_resp.status_code == 200
        assert network_resp.json()["task_run_id"] == task_id

        exec_resp = client.post(
            f"/api/tasks/{task_id}/execute",
            json={"dry_run": False},
        )
        assert exec_resp.status_code == 200
        executed = exec_resp.json()
        assert executed["status"] == "verified"
        assert (workspace / "Briefs" / "summary.txt").read_text(encoding="utf-8") == "AI Ready"


def test_intelligent_planner_infers_dependencies_for_unordered_tasks(
    isolated_environment: Path,
) -> None:
    planner = DAGPlanner()
    unordered_tasks = [
        ParsedTask(
            step_key="read_step",
            action=ActionType.READ_FILE,
            description="Read created file",
            params={"path": "Output/notes.txt"},
            depends_on=[],
        ),
        ParsedTask(
            step_key="write_step",
            action=ActionType.WRITE_FILE,
            description="Write notes",
            params={"path": "Output/notes.txt", "content": "ordered-by-dag", "mode": "create"},
            depends_on=[],
        ),
        ParsedTask(
            step_key="mkdir_step",
            action=ActionType.CREATE_FOLDER,
            description="Create Output folder",
            params={"path": "Output"},
            depends_on=[],
        ),
    ]

    plan = planner.build_plan("run-inferred", "Out of order steps", unordered_tasks)
    ordered_keys = [step.step_key for step in plan.steps]
    assert ordered_keys.index("mkdir_step") < ordered_keys.index("write_step")
    assert ordered_keys.index("write_step") < ordered_keys.index("read_step")


def test_llm_fallback_and_rejection_of_arbitrary_commands(
    isolated_environment: Path,
) -> None:
    adapter = LLMIntentAdapter(provider_name="openai", model="gpt-4o-mini", api_key="")
    hybrid = HybridIntentParser(llm_adapter=adapter)
    result = hybrid.parse(
        "Create folder SafeDocs",
        workspace_root=isolated_environment,
    )
    assert result.analysis is not None
    assert result.analysis.used_fallback is True
    assert len(result.tasks) == 1
    assert result.tasks[0].action == ActionType.CREATE_FOLDER

    with TestClient(app) as client:
        bad_payload = client.post(
            "/api/tasks/plan",
            json={
                "instruction": "Run shell command",
                "tasks": [
                    {
                        "step_key": "step_1",
                        "action": "run_shell",
                        "description": "Arbitrary shell",
                        "params": {"cmd": "rm -rf /"},
                    }
                ],
            },
        )
        assert bad_payload.status_code == 422


def test_failure_recovery_relocates_moved_source_and_completes(
    isolated_environment: Path,
) -> None:
    workspace = isolated_environment
    original_path = workspace / "q4_report.txt"
    original_path.write_text("Recovered content", encoding="utf-8")

    with TestClient(app) as client:
        plan_resp = client.post(
            "/api/tasks/plan",
            json={
                "instruction": "Read q4_report.txt",
                "dry_run": False,
                "tasks": [
                    {
                        "step_key": "step_1",
                        "action": "read_file",
                        "description": "Read q4_report.txt",
                        "params": {"path": "q4_report.txt"},
                    }
                ],
            },
        )
        assert plan_resp.status_code == 201
        task_id = plan_resp.json()["id"]

        archive_dir = workspace / "Archive"
        archive_dir.mkdir(parents=True, exist_ok=True)
        original_path.replace(archive_dir / "q4_report.txt")

        exec_resp = client.post(
            f"/api/tasks/{task_id}/execute",
            json={"dry_run": False, "enable_recovery": True},
        )
        assert exec_resp.status_code == 200
        executed = exec_resp.json()
        assert executed["status"] == "verified"
        assert len(executed["recovery_attempts"]) == 1
        assert executed["recovery_attempts"][0]["strategy"] == "relocated_missing_source"
        assert executed["recovery_attempts"][0]["recovered"] is True
        assert executed["step_results"][0]["details"]["content"] == "Recovered content"
