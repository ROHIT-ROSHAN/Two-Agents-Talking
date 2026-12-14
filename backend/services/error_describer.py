"""Turns exceptions from Bedrock/boto/config into messages the user can act on."""

from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError

from constants.constants import (
    AWS_ERR_ACCESS_DENIED,
    AWS_ERR_MODEL_NOT_FOUND,
    AWS_ERR_THROTTLING,
    AWS_ERR_VALIDATION,
    CONFIG_PATH,
    MSG_ACCESS_DENIED,
    MSG_AWS_CLIENT_ERROR,
    MSG_AWS_ERROR,
    MSG_INVALID_REQUEST,
    MSG_MODEL_NOT_FOUND,
    MSG_NO_CREDENTIALS,
    MSG_RATE_LIMITED,
    MSG_UNEXPECTED_ERROR,
)
from services.settings import Settings


class ErrorDescriber:
    def __init__(self, settings: Settings):
        self.settings = settings

    def describe(self, exc: Exception) -> str:
        # Order matters: NoCredentialsError is a subclass of BotoCoreError.
        if isinstance(exc, ValueError):
            return str(exc)
        if isinstance(exc, NoCredentialsError):
            return MSG_NO_CREDENTIALS.format(config_path=CONFIG_PATH)
        if isinstance(exc, ClientError):
            return self._describe_client_error(exc)
        if isinstance(exc, BotoCoreError):
            return MSG_AWS_CLIENT_ERROR.format(exc=exc)
        if isinstance(exc, RuntimeError):
            return str(exc)
        return MSG_UNEXPECTED_ERROR.format(exc=exc)

    def _describe_client_error(self, exc: ClientError) -> str:
        code = exc.response["Error"]["Code"]
        msg = exc.response["Error"]["Message"]
        if code == AWS_ERR_ACCESS_DENIED:
            return MSG_ACCESS_DENIED.format(msg=msg)
        if code == AWS_ERR_MODEL_NOT_FOUND:
            return MSG_MODEL_NOT_FOUND.format(config_path=CONFIG_PATH, region=self.settings.region, msg=msg)
        if code == AWS_ERR_THROTTLING:
            return MSG_RATE_LIMITED
        if code == AWS_ERR_VALIDATION:
            return MSG_INVALID_REQUEST.format(msg=msg)
        return MSG_AWS_ERROR.format(code=code, msg=msg)
