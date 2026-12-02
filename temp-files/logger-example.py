import json
import logging
from logging.handlers import RotatingFileHandler


class StructuredFormatter(logging.Formatter):
	def format(self, record):
		data = {
			"timestamp": self.formatTime(record),
			"logger": record.name,
			"level": record.levelname,
			"function": record.funcName,
			"line": record.lineno,
			"message": record.getMessage(),
		}
		standard_fields = logging.makeLogRecord({}).__dict__
		for key, value in record.__dict__.items():
			if key not in standard_fields and key not in ("message", "asctime"):
				data[key] = value
		if record.exc_info:
			data["exception"] = self.formatException(record.exc_info)
		if record.stack_info:
			data["stack"] = self.formatStack(record.stack_info)
		return json.dumps(data, default=str)


def getlogger(name="example", log_file="example.log", level=logging.DEBUG):
	"""Create a structured logger with console output and a rotating log file."""
	logger = logging.getLogger(name)
	logger.setLevel(level)
	logger.propagate = False

	# Avoid duplicate messages if the function is called more than once.
	for handler in logger.handlers[:]:
		logger.removeHandler(handler)
		handler.close()

	formatter = StructuredFormatter()
	console = logging.StreamHandler()
	console.setLevel(logging.INFO)
	console.setFormatter(formatter)

	file_handler = RotatingFileHandler(
		log_file, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
	)
	file_handler.setLevel(logging.DEBUG)
	file_handler.setFormatter(formatter)

	logger.addHandler(console)
	logger.addHandler(file_handler)
	return logger


def run_examples():
	logger = getlogger()
	logger.debug("Debug details: value=%s", 42)
	logger.info("The application started", extra={"event": "application_started"})
	logger.warning("This is a warning")
	logger.error("An error occurred")
	logger.critical("A critical event occurred")

	try:
		z = 0
		y = 25
		k = y / z
	except ZeroDivisionError:
		logger.exception("An exception occurred")

	logger.info("Example with stack information", stack_info=True)


if __name__ == "__main__":
	run_examples()
