from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, status

from app.core.config import settings
from app.executor.file_type_detector import detect_file_type
from app.executor.safety import PathSafetyError, resolve_safe_path
from app.schemas.task import WorkspaceNodeResponse

router = APIRouter(prefix="/workspace", tags=["workspace"])


def format_size_label(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes / (1024 * 1024):.1f} MB"


def build_workspace_tree(
    directory: Path,
    workspace_root: Path,
    depth: int = 0,
    max_depth: int = 3,
) -> list[WorkspaceNodeResponse]:
    if depth > max_depth or not directory.is_dir():
        return []

    nodes: list[WorkspaceNodeResponse] = []
    entries = sorted(directory.iterdir(), key=lambda item: (item.is_file(), item.name.lower()))
    for entry in entries:
        rel_path = entry.resolve().relative_to(workspace_root.resolve()).as_posix()
        if entry.is_dir():
            nodes.append(
                WorkspaceNodeResponse(
                    id=f"ws-{rel_path}",
                    name=entry.name,
                    path=rel_path,
                    kind="folder",
                    children=build_workspace_tree(
                        entry,
                        workspace_root,
                        depth=depth + 1,
                        max_depth=max_depth,
                    ),
                )
            )
        elif entry.is_file():
            size_bytes = entry.stat().st_size
            info = detect_file_type(entry)
            nodes.append(
                WorkspaceNodeResponse(
                    id=f"ws-{rel_path}",
                    name=entry.name,
                    path=rel_path,
                    kind="file",
                    size_bytes=size_bytes,
                    size_label=format_size_label(size_bytes),
                    extension=info.extension,
                    detected_type=info.detected_format,
                    category=info.category,
                )
            )
    return nodes


@router.get("/tree", response_model=list[WorkspaceNodeResponse])
def get_workspace_tree(
    subpath: str = Query(default="."),
) -> list[WorkspaceNodeResponse]:
    workspace_root = settings.workspace_root.resolve()
    workspace_root.mkdir(parents=True, exist_ok=True)
    try:
        target = resolve_safe_path(workspace_root, subpath)
    except PathSafetyError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if not target.is_dir():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Directory '{subpath}' does not exist in workspace.",
        )
    return build_workspace_tree(target, workspace_root)
