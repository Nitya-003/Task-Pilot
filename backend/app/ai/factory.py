from pathlib import Path

from app.ai.base import IntentParser
from app.ai.llm_adapter import LLMIntentAdapter
from app.ai.rule_parser import RuleBasedIntentParser
from app.core.config import settings
from app.schemas.task import IntentParseResult


class HybridIntentParser(IntentParser):
    def __init__(
        self,
        llm_adapter: LLMIntentAdapter | None = None,
        fallback_parser: RuleBasedIntentParser | None = None,
    ) -> None:
        self.llm_adapter = llm_adapter
        self.fallback_parser = fallback_parser or RuleBasedIntentParser()
        self.provider_name = (
            llm_adapter.provider_name if llm_adapter is not None else self.fallback_parser.provider_name
        )

    def parse(
        self,
        instruction: str,
        workspace_root: Path | None = None,
    ) -> IntentParseResult:
        if self.llm_adapter is not None:
            try:
                return self.llm_adapter.parse(
                    instruction=instruction,
                    workspace_root=workspace_root,
                )
            except Exception as exc:
                fallback_result = self.fallback_parser.parse(
                    instruction=instruction,
                    workspace_root=workspace_root,
                )
                fallback_warning = (
                    f"LLM provider '{self.llm_adapter.provider_name}' unavailable ({exc}); "
                    "used deterministic fallback parser."
                )
                fallback_result.warnings.append(fallback_warning)
                if fallback_result.analysis is not None:
                    fallback_result.analysis.used_fallback = True
                    fallback_result.analysis.warnings.append(fallback_warning)
                return fallback_result

        return self.fallback_parser.parse(
            instruction=instruction,
            workspace_root=workspace_root,
        )


def get_intent_parser(provider_override: str | None = None) -> IntentParser:
    provider = provider_override or settings.ai_provider
    fallback = RuleBasedIntentParser()
    if provider == "rule_based":
        return HybridIntentParser(llm_adapter=None, fallback_parser=fallback)
    adapter = LLMIntentAdapter(
        provider_name=provider,
        model=settings.llm_model,
        api_key=settings.llm_api_key,
    )
    return HybridIntentParser(llm_adapter=adapter, fallback_parser=fallback)
