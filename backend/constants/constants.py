"""All constants for the backend. Nothing in this file reads files or has side effects."""

from pathlib import Path

# --- Paths -------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent  # backend/
CONFIG_PATH = BASE_DIR / "config.ini"
UI_DIST_DIR = BASE_DIR.parent / "ui" / "dist"  # built React app, served by FastAPI when present

# --- Environment overrides ---------------------------------------------------
# APP_<SECTION>_<KEY>, e.g. APP_BEDROCK_MODEL_ID overrides [bedrock] model_id.
ENV_PREFIX = "APP_"

# --- App ---------------------------------------------------------------------
APP_TITLE = "Two Agents Talking"
HEALTH_PATH = "/api/health"
CORS_ALLOWED_ORIGINS = [
    "http://localhost:5173",  # Vite dev server default
    "http://127.0.0.1:5173",
]

# --- Logging -----------------------------------------------------------------
LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
CLI_LOG_FORMAT = "%(message)s"

# --- config.ini sections and keys --------------------------------------------
SECTION_AWS = "aws"
KEY_ACCESS_KEY_ID = "access_key_id"
KEY_SECRET_ACCESS_KEY = "secret_access_key"
KEY_SESSION_TOKEN = "session_token"

SECTION_BEDROCK = "bedrock"
KEY_REGION = "region"
KEY_MAX_TOKENS = "max_tokens"

SECTION_CONVERSATION = "conversation"
KEY_TOPIC = "topic"
KEY_TURNS = "turns"

SECTION_MEMORY = "memory"
KEY_MEMORY_FILE = "file"

# --- Fallbacks when config.ini omits a value ---------------------------------
FALLBACK_TOPIC = "Will AI make human creativity more or less valuable?"
FALLBACK_TURNS = 6
FALLBACK_REGION = "us-east-1"
FALLBACK_MAX_TOKENS = 1024
FALLBACK_MEMORY_FILE = "memory.json"

SECTION_JUDGE = "judge"
KEY_MAX_SWITCHES = "max_switches"

FALLBACK_MAX_SWITCHES = 2

# --- Judge -------------------------------------------------------------------
JUDGE_NAME = "Judge"
JUDGE_SYSTEM_PROMPT = (
    "You grade one reply in a debate between two AI agents. "
    "Check: (1) it responds directly to the previous message and stays on the topic; "
    "(2) it is 2-4 sentences; (3) it does not start with a name prefix. "
    "Reply with JSON only, no other text, in this form: "
    '{"acceptable": true or false, "reason": "short reason", "suggested_model_id": "model id or null"}. '
    "Set suggested_model_id only when acceptable is false, and choose it from the allowed models. "
    "Suggest a more capable model than the current one."
)
JUDGE_USER_TEMPLATE = (
    "Topic: {topic}\n\n"
    "Previous message:\n{previous}\n\n"
    "Reply to grade:\n{reply}\n\n"
    "Current model: {current}\n"
    "Allowed models, cheapest first: {allowed}"
)
SSE_EVENT_EVALUATION = "evaluation"
MSG_JUDGE_FAILED = "Judge failed; accepting the reply without grading: {exc}"
MSG_JUDGE_BAD_OUTPUT = "Judge returned no usable JSON: {text}"
MSG_SWITCHED = "Switched {agent} from {old} to {new}"
MSG_NO_BETTER_MODEL = "Reply rejected but no better model is available for {agent}"
MSG_MODEL_UNAVAILABLE = "{model} could not be used ({detail})"

# --- Models ------------------------------------------------------------------
# Change these in code and redeploy. They are not read from config.ini or environment variables.
# Any Bedrock model ID that supports the Converse API and is enabled in your region.
ALICE_MODEL_ID = "amazon.nova-pro-v1:0"
BOB_MODEL_ID = "google.gemma-3-12b-it"  # "" uses ALICE_MODEL_ID
# Models the judge may switch to, and that a failed model falls back to.
# Ordered cheapest to most capable. A debater only moves up this list on a quality switch.
ALLOWED_MODELS = [
    "amazon.nova-pro-v1:0",
    "google.gemma-3-12b-it",
]
JUDGE_MODEL_ID = ""  # "" uses the last model in ALLOWED_MODELS

# --- Request limits ----------------------------------------------------------
MAX_TOPIC_LENGTH = 2000
MAX_PERSONA_LENGTH = 2000
MIN_TURNS = 1
MAX_TURNS = 50

# --- Agents ------------------------------------------------------------------
ALICE_NAME = "Alice"
BOB_NAME = "Bob"
DEFAULT_ALICE_PERSONA = "You are an optimistic technologist who loves bold ideas and concrete examples."
DEFAULT_BOB_PERSONA = "You are a thoughtful skeptic and philosopher who questions assumptions politely."
DEBATE_RULES = (
    "You are in a live spoken conversation with another AI. "
    "Reply in 2-4 sentences, respond directly to what they just said, "
    "and keep the conversation moving with a point or a question. "
    "Do not prefix your reply with your name.\n"
    "Use 'recall' before making a claim that may have come up in earlier debates. "
    "Use 'remember' only for a genuinely useful point or conclusion, not small talk."
)
OPENING_MESSAGE_TEMPLATE = "Let's discuss this topic: {topic} Please share your opening view."

# --- Memory ------------------------------------------------------------------
MEMORY_SHARED_OWNER = "shared"
MEMORY_TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M"
MEMORY_RECALL_LIMIT = 5
MEMORY_SAVED_MESSAGE = "Saved memory #{id}."
MEMORY_NO_MATCHES_MESSAGE = "No matching memories."

# --- Server-Sent Events ------------------------------------------------------
SSE_MEDIA_TYPE = "text/event-stream"
SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
SSE_EVENT_TURN = "turn"
SSE_EVENT_ERROR = "error"
SSE_EVENT_DONE = "done"

# --- AWS error codes ---------------------------------------------------------
AWS_ERR_ACCESS_DENIED = "AccessDeniedException"
AWS_ERR_MODEL_NOT_FOUND = "ResourceNotFoundException"
AWS_ERR_THROTTLING = "ThrottlingException"
AWS_ERR_VALIDATION = "ValidationException"

# --- User-facing messages ----------------------------------------------------
MSG_NO_CONFIG_FILE = "No config file at {config_path}; using environment variables and defaults"
MSG_MISSING_MODEL_ID = "Set model_id in {config_path} to the Bedrock model you want to use."
MSG_NO_CREDENTIALS = "No AWS credentials found - fill in the [aws] section of {config_path}."
MSG_ACCESS_DENIED = "Access denied - make sure model access is enabled for the model in use. ({msg})"
MSG_MODEL_NOT_FOUND = "Model not found - check the model IDs in {config_path} exist in {region}. ({msg})"
MSG_RATE_LIMITED = "Rate limited - wait a moment and try again."
MSG_INVALID_REQUEST = "Invalid request: {msg}"
MSG_AWS_ERROR = "AWS error ({code}): {msg}"
MSG_AWS_CLIENT_ERROR = "AWS client error: {exc}"
MSG_UNEXPECTED_ERROR = "Unexpected error: {exc}"

# --- CLI ---------------------------------------------------------------------
CLI_SEPARATOR = "=" * 60
CLI_ENDED_MESSAGE = "Conversation ended."
