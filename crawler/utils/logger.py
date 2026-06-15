import logging
import sys

# Define logging format
LOG_FORMAT = "[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s"

def setup_logger(level: int = logging.INFO) -> None:
    """Configure root logger with standard format and handlers."""
    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    
    # Remove existing handlers to avoid duplicates
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
        
    handler = logging.StreamHandler(sys.stdout)
    formatter = logging.Formatter(LOG_FORMAT)
    handler.setFormatter(formatter)
    root_logger.addHandler(handler)

# Initialize logger on import with default INFO level
setup_logger(logging.INFO)

def get_logger(name: str) -> logging.Logger:
    """Retrieve logger instance by name."""
    return logging.getLogger(name)
