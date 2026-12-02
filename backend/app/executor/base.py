from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from app.schemas.task import ActionType, StepResult


class BaseAction(ABC):
    action_type: ActionType

    @abstractmethod
    def execute(
        self,
        step_key: str,
        params: dict[str, Any],
        workspace_root: Path,
        dry_run: bool = True,
        approved: bool = False,
    ) -> StepResult:
        raise NotImplementedError


class ActionRegistry:
    def __init__(self) -> None:
        self._handlers: dict[ActionType, BaseAction] = {}

    def register(self, handler: BaseAction) -> None:
        self._handlers[handler.action_type] = handler

    def get(self, action_type: ActionType) -> BaseAction | None:
        return self._handlers.get(action_type)
