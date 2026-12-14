"""Configures the root logger. Used by the web server and the CLI."""

import logging
import sys

from constants.constants import LOG_FORMAT


class LoggingSetup:
    def __init__(self, fmt: str = LOG_FORMAT, level: int = logging.INFO):
        self.fmt = fmt
        self.level = level

    def configure(self) -> None:
        logging.basicConfig(
            level=self.level,
            format=self.fmt,
            handlers=[logging.StreamHandler(sys.stdout)],
        )
