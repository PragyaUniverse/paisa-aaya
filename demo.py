"""Run a small scripted demo of the core logic in the terminal: python3 demo.py"""

from datetime import datetime, timedelta

from core import CreditStore, extract_claim, parse_bank_alert
from core.matcher import confirm_sale, verify

now = datetime(2026, 12, 15, 14, 30)
store = CreditStore()

print("1) Bank alert arrives on the shopkeeper's phone")
credit = parse_bank_alert(
    "Rs.250.00 credited to A/c XX1234 on 15-12-26 by UPI Ref No 434512345678. -HDFC Bank",
    "VM-HDFCBK", now - timedelta(minutes=1))
store.add(credit)
print(f"   Announce: Rs {credit.amount:g} received\n")

cases = [
    ("2) Customer shows a REAL payment screen", "Payment successful\n₹250\nUPI transaction ID 434512345678"),
    ("3) Same screenshot shown again (replay)", "Payment successful\n₹250\nUPI transaction ID 434512345678"),
    ("4) Customer shows a FAKE screen", "Payment successful\n₹500\nUPI transaction ID 999988887777"),
]
for title, ocr in cases:
    result = verify(extract_claim(ocr), store, now)
    print(title)
    print(f"   {result.verdict.value}: {result.message}\n")
    confirm_sale(result, store)
