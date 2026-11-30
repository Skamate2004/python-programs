import json
import logging

import structlog

from app.logging_config import configure_logging


def test_structlog_redacts_sensitive_fields_in_json(caplog, monkeypatch) -> None:
    app_logger = logging.getLogger("netpulse")
    monkeypatch.setattr(app_logger, "handlers", [logging.NullHandler()])
    monkeypatch.setattr(app_logger, "level", app_logger.level)
    monkeypatch.setattr(app_logger, "propagate", app_logger.propagate)
    previous_config = structlog.get_config().copy()
    try:
        configure_logging()
        monkeypatch.setattr(app_logger, "propagate", True)
        caplog.set_level(logging.INFO, logger="netpulse.demo")
        structlog.get_logger("netpulse.demo").info(
            "redaction_demo",
            token="DEMO-DO-NOT-USE",
            device_id="RTRTEST",
            PASSWORD="fake-password",
            Api_Key="fake-key",
            Authorization="fake-authorization",
            Secret="fake-secret",
            token_hint="safe-value",
        )
        event = json.loads(caplog.records[-1].getMessage())
    finally:
        structlog.configure(**previous_config)

    assert event["token"] == "***"
    assert event["device_id"] == "RTRTEST"
    assert all(event[field] == "***" for field in ("PASSWORD", "Api_Key", "Authorization", "Secret"))
    assert event["token_hint"] == "safe-value"