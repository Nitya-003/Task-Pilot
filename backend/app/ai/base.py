from abc import ABC, abstractmethod
from pathlib import Path

from app.schemas.task import IntentParseResult


class IntentParser(ABC):
    provider_name: str = "base"

    @abstractmethod
    def parse(
        self,
        instruction: str,
        workspace_root: Path | None = None,
    ) -> IntentParseResult:
        raise NotImplementedError
