"""Decides which model a debater uses when the current one is replaced.

Two kinds of switch:
- Quality switch (judge rejected the reply): only upward in the ordered allowlist,
  at most `max_switches` per conversation.
- Fallback (model call failed because the model ID is wrong, not enabled, or rejected):
  any allowlisted model not yet known to fail. Failed models are never retried in the
  same conversation, so fallbacks always end. These don't count toward `max_switches`.

A new instance is made for each conversation.
"""

from typing import Optional

from botocore.exceptions import ClientError

from constants.constants import (
    AWS_ERR_ACCESS_DENIED,
    AWS_ERR_MODEL_NOT_FOUND,
    AWS_ERR_VALIDATION,
)

# Errors that mean "this model can't be used", as opposed to a temporary failure like throttling.
UNAVAILABLE_MODEL_CODES = {AWS_ERR_MODEL_NOT_FOUND, AWS_ERR_ACCESS_DENIED, AWS_ERR_VALIDATION}


class ModelSwitcher:
    def __init__(self, allowed_models: list[str], max_switches: int):
        self.allowed_models = allowed_models
        self.max_switches = max_switches
        self.switches_made = 0
        self.failed_models: set[str] = set()

    def choose(self, current: str, suggested: Optional[str]) -> Optional[str]:
        """Quality switch: the model to move to, or None if no switch is allowed."""
        if self.switches_made >= self.max_switches or not self.allowed_models:
            return None

        # A model not on the list has no rank, so only a valid suggestion can move it.
        rank = self.allowed_models.index(current) if current in self.allowed_models else -1

        if suggested in self.allowed_models and self.allowed_models.index(suggested) > rank:
            return suggested
        if rank >= 0 and rank + 1 < len(self.allowed_models):
            return self.allowed_models[rank + 1]
        return None

    def fallback(self, current: str) -> Optional[str]:
        """Fallback: a working allowlisted model, preferring ones above the current one."""
        candidates = [m for m in self.allowed_models if m not in self.failed_models and m != current]
        if not candidates:
            return None
        rank = self.allowed_models.index(current) if current in self.allowed_models else -1
        above = [m for m in candidates if self.allowed_models.index(m) > rank]
        return (above or candidates)[0]

    def mark_failed(self, model_id: str) -> None:
        self.failed_models.add(model_id)

    def record_switch(self) -> None:
        self.switches_made += 1

    @staticmethod
    def is_model_unavailable(exc: Exception) -> bool:
        return isinstance(exc, ClientError) and exc.response["Error"]["Code"] in UNAVAILABLE_MODEL_CODES

    @staticmethod
    def describe(exc: Exception) -> str:
        if isinstance(exc, ClientError):
            return f"{exc.response['Error']['Code']}: {exc.response['Error']['Message']}"
        return str(exc)
