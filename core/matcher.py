"""Match what a customer's screen claims against real credits from the bank."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from typing import List, Optional

from .parser import Credit

# How far back a payment may be and still count as "just now" when no reference is readable.
RECENT_WINDOW = timedelta(minutes=10)

_AMOUNT = re.compile(r"(?:rs\.?|inr|₹)\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)", re.I)
_REF = re.compile(
    r"(?:upi\s*(?:transaction|ref(?:erence)?)\s*(?:id|no|number)?|utr|rrn|ref(?:erence)?\s*(?:no|id|number)?)\W{0,3}(\d{12})",
    re.I,
)
_BARE_REF = re.compile(r"\b(\d{12})\b")


class Verdict(str, Enum):
    VERIFIED = "VERIFIED"                    # green: amount and reference match a real credit
    ALREADY_USED = "ALREADY_USED"            # red: that real credit was already used for an earlier sale
    AMOUNT_MISMATCH = "AMOUNT_MISMATCH"      # red: reference exists but the amount is different
    POSSIBLE = "POSSIBLE"                    # amber: amount matches a recent credit, reference unreadable
    NOT_RECEIVED_YET = "NOT_RECEIVED_YET"    # red: nothing matches; may be a delay, check bank app


@dataclass(frozen=True)
class ScreenClaim:
    """What the customer's screen says, after OCR."""
    amount: Optional[float]
    ref: Optional[str]


@dataclass(frozen=True)
class Result:
    verdict: Verdict
    message: str
    credit: Optional[Credit] = None


def extract_claim(ocr_text: str) -> ScreenClaim:
    """Pull the amount and 12-digit reference out of OCR text from a payment screen."""
    a = _AMOUNT.search(ocr_text)
    amount = float(a.group(1).replace(",", "")) if a else None
    r = _REF.search(ocr_text) or _BARE_REF.search(ocr_text)
    return ScreenClaim(amount=amount, ref=r.group(1) if r else None)


class CreditStore:
    """In-memory list of real credits and which ones have already been used for a sale.

    The Android app keeps the same data in an encrypted local database.
    """

    def __init__(self) -> None:
        self._credits: List[Credit] = []
        self._used: set[int] = set()  # indexes into _credits

    def add(self, credit: Credit) -> None:
        self._credits.append(credit)

    def credits(self) -> List[Credit]:
        return list(self._credits)

    def _find_ref(self, ref: str) -> Optional[int]:
        for i, c in enumerate(self._credits):
            if c.ref == ref:
                return i
        return None

    def _find_recent(self, amount: float, now: datetime) -> Optional[int]:
        best: Optional[int] = None
        for i, c in enumerate(self._credits):
            if i in self._used:
                continue
            if abs(c.amount - amount) < 0.005 and timedelta(0) <= now - c.received_at <= RECENT_WINDOW:
                if best is None or c.received_at > self._credits[best].received_at:
                    best = i
        return best

    def mark_used(self, credit: Credit) -> None:
        for i, c in enumerate(self._credits):
            if c is credit:
                self._used.add(i)

    def is_used(self, credit: Credit) -> bool:
        return any(c is credit and i in self._used for i, c in enumerate(self._credits))


def verify(claim: ScreenClaim, store: CreditStore, now: datetime) -> Result:
    """Decide whether the customer's screen matches a real, unused credit.

    Only a credit the bank reported can ever produce VERIFIED. The screen is never trusted on its own.
    """
    if claim.ref:
        i = store._find_ref(claim.ref)
        if i is not None:
            credit = store._credits[i]
            if claim.amount is not None and abs(credit.amount - claim.amount) >= 0.005:
                return Result(Verdict.AMOUNT_MISMATCH,
                              f"Reference matches but the bank shows Rs {credit.amount:g}, not Rs {claim.amount:g}.", credit)
            if i in store._used:
                return Result(Verdict.ALREADY_USED,
                              "This payment was already used for an earlier sale. Do not hand over goods.", credit)
            return Result(Verdict.VERIFIED, f"Rs {credit.amount:g} received. Safe to hand over.", credit)

    if claim.amount is not None:
        i = store._find_recent(claim.amount, now)
        if i is not None:
            return Result(Verdict.POSSIBLE,
                          f"A recent Rs {claim.amount:g} credit exists but the reference could not be read. Check your bank app.",
                          store._credits[i])

    return Result(Verdict.NOT_RECEIVED_YET,
                  "No matching payment received. Wait a moment and check your bank app before handing over goods.")


def confirm_sale(result: Result, store: CreditStore) -> None:
    """Mark a verified credit as used once the shopkeeper completes the sale."""
    if result.verdict in (Verdict.VERIFIED, Verdict.POSSIBLE) and result.credit is not None:
        store.mark_used(result.credit)
