from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.executor.safety import (
    ActionValidationError,
    ApprovalRequiredError,
    PathSafetyError,
)
from app.schemas.task import (
    ActionLogEntry,
    ApproveTaskRequest,
    CreateAndExecuteTaskRequest,
    CreatePlanRequest,
    ExecutePlanRequest,
    SemanticNetwork,
    TaskRunResponse,
    TaskStatus,
    UpdateStepParamsRequest,
    UpdateTaskStatusRequest,
)
from app.services.task_service import (
    InvalidTaskStateError,
    TaskNotFoundError,
    TaskOrchestrationService,
)

router = APIRouter(prefix="/tasks", tags=["tasks"])


def build_task_service(db_session: Session = Depends(get_db)) -> TaskOrchestrationService:
    return TaskOrchestrationService(db_session=db_session)


@router.post("/plan", response_model=TaskRunResponse, status_code=status.HTTP_201_CREATED)
def create_plan(
    payload: CreatePlanRequest,
    service: TaskOrchestrationService = Depends(build_task_service),
) -> TaskRunResponse:
    try:
        return service.create_plan(payload)
    except (PathSafetyError, ActionValidationError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.post("", response_model=TaskRunResponse, status_code=status.HTTP_201_CREATED)
def submit_task(
    payload: CreateAndExecuteTaskRequest,
    service: TaskOrchestrationService = Depends(build_task_service),
) -> TaskRunResponse:
    try:
        created = service.create_plan(
            CreatePlanRequest(
                instruction=payload.instruction,
                dry_run=payload.dry_run,
                tasks=payload.tasks,
                ai_provider=payload.ai_provider,
            )
        )
        if payload.execute_immediately:
            return service.execute_task(
                created.id,
                ExecutePlanRequest(dry_run=payload.dry_run, approved=payload.approved),
            )
        return created
    except ApprovalRequiredError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except (PathSafetyError, ActionValidationError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.post("/{task_id}/approve", response_model=TaskRunResponse)
def approve_task(
    task_id: str,
    payload: ApproveTaskRequest,
    service: TaskOrchestrationService = Depends(build_task_service),
) -> TaskRunResponse:
    try:
        return service.approve_task(task_id=task_id, approved=payload.approved)
    except TaskNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except InvalidTaskStateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.post("/{task_id}/execute", response_model=TaskRunResponse)
def execute_plan(
    task_id: str,
    payload: ExecutePlanRequest,
    service: TaskOrchestrationService = Depends(build_task_service),
) -> TaskRunResponse:
    try:
        return service.execute_task(task_id=task_id, request=payload)
    except TaskNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ApprovalRequiredError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except InvalidTaskStateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except (PathSafetyError, ActionValidationError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.patch("/{task_id}/status", response_model=TaskRunResponse)
def update_task_status(
    task_id: str,
    payload: UpdateTaskStatusRequest,
    service: TaskOrchestrationService = Depends(build_task_service),
) -> TaskRunResponse:
    try:
        return service.update_status(task_id=task_id, new_status=payload.status)
    except TaskNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except InvalidTaskStateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.patch("/{task_id}/steps/{step_key}", response_model=TaskRunResponse)
def update_step_params(
    task_id: str,
    step_key: str,
    payload: UpdateStepParamsRequest,
    service: TaskOrchestrationService = Depends(build_task_service),
) -> TaskRunResponse:
    try:
        return service.update_step_params(
            task_id=task_id,
            step_key=step_key,
            params=payload.params,
        )
    except TaskNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except InvalidTaskStateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get("", response_model=list[TaskRunResponse])
def list_tasks(
    status_filter: TaskStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    service: TaskOrchestrationService = Depends(build_task_service),
) -> list[TaskRunResponse]:
    return service.list_tasks(status_filter=status_filter, limit=limit)


@router.get("/{task_id}", response_model=TaskRunResponse)
def get_task(
    task_id: str,
    service: TaskOrchestrationService = Depends(build_task_service),
) -> TaskRunResponse:
    try:
        return service.get_task(task_id)
    except TaskNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/{task_id}/semantic-network", response_model=SemanticNetwork)
def get_semantic_network(
    task_id: str,
    service: TaskOrchestrationService = Depends(build_task_service),
) -> SemanticNetwork:
    try:
        return service.get_semantic_network(task_id)
    except TaskNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/{task_id}/logs", response_model=list[ActionLogEntry])
def get_task_logs(
    task_id: str,
    service: TaskOrchestrationService = Depends(build_task_service),
) -> list[ActionLogEntry]:
    try:
        return service.get_task_logs(task_id)
    except TaskNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: str,
    service: TaskOrchestrationService = Depends(build_task_service),
) -> None:
    try:
        service.delete_task(task_id)
    except TaskNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
