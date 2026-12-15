"""Parse bank credit alerts (SMS or app notifications) into structured credits."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

# Genuine bank SMS use a header like "VM-HDFCBK" or "AX-SBIUPI-S", not a phone number.
# The Android app also accepts notifications from installed bank/UPI app package names.
_HEADER = re.compile(r"^[A-Z]{2}-[A-Z0-9]{3,8}(-[A-Z])?$")

# Short names a header must contain to count as a bank we know. Extend per region.
TRUSTED_BANK_TAGS = (
    "HDFC", "SBI", "ICICI", "AXIS", "KOTAK", "PNB", "BOB", "CANBNK", "UNION",
    "IDFC", "YESBNK", "INDUS", "FEDBNK", "PAYTM", "AIRBNK", "IPPB",
)

_CREDIT_WORDS = re.compile(r"\b(credited|received|deposited|cr)\b", re.I)
_DEBIT_WORDS = re.compile(r"\b(debited|withdrawn|sent|paid|dr)\b", re.I)
_AMOUNT = re.compile(r"(?:rs\.?|inr|₹)\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)", re.I)
_REF = re.compile(r"(?:upi\s*ref(?:erence)?(?:\s*(?:no|number))?|utr|rrn|ref\s*no)\W{0,3}(\d{12})", re.I)
_BARE_REF = re.compile(r"\b(\d{12})\b")


@dataclass(frozen=True)
class Credit:
    """A real incoming payment, as reported by the bank."""
    amount: float
    ref: Optional[str]          # 12-digit UPI reference, if the alert carried one
    received_at: datetime       # phone time when the alert arrived (not editable by the payer)
    sender: str
    raw: str


def is_trusted_sender(sender: str) -> bool:
    """True only for a bank-style header that names a bank we know.

    A plain phone number, or a header from an unknown name, is rejected so a
    customer cannot send a fake "credited" text to the shopkeeper's phone.
    """
    s = sender.strip().upper()
    if not _HEADER.match(s):
        return False
    return any(tag in s for tag in TRUSTED_BANK_TAGS)


def parse_bank_alert(text: str, sender: str, received_at: datetime) -> Optional[Credit]:
    """Return a Credit if the alert is a trusted incoming payment, else None."""
    if not is_trusted_sender(sender):
        return None
    if _DEBIT_WORDS.search(text) and not _CREDIT_WORDS.search(text):
        return None
    if not _CREDIT_WORDS.search(text):
        return None
    m = _AMOUNT.search(text)
    if not m:
        return None
    amount = float(m.group(1).replace(",", ""))
    ref_match = _REF.search(text) or _BARE_REF.search(text)
    ref = ref_match.group(1) if ref_match else None
    return Credit(amount=amount, ref=ref, received_at=received_at, sender=sender.strip().upper(), raw=text)
