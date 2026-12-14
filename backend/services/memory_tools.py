"""Strands tools that give an agent access to the shared memory store."""

from strands import tool

from constants.constants import MEMORY_NO_MATCHES_MESSAGE, MEMORY_SAVED_MESSAGE
from services.memory_store import MemoryStore


class MemoryTools:
    """Builds remember/recall tools bound to one agent's name."""

    def __init__(self, store: MemoryStore, owner: str):
        self.store = store
        self.owner = owner

    def build(self) -> list:
        store = self.store
        owner = self.owner

        @tool
        def remember(text: str) -> str:
            """Save one fact to long-term memory, such as a key point, a source, or a conclusion
            worth keeping for later debates. Keep each memory to a single fact.

            Args:
                text: The fact to save.
            """
            item = store.remember(owner, text)
            return MEMORY_SAVED_MESSAGE.format(id=item["id"])

        @tool
        def recall(query: str) -> str:
            """Search long-term memory for facts relevant to a query. Use this before making claims
            that might already have been discussed in earlier debates. An empty query returns
            the most recent memories.

            Args:
                query: Words to search for.
            """
            hits = store.recall(owner, query)
            if not hits:
                return MEMORY_NO_MATCHES_MESSAGE
            return "\n".join(f"- ({h['created']}) {h['text']}" for h in hits)

        return [remember, recall]
