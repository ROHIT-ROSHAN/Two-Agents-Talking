"""Streams a conversation to the browser as Server-Sent Events."""

import asyncio
import logging
from dataclasses import asdict
from typing import Any, AsyncIterator, Awaitable, Callable

from constants.constants import SSE_EVENT_DONE, SSE_EVENT_ERROR, SSE_EVENT_EVALUATION, SSE_EVENT_TURN
from services.conversation_service import ConversationService, Evaluation
from services.error_describer import ErrorDescriber
from utils.sse_formatter import SSEFormatter

logger = logging.getLogger(__name__)


class ConversationStreamer:
    def __init__(self, service: ConversationService, errors: ErrorDescriber):
        self.service = service
        self.errors = errors
        self._done = object()  # sentinel returned when the debate has no more turns

    async def stream(self, req: Any, is_disconnected: Callable[[], Awaitable[bool]]) -> AsyncIterator[str]:
        turns = self.service.run(
            req.topic,
            req.turns,
            alice_persona=req.alice_persona,
            bob_persona=req.bob_persona,
        )
        try:
            while True:
                # Stop as soon as the browser disconnects (e.g. the user clicked Stop).
                if await is_disconnected():
                    logger.info("Client disconnected; stopping conversation.")
                    return
                event = await asyncio.to_thread(self._next, turns)
                if event is self._done:
                    break
                if isinstance(event, Evaluation):
                    yield SSEFormatter.format(SSE_EVENT_EVALUATION, asdict(event))
                else:
                    yield SSEFormatter.format(SSE_EVENT_TURN, asdict(event))
            yield SSEFormatter.format(SSE_EVENT_DONE, {})
        except Exception as exc:  # Bedrock and config errors become an SSE event
            logger.exception("Conversation failed")
            yield SSEFormatter.format(SSE_EVENT_ERROR, {"message": self.errors.describe(exc)})

    def _next(self, iterator):
        """Runs in a worker thread: get the next Turn, or the sentinel when finished."""
        return next(iterator, self._done)
