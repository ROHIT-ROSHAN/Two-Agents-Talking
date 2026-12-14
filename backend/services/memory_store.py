"""Long-term memory for the agents, saved to a JSON file so it persists across runs.

Each memory belongs to one agent (e.g. "Alice") or to "shared" (visible to both).
An agent can recall its own memories plus the shared ones, but not the other
agent's private memories.
"""

import json
import logging
import threading
import time
from pathlib import Path

from constants.constants import (
    MEMORY_RECALL_LIMIT,
    MEMORY_SHARED_OWNER,
    MEMORY_TIMESTAMP_FORMAT,
)

logger = logging.getLogger(__name__)


class MemoryStore:
    def __init__(self, path: Path):
        self.path = path
        self._lock = threading.Lock()  # tools may be called from worker threads
        self.items = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
        logger.debug("Loaded %d memories from %s", len(self.items), path)

    def _save(self) -> None:
        self.path.write_text(json.dumps(self.items, indent=2), encoding="utf-8")

    def remember(self, owner: str, text: str) -> dict:
        with self._lock:
            item = {
                "id": max((i["id"] for i in self.items), default=0) + 1,
                "owner": owner,
                "text": text,
                "created": time.strftime(MEMORY_TIMESTAMP_FORMAT),
            }
            self.items.append(item)
            self._save()
            logger.debug("Saved memory #%d for %s", item["id"], owner)
            return item

    def recall(self, owner: str, query: str, limit: int = MEMORY_RECALL_LIMIT) -> list[dict]:
        """Memories visible to `owner` that share words with the query, best first.

        An empty query returns the most recent visible memories.
        """
        # Memories written before the "owner" field existed count as shared.
        visible = [i for i in self.items if i.get("owner", MEMORY_SHARED_OWNER) in (owner, MEMORY_SHARED_OWNER)]
        words = {w for w in query.lower().split() if w}
        if not words:
            return visible[-limit:][::-1]

        scored = []
        for item in visible:
            text = item["text"].lower()
            score = sum(1 for w in words if w in text)
            if score:
                scored.append((score, item))
        scored.sort(key=lambda pair: (pair[0], pair[1]["id"]), reverse=True)
        return [item for _, item in scored[:limit]]
