import json
from pathlib import Path

import httpx

from app.ai.base import IntentParser
from app.ai.rule_parser import RuleBasedIntentParser
from app.schemas.task import ActionType, IntentParseResult, ParsedTask


SYSTEM_PROMPT = (
    "You are TaskPilot's structured intent planner for safe workspace file automation. "
    "Translate the user's natural-language instruction into a JSON object with keys: "
    '"tasks" (list of objects with step_key, action, description, params, depends_on, expected_outcome, requires_approval) '
    'and "warnings" (list of strings). '
    f"Allowed action values ONLY: {', '.join(a.value for a in ActionType)}. "
    "Never propose shell commands or system paths outside the relative workspace."
)


class LLMIntentAdapter(IntentParser):
    def __init__(
        self,
        provider_name: str,
        model: str,
        api_key: str = "",
        base_url: str = "",
        timeout_seconds: float = 20.0,
    ) -> None:
        self.provider_name = provider_name
        self.model = model
        self.api_key = api_key
        self.base_url = base_url
        self.timeout_seconds = timeout_seconds
        self.analyzer = RuleBasedIntentParser()

    def parse(
        self,
        instruction: str,
        workspace_root: Path | None = None,
    ) -> IntentParseResult:
        workspace_hint = ""
        if workspace_root is not None and workspace_root.is_dir():
            items = sorted(p.name for p in workspace_root.iterdir())[:25]
            workspace_hint = f"Top-level workspace entries: {items}"

        user_prompt = f"Instruction: {instruction}\n{workspace_hint}".strip()

        raw_json = self._invoke_provider(user_prompt)
        parsed_payload = self._extract_json_payload(raw_json)
        raw_tasks = parsed_payload.get("tasks", [])
        if not isinstance(raw_tasks, list) or not raw_tasks:
            raise ValueError("LLM returned empty or invalid task list.")

        validated_tasks = [ParsedTask(**item) for item in raw_tasks]
        warnings = [str(w) for w in parsed_payload.get("warnings", [])]
        analysis = self.analyzer.analyze_intent(
            instruction=instruction,
            clauses=[instruction],
            tasks=validated_tasks,
            provider=self.provider_name,
            used_fallback=False,
            warnings=warnings,
        )

        return IntentParseResult(
            instruction=instruction,
            provider=self.provider_name,
            tasks=validated_tasks,
            warnings=warnings,
            analysis=analysis,
        )

    def _invoke_provider(self, user_prompt: str) -> str:
        if self.provider_name == "openai":
            if not self.api_key:
                raise RuntimeError("Missing OpenAI API key.")
            endpoint = self.base_url or "https://api.openai.com/v1/chat/completions"
            response = httpx.post(
                endpoint,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model or "gpt-4o-mini",
                    "temperature": 0.1,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                },
                timeout=self.timeout_seconds,
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]

        if self.provider_name == "gemini":
            if not self.api_key:
                raise RuntimeError("Missing Gemini API key.")
            model_name = self.model or "gemini-2.5-flash"
            endpoint = (
                self.base_url
                or f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
            )
            response = httpx.post(
                endpoint,
                params={"key": self.api_key},
                json={
                    "contents": [
                        {"parts": [{"text": f"{SYSTEM_PROMPT}\n\n{user_prompt}"}]}
                    ],
                    "generationConfig": {
                        "temperature": 0.1,
                        "responseMimeType": "application/json",
                    },
                },
                timeout=self.timeout_seconds,
            )
            response.raise_for_status()
            return response.json()["candidates"][0]["content"]["parts"][0]["text"]

        if self.provider_name == "ollama":
            endpoint = self.base_url or "http://127.0.0.1:11434/api/chat"
            response = httpx.post(
                endpoint,
                json={
                    "model": self.model or "llama3.1",
                    "stream": False,
                    "format": "json",
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                },
                timeout=self.timeout_seconds,
            )
            response.raise_for_status()
            return response.json()["message"]["content"]

        raise ValueError(f"Unsupported LLM provider '{self.provider_name}'.")

    def _extract_json_payload(self, raw_text: str) -> dict:
        stripped = raw_text.strip()
        if stripped.startswith("```"):
            stripped = stripped.strip("`")
            if stripped.startswith("json"):
                stripped = stripped[4:].strip()
        return json.loads(stripped)
