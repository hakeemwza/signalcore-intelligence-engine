"""Minimal, single-provider LLM client for Task 18's stages.

Per the task's explicit instructions: use ONE provider, no provider
abstraction framework, credentials from an environment variable, never
hard-coded, and never fake a "real" result when the real call did not
happen.

Two implementations are provided, and every stage function in
app/stages/ is written to accept either interchangeably:

- AnthropicLLMClient: real integration using the `anthropic` SDK and the
  `LLM_API_KEY` environment variable. This has NOT been exercised in this
  session -- no credentials are configured in this sandbox, and network
  access to the provider's API is not available here either (see the
  Task 14/15/17 audits on this environment's network restrictions).

- MockLLMClient: returns a pre-registered, deterministic response for a
  given stage name. Used by all tests and by the integration pipeline run
  in this task, so that every "PASS"/execution claim in this task's report
  can be clearly labeled MOCKED rather than misrepresented as real model
  output.

Every call, real or mocked, returns a JSON string that the calling stage
is responsible for parsing and schema-validating -- this module does not
validate, per separation of concerns (Rule 7 belongs to the stage, not the
client).
"""

import os
from typing import Dict, Optional


class LLMCallError(Exception):
    """Raised when a real LLM call cannot be made or fails."""


class AnthropicLLMClient:
    """Real integration. Not exercised in this sandbox (no credentials,
    no network access to the provider)."""

    def __init__(self, api_key_env_var: str = "LLM_API_KEY", model: str = "claude-sonnet-4-6"):
        self.api_key_env_var = api_key_env_var
        self.model = model

    def complete(self, system_prompt: str, user_prompt: str, *, stage_name: str = "") -> str:
        api_key = os.environ.get(self.api_key_env_var)
        if not api_key:
            raise LLMCallError(
                f"No credentials found in environment variable '{self.api_key_env_var}'. "
                "Real LLM execution requires this to be set; refusing to fabricate a result."
            )
        try:
            import anthropic
        except ImportError as exc:
            raise LLMCallError(
                "The 'anthropic' package is not installed. Real LLM execution "
                "requires it to be added to requirements.txt and installed."
            ) from exc

        client = anthropic.Anthropic(api_key=api_key)
        response = client.messages.create(
            model=self.model,
            max_tokens=2000,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )
        return "".join(block.text for block in response.content if hasattr(block, "text"))


class MockLLMClient:
    """Deterministic, test-only client. Returns a pre-registered response
    string for a given stage name. Raises if no response was registered,
    rather than silently returning something plausible-looking."""

    def __init__(self, responses: Optional[Dict[str, str]] = None):
        self._responses: Dict[str, str] = responses or {}

    def register(self, stage_name: str, response_json: str) -> None:
        self._responses[stage_name] = response_json

    def complete(self, system_prompt: str, user_prompt: str, *, stage_name: str) -> str:
        if stage_name not in self._responses:
            raise LLMCallError(f"MockLLMClient has no registered response for stage '{stage_name}'.")
        return self._responses[stage_name]
