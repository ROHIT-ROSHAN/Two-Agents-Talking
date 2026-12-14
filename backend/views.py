"""API route definitions.

POST /api/conversation streams Server-Sent Events, one "turn" event per message:
    event: turn   data: {"turn": 1, "agent": "Alice", "model_id": "...", "text": "..."}
    event: error  data: {"message": "..."}
    event: done   data: {}
"""

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from constants.constants import (
    DEFAULT_ALICE_PERSONA,
    DEFAULT_BOB_PERSONA,
    HEALTH_PATH,
    SSE_HEADERS,
    SSE_MEDIA_TYPE,
)
from schemas import ConversationRequestSchema
from services.conversation_streamer import ConversationStreamer
from services.settings import Settings


class HealthView:
    """Used by the load balancer health check."""

    def __init__(self):
        self.router = APIRouter()
        self.router.add_api_route(HEALTH_PATH, self.health, methods=["GET"])

    def health(self) -> dict:
        return {"status": "ok"}


class ConfigView:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.router = APIRouter()
        self.router.add_api_route("/api/config", self.get_config, methods=["GET"])

    def get_config(self) -> dict:
        """Defaults the UI shows before a conversation starts."""
        s = self.settings
        return {
            "topic": s.default_topic,
            "turns": s.default_turns,
            "alice_persona": DEFAULT_ALICE_PERSONA,
            "bob_persona": DEFAULT_BOB_PERSONA,
            "alice_model_id": s.alice_model_id,
            "bob_model_id": s.bob_model_id,
            "region": s.region,
        }


class ConversationView:
    def __init__(self, settings: Settings, streamer: ConversationStreamer):
        self.router = APIRouter()
        request_model = ConversationRequestSchema(settings).model

        async def start_conversation(req: request_model, request: Request):
            return StreamingResponse(
                streamer.stream(req, request.is_disconnected),
                media_type=SSE_MEDIA_TYPE,
                headers=SSE_HEADERS,
            )

        self.router.add_api_route("/api/conversation", start_conversation, methods=["POST"])
