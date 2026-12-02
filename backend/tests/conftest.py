from pathlib import Path

import pytest

from app.core.config import settings
from app.db.database import configure_database, init_db


@pytest.fixture()
def isolated_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    workspace = tmp_path / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    db_file = tmp_path / "test_taskpilot.db"

    monkeypatch.setattr(settings, "workspace_root", workspace)
    monkeypatch.setattr(settings, "database_url", f"sqlite:///{db_file.as_posix()}")

    configure_database(settings.database_url)
    init_db()
    return workspace
