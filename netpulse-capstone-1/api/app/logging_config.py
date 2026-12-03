import logging

import structlog
from structlog.contextvars import merge_contextvars
from structlog.processors import JSONRenderer, TimeStamper, format_exc_info


SENSITIVE_FIELDS = frozenset({"password", "token", "api_key", "authorization", "secret"})


def redact_sensitive_fields(logger, method_name, event_dict):
    return {
        key: "***" if isinstance(key, str) and key.lower() in SENSITIVE_FIELDS else value
        for key, value in event_dict.items()
    }


def configure_logging() -> None:
    logger = logging.getLogger("netpulse")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
    logger.propagate = False
    structlog.configure(
        processors=[
            merge_contextvars,
            structlog.stdlib.add_log_level,
            TimeStamper(fmt="iso", utc=True),
            format_exc_info,
            redact_sensitive_fields,
            JSONRenderer(),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=False,
    )