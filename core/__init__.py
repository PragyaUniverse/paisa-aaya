"""Paisa Aaya core logic: bank alert parsing and screenshot-to-credit matching.

This is the reference implementation of the logic the Android app runs on-device.
It has no network access and no third-party dependencies.
"""

from .parser import Credit, parse_bank_alert, is_trusted_sender
from .matcher import ScreenClaim, Verdict, Result, extract_claim, verify, CreditStore

__all__ = [
    "Credit", "parse_bank_alert", "is_trusted_sender",
    "ScreenClaim", "Verdict", "Result", "extract_claim", "verify", "CreditStore",
]
