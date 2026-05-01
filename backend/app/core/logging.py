import logging
import sys
from typing import Optional
from datetime import datetime
from pathlib import Path

from app.config import settings

_loggers: dict = {}
_initialized: bool = False

LOG_FORMAT = (
    "%(asctime)s | %(levelname)-8s | %(name)-20s | "
    "%(process)d:%(thread)d | %(message)s"
)


def setup_logging(
    log_level: Optional[str] = None,
    log_to_file: bool = True,
    log_dir: Optional[str] = None
) -> logging.Logger:
    global _initialized
    
    if _initialized:
        return logging.getLogger("neuro_therapy")
    
    log_level = log_level or "INFO"
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)
    
    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)
    
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(numeric_level)
    console_formatter = logging.Formatter(LOG_FORMAT)
    console_handler.setFormatter(console_formatter)
    root_logger.addHandler(console_handler)
    
    if log_to_file:
        log_dir = log_dir or "./logs"
        log_path = Path(log_dir)
        log_path.mkdir(parents=True, exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d")
        log_file = log_path / f"neuro_therapy_{timestamp}.log"
        
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(numeric_level)
        file_handler.setFormatter(console_formatter)
        root_logger.addHandler(file_handler)
    
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("uvicorn.error").setLevel(logging.WARNING)
    
    _initialized = True
    logger = logging.getLogger("neuro_therapy")
    logger.info(f"Logging initialized. Level: {log_level}, Project: {settings.PROJECT_NAME}")
    
    return logger


def get_logger(name: str = "neuro_therapy") -> logging.Logger:
    if not _initialized:
        setup_logging()
    
    if name not in _loggers:
        logger = logging.getLogger(name)
        _loggers[name] = logger
        return logger
    
    return _loggers[name]
