"""
Command-line runner for the two-agent conversation.

Run:
    python "Two Agents Talking.py"
    python "Two Agents Talking.py" "Is time travel possible?" 8

The web UI uses the same logic via server.py.
"""

import logging
import sys

from constants.constants import CLI_ENDED_MESSAGE, CLI_LOG_FORMAT, CLI_SEPARATOR, CONFIG_PATH
from services.agent_factory import AgentFactory
from services.conversation_service import ConversationService, Evaluation
from services.error_describer import ErrorDescriber
from services.settings import Settings
from utils.logging_setup import LoggingSetup

logger = logging.getLogger("two_agents_cli")


class TwoAgentsTalkingCLI:
    def __init__(self, argv: list[str]):
        self.argv = argv

    def run(self) -> int:
        LoggingSetup(fmt=CLI_LOG_FORMAT).configure()
        settings = Settings(CONFIG_PATH)

        topic = self.argv[1] if len(self.argv) > 1 else settings.default_topic
        turns = int(self.argv[2]) if len(self.argv) > 2 else settings.default_turns

        logger.info("Alice: %s", settings.alice_model_id)
        logger.info("Bob: %s", settings.bob_model_id)
        logger.info("Region: %s", settings.region)
        logger.info("Topic: %s\n%s", topic, CLI_SEPARATOR)

        service = ConversationService(settings, AgentFactory(settings))
        errors = ErrorDescriber(settings)
        try:
            for event in service.run(topic, turns):
                if isinstance(event, Evaluation):
                    if event.switched_to:
                        logger.info("[judge] %s: %s -> switching to %s", event.agent, event.reason, event.switched_to)
                    elif not event.acceptable:
                        logger.info("[judge] %s: %s", event.agent, event.reason)
                else:
                    logger.info("\n%s: %s", event.agent, event.text)
        except ValueError as exc:
            logger.error("%s", errors.describe(exc))
            return 1
        except Exception as exc:
            logger.error("\n%s", errors.describe(exc))
            logger.debug("Details", exc_info=True)

        logger.info("\n%s\n%s", CLI_SEPARATOR, CLI_ENDED_MESSAGE)
        return 0


if __name__ == "__main__":
    sys.exit(TwoAgentsTalkingCLI(sys.argv).run())
