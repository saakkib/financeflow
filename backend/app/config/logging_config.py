"""Structured JSON-friendly logging configuration for FinanceFlow."""

import logging
import sys


def configure_logging(level: str = "INFO") -> logging.Logger:
    """Configure root logger with structured operational formatting."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    root_logger = logging.getLogger("financeflow")
    root_logger.setLevel(numeric_level)

    if not root_logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(formatter)
        root_logger.addHandler(handler)

    return root_logger


def get_logger(name: str) -> logging.Logger:
    """Return a child logger under the financeflow namespace."""
    return logging.getLogger(f"financeflow.{name}")
