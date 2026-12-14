"""Creates the boto session and the Strands debate agents."""

from typing import Optional

import boto3
from strands import Agent
from strands.models import BedrockModel

from constants.constants import DEBATE_RULES, JUDGE_NAME
from services.memory_store import MemoryStore
from services.memory_tools import MemoryTools
from services.settings import Settings


class AgentFactory:
    def __init__(self, settings: Settings):
        self.settings = settings

    def create_session(self) -> boto3.Session:
        """Boto session from config.ini credentials, or the AWS default chain if blank."""
        s = self.settings
        return boto3.Session(
            aws_access_key_id=s.aws_access_key_id or None,
            aws_secret_access_key=s.aws_secret_access_key or None,
            aws_session_token=s.aws_session_token or None,
            region_name=s.region,
        )

    def create_agent(
        self,
        name: str,
        persona: str,
        model_id: str,
        store: MemoryStore,
        session: boto3.Session,
        messages: Optional[list] = None,
    ) -> Agent:
        """A debater. `messages` carries over its history when it switches models."""
        return Agent(
            model=self._model(model_id, session),
            name=name,
            system_prompt=f"You are {name}. {persona}\n{DEBATE_RULES}",
            tools=MemoryTools(store, owner=name).build(),
            messages=list(messages) if messages else None,
            callback_handler=None,  # don't print every token/event to the console
        )

    def create_judge_agent(self, model_id: str, session: boto3.Session, system_prompt: str) -> Agent:
        """A tool-less agent for grading replies. Built fresh for each evaluation."""
        return Agent(
            model=self._model(model_id, session),
            name=JUDGE_NAME,
            system_prompt=system_prompt,
            callback_handler=None,
        )

    def _model(self, model_id: str, session: boto3.Session) -> BedrockModel:
        return BedrockModel(
            model_id=model_id,
            max_tokens=self.settings.max_tokens,
            boto_session=session,
        )
