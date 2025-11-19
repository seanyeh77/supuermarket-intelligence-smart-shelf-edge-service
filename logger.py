import logging

class ApplicationLogger:
    """
    Logger class to handle logging setup for the application.
    """

    def __init__(self, name="gaze_tracker", level=logging.INFO):
        self.logger :logging.Logger = logging.getLogger(name)
        self.logger.setLevel(level)
        ch = logging.StreamHandler()
        ch.setLevel(level)
        formatter = logging.Formatter(
            "[%(asctime)s] [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
        )
        ch.setFormatter(formatter)
        self.logger.addHandler(ch)

    def get_logger(self) -> logging.Logger:
        return self.logger
