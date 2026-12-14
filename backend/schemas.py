"""Request models for the API."""

from typing import Optional

from pydantic import BaseModel, Field

from constants.constants import MAX_PERSONA_LENGTH, MAX_TOPIC_LENGTH, MAX_TURNS, MIN_TURNS
from services.settings import Settings


class ConversationRequestSchema:
    """Builds the request model. Defaults come from config.ini, so the model is built from Settings."""

    def __init__(self, settings: Settings):
        default_topic = settings.default_topic
        default_turns = settings.default_turns

        class ConversationRequest(BaseModel):
            topic: str = Field(default=default_topic, min_length=1, max_length=MAX_TOPIC_LENGTH)
            turns: int = Field(default=default_turns, ge=MIN_TURNS, le=MAX_TURNS)
            alice_persona: Optional[str] = Field(default=None, max_length=MAX_PERSONA_LENGTH)
            bob_persona: Optional[str] = Field(default=None, max_length=MAX_PERSONA_LENGTH)

        self.model = ConversationRequest
