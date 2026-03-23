"""
Centralised logger factory. Every agent imports get_logger() rather than
calling logging.getLogger() directly, so the masking filter is always applied.
"""

from __future__ import annotations

import logging
import sys

from utils.masker import MaskingFilter, SensitiveMasker

_configured = False


def configure_logging(
    masker: SensitiveMasker | None = None,
    level: int = logging.INFO,
) -> None:
    global _configured
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(name)s — %(message)s")
    )
    if masker:
        handler.addFilter(MaskingFilter(masker))
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)
    _configured = True


def get_logger(name: str) -> logging.Logger:
    if not _configured:
        configure_logging()
    return logging.getLogger(name)
