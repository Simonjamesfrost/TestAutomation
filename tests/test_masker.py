"""Tests for utils/masker.py"""

import logging
import pytest
from utils.masker import SensitiveMasker, MaskingFilter

_REDACTED = "***REDACTED***"


def test_masks_single_secret():
    m = SensitiveMasker(["supersecret"])
    assert m.mask("password is supersecret here") == f"password is {_REDACTED} here"


def test_masks_multiple_secrets():
    m = SensitiveMasker(["alice", "p4ssw0rd"])
    result = m.mask("user=alice pass=p4ssw0rd")
    assert "alice" not in result
    assert "p4ssw0rd" not in result


def test_empty_secret_ignored():
    m = SensitiveMasker(["", "real_secret"])
    result = m.mask("real_secret is here")
    assert _REDACTED in result
    # Empty string would corrupt all output if not filtered
    assert result != _REDACTED * len(result)


def test_add_secret():
    m = SensitiveMasker(["first"])
    m.add_secret("second")
    assert m.mask("first and second") == f"{_REDACTED} and {_REDACTED}"


def test_add_duplicate_secret_not_doubled():
    m = SensitiveMasker(["same"])
    m.add_secret("same")
    # Should only replace once, not double-redact
    assert m.mask("same") == _REDACTED


def test_no_secrets_passthrough():
    m = SensitiveMasker([])
    assert m.mask("nothing to hide") == "nothing to hide"


def test_masking_filter_redacts_log_message():
    m = SensitiveMasker(["topsecret"])
    handler = logging.handlers_list = []

    class CapturingHandler(logging.Handler):
        def __init__(self):
            super().__init__()
            self.records = []
        def emit(self, record):
            self.records.append(self.format(record))

    logger = logging.getLogger("test_masking_filter")
    logger.setLevel(logging.DEBUG)
    cap = CapturingHandler()
    cap.addFilter(MaskingFilter(m))
    logger.addHandler(cap)

    logger.info("secret is topsecret")
    assert "topsecret" not in cap.records[0]
    assert _REDACTED in cap.records[0]
