"""Formats Server-Sent Events."""

import json


class SSEFormatter:
    @staticmethod
    def format(event: str, data: dict) -> str:
        return f"event: {event}\ndata: {json.dumps(data)}\n\n"
