"""Reads settings once. Environment variables override config.ini, and config.ini is optional.

Model IDs are not read from either source. They live in constants/constants.py.
Environment variable names are APP_<SECTION>_<KEY>, all upper case, for example:
    APP_BEDROCK_REGION=us-east-1
    APP_MEMORY_FILE=/tmp/memory.json
"""

import configparser
import logging
import os
from pathlib import Path

from constants.constants import (
    BASE_DIR,
    ENV_PREFIX,
    FALLBACK_MAX_SWITCHES,
    FALLBACK_MAX_TOKENS,
    FALLBACK_MEMORY_FILE,
    FALLBACK_REGION,
    FALLBACK_TOPIC,
    FALLBACK_TURNS,
    KEY_ACCESS_KEY_ID,
    ALICE_MODEL_ID,
    ALLOWED_MODELS,
    BOB_MODEL_ID,
    JUDGE_MODEL_ID,
    KEY_MAX_SWITCHES,
    KEY_MAX_TOKENS,
    KEY_MEMORY_FILE,
    KEY_REGION,
    KEY_SECRET_ACCESS_KEY,
    KEY_SESSION_TOKEN,
    KEY_TOPIC,
    KEY_TURNS,
    MSG_NO_CONFIG_FILE,
    SECTION_AWS,
    SECTION_BEDROCK,
    SECTION_CONVERSATION,
    SECTION_JUDGE,
    SECTION_MEMORY,
)

logger = logging.getLogger(__name__)


class Settings:
    def __init__(self, path: Path):
        self.config_path = path
        self._parser = configparser.ConfigParser()
        if path.exists():
            self._parser.read(path, encoding="utf-8")
        else:
            logger.info(MSG_NO_CONFIG_FILE.format(config_path=path))

        # AWS credentials. Blank values fall back to the AWS default credential chain
        # (on ECS, the task role).
        self.aws_access_key_id = self._get(SECTION_AWS, KEY_ACCESS_KEY_ID)
        self.aws_secret_access_key = self._get(SECTION_AWS, KEY_SECRET_ACCESS_KEY)
        self.aws_session_token = self._get(SECTION_AWS, KEY_SESSION_TOKEN)

        # Models come from constants.py, not from config.ini or environment variables.
        self.alice_model_id = ALICE_MODEL_ID
        self.bob_model_id = BOB_MODEL_ID or ALICE_MODEL_ID
        self.region = self._get(SECTION_BEDROCK, KEY_REGION, FALLBACK_REGION)
        self.max_tokens = int(self._get(SECTION_BEDROCK, KEY_MAX_TOKENS, str(FALLBACK_MAX_TOKENS)))

        # Conversation defaults shown in the UI and used by the CLI.
        self.default_topic = self._get(SECTION_CONVERSATION, KEY_TOPIC, FALLBACK_TOPIC, strip=False)
        self.default_turns = int(self._get(SECTION_CONVERSATION, KEY_TURNS, str(FALLBACK_TURNS)))

        self.memory_file = BASE_DIR / self._get(SECTION_MEMORY, KEY_MEMORY_FILE, FALLBACK_MEMORY_FILE, strip=False)

        # Judge-based model switching. The list is ordered cheapest to most capable.
        self.allowed_models = list(ALLOWED_MODELS)
        self.judge_model_id = JUDGE_MODEL_ID or (self.allowed_models[-1] if self.allowed_models else self.alice_model_id)
        self.max_switches = int(self._get(SECTION_JUDGE, KEY_MAX_SWITCHES, str(FALLBACK_MAX_SWITCHES)))

    def _get(self, section: str, key: str, fallback: str = "", strip: bool = True) -> str:
        """Environment variable first, then config.ini, then the fallback."""
        env_name = f"{ENV_PREFIX}{section}_{key}".upper()
        value = os.environ.get(env_name)
        if value is None:
            value = self._parser.get(section, key, fallback=fallback)
        return value.strip() if strip else value
