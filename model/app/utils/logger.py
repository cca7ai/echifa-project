"""
Logging Configuration.

Uses Loguru instead of the standard logging module.

Why Loguru?
- Zero-config structured logging out of the box
- Automatic exception tracebacks with variable values
- Easy file rotation and retention
- JSON output for production (parseable by ELK/Grafana)
"""

import sys
from loguru import logger

from app.config import settings


def setup_logging():
    """Configure Loguru for the application."""
    # Remove default handler
    logger.remove()

    # Console handler with color (development)
    if settings.ENV == "development":
        logger.add(
            sys.stderr,
            level=settings.LOG_LEVEL,
            format=(
                "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
                "<level>{level: <8}</level> | "
                "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
                "<level>{message}</level>"
            ),
            colorize=True,
        )
    else:
        # JSON format for production (structured logging)
        logger.add(
            sys.stderr,
            level=settings.LOG_LEVEL,
            serialize=True,  # Output as JSON
        )

    # File handler with rotation
    logger.add(
        "logs/echifa-ml-{time:YYYY-MM-DD}.log",
        level="DEBUG",
        rotation="50 MB",
        retention="30 days",
        compression="gz",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | {message}",
    )
