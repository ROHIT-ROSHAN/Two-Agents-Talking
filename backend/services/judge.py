"""Grades one debate reply and suggests a better model when it is poor."""

import json
import logging
from typing import Optional

import boto3
from pydantic import BaseModel

from constants.constants import (
    JUDGE_SYSTEM_PROMPT,
    JUDGE_USER_TEMPLATE,
    MSG_JUDGE_BAD_OUTPUT,
)
from services.agent_factory import AgentFactory
from services.settings import Settings

logger = logging.getLogger(__name__)


class Verdict(BaseModel):
    acceptable: bool
    reason: Optional[str] = None
    suggested_model_id: Optional[str] = None


class Judge:
    def __init__(self, settings: Settings, agent_factory: AgentFactory):
        self.settings = settings
        self.agent_factory = agent_factory

    def evaluate(self, session: boto3.Session, topic: str, previous: str, reply: str, current_model: str) -> Verdict:
        """Raises on Bedrock errors or unparseable output. The caller decides what to do."""
        agent = self.agent_factory.create_judge_agent(
            self.settings.judge_model_id, session, JUDGE_SYSTEM_PROMPT
        )
        prompt = JUDGE_USER_TEMPLATE.format(
            topic=topic,
            previous=previous,
            reply=reply,
            current=current_model,
            allowed=", ".join(self.settings.allowed_models) or "(none)",
        )
        text = str(agent(prompt)).strip()
        return self._parse(text)

    @staticmethod
    def _parse(text: str) -> Verdict:
        # Models sometimes wrap JSON in prose or code fences, so take the outermost braces.
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            raise ValueError(MSG_JUDGE_BAD_OUTPUT.format(text=text[:200]))
        return Verdict.model_validate_json(text[start : end + 1])
