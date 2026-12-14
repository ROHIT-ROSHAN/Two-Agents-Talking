"""Runs the two-agent debate and yields events: one Turn per message, plus an
Evaluation whenever the judge grades a reply.

Used by both the web API (via ConversationStreamer) and the CLI.
Nothing here prints or serves anything; it only logs and yields events.
"""

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Optional, Union

import boto3
from strands import Agent

from constants.constants import (
    ALICE_NAME,
    BOB_NAME,
    CONFIG_PATH,
    DEFAULT_ALICE_PERSONA,
    DEFAULT_BOB_PERSONA,
    MSG_JUDGE_FAILED,
    MSG_MISSING_MODEL_ID,
    MSG_MODEL_UNAVAILABLE,
    MSG_NO_BETTER_MODEL,
    MSG_SWITCHED,
    OPENING_MESSAGE_TEMPLATE,
)
from services.agent_factory import AgentFactory
from services.judge import Judge, Verdict
from services.memory_store import MemoryStore
from services.model_switcher import ModelSwitcher
from services.settings import Settings

logger = logging.getLogger(__name__)


@dataclass
class Turn:
    turn: int
    agent: str
    model_id: str
    text: str


@dataclass
class Evaluation:
    turn: int
    agent: str
    acceptable: bool
    reason: Optional[str]
    switched_to: Optional[str]
    switched_from: Optional[str] = None


Event = Union[Turn, Evaluation]


@dataclass
class Debater:
    name: str
    persona: str
    model_id: str
    agent: Agent


class ConversationService:
    def __init__(self, settings: Settings, agent_factory: AgentFactory, memory_file: Optional[Path] = None):
        self.settings = settings
        self.agent_factory = agent_factory
        self.memory_file = memory_file or settings.memory_file
        self.judge = Judge(settings, agent_factory)

    def run(
        self,
        topic: str,
        turns: int,
        alice_persona: Optional[str] = None,
        bob_persona: Optional[str] = None,
    ) -> Iterator[Event]:
        """Yield an Evaluation and a Turn per message. Exceptions from Bedrock propagate to the caller,
        except judge failures, which are logged and treated as acceptable."""
        s = self.settings
        if not s.alice_model_id:
            raise ValueError(MSG_MISSING_MODEL_ID.format(config_path=CONFIG_PATH))

        session = self.agent_factory.create_session()
        store = MemoryStore(self.memory_file)
        switcher = ModelSwitcher(s.allowed_models, s.max_switches)

        debaters = [
            self._debater(ALICE_NAME, alice_persona or DEFAULT_ALICE_PERSONA, s.alice_model_id, store, session),
            self._debater(BOB_NAME, bob_persona or DEFAULT_BOB_PERSONA, s.bob_model_id, store, session),
        ]

        logger.info("Starting conversation: topic=%r turns=%d", topic, turns)
        message = OPENING_MESSAGE_TEMPLATE.format(topic=topic)
        for i in range(1, turns + 1):
            debater = debaters[(i - 1) % 2]
            snapshot = list(debater.agent.messages)  # history before this turn, for any retry

            reply: Optional[str] = None
            judge_pending = True
            while True:
                if reply is None:
                    try:
                        reply = self._speak(debater, message)
                    except Exception as exc:
                        if not ModelSwitcher.is_model_unavailable(exc):
                            raise
                        # Broken model: move this debater to a working one and retry the same turn.
                        switcher.mark_failed(debater.model_id)
                        new_model = switcher.fallback(debater.model_id)
                        if new_model is None:
                            raise
                        yield self._unavailable_event(i, debater, new_model, exc)
                        logger.warning("%s on %s failed (%s); falling back to %s",
                                       debater.name, debater.model_id, ModelSwitcher.describe(exc), new_model)
                        self._switch(debater, new_model, store, session, snapshot)
                        continue

                if not judge_pending:
                    break
                judge_pending = False

                verdict = self._judge(session, topic, message, reply, debater.model_id)
                new_model = None
                if verdict is not None and not verdict.acceptable:
                    new_model = switcher.choose(debater.model_id, verdict.suggested_model_id)
                    if new_model is None:
                        logger.info(MSG_NO_BETTER_MODEL.format(agent=debater.name))

                yield Evaluation(
                    turn=i,
                    agent=debater.name,
                    acceptable=verdict.acceptable if verdict is not None else True,
                    reason=verdict.reason if verdict is not None else None,
                    switched_to=new_model,
                    switched_from=debater.model_id if new_model is not None else None,
                )
                if new_model is None:
                    break

                # One retry per turn: rebuild on the better model with the same history, then speak again.
                old_model = debater.model_id
                self._switch(debater, new_model, store, session, snapshot)
                switcher.record_switch()
                logger.info(MSG_SWITCHED.format(agent=debater.name, old=old_model, new=new_model))
                reply = None

            message = reply
            logger.debug("Turn %d by %s", i, debater.name)
            yield Turn(turn=i, agent=debater.name, model_id=debater.model_id, text=reply)

    def _debater(self, name: str, persona: str, model_id: str, store: MemoryStore, session: boto3.Session) -> Debater:
        agent = self.agent_factory.create_agent(name, persona, model_id, store, session)
        return Debater(name=name, persona=persona, model_id=model_id, agent=agent)

    def _switch(self, debater: Debater, model_id: str, store: MemoryStore, session: boto3.Session, history: list) -> None:
        """Replace the debater's agent with one on `model_id`, keeping `history`."""
        debater.agent = self.agent_factory.create_agent(
            debater.name, debater.persona, model_id, store, session, messages=history
        )
        debater.model_id = model_id

    @staticmethod
    def _speak(debater: Debater, message: str) -> str:
        return str(debater.agent(message)).strip()

    @staticmethod
    def _unavailable_event(turn: int, debater: Debater, new_model: str, exc: Exception) -> Evaluation:
        old_model = debater.model_id
        return Evaluation(
            turn=turn,
            agent=debater.name,
            acceptable=False,
            reason=MSG_MODEL_UNAVAILABLE.format(model=old_model, detail=ModelSwitcher.describe(exc)),
            switched_to=new_model,
            switched_from=old_model,
        )

    def _judge(
        self,
        session: boto3.Session,
        topic: str,
        previous: str,
        reply: str,
        current_model: str,
    ) -> Optional[Verdict]:
        """None if the judge fails, so a grading problem never stops the debate."""
        try:
            return self.judge.evaluate(session, topic, previous, reply, current_model)
        except Exception as exc:
            logger.warning(MSG_JUDGE_FAILED.format(exc=exc))
            return None
