import unittest
from datetime import datetime, timedelta

from core import CreditStore, Verdict, extract_claim, is_trusted_sender, parse_bank_alert
from core.matcher import confirm_sale, verify

NOW = datetime(2026, 12, 15, 14, 30)

GENUINE = "Rs.250.00 credited to A/c XX1234 on 15-12-26 by UPI Ref No 434512345678. -HDFC Bank"
FAKE_FROM_NUMBER = "Rs.250.00 credited to A/c XX1234 by UPI Ref No 434512345678."


def store_with(*alerts):
    s = CreditStore()
    for text, sender, at in alerts:
        c = parse_bank_alert(text, sender, at)
        if c:
            s.add(c)
    return s


class SenderTests(unittest.TestCase):
    def test_bank_header_trusted(self):
        self.assertTrue(is_trusted_sender("VM-HDFCBK"))
        self.assertTrue(is_trusted_sender("AX-SBIUPI-S"))

    def test_phone_number_rejected(self):
        self.assertFalse(is_trusted_sender("+919876543210"))

    def test_unknown_header_rejected(self):
        self.assertFalse(is_trusted_sender("XX-FAKEPAY"))


class ParserTests(unittest.TestCase):
    def test_genuine_credit(self):
        c = parse_bank_alert(GENUINE, "VM-HDFCBK", NOW)
        self.assertEqual(c.amount, 250.0)
        self.assertEqual(c.ref, "434512345678")

    def test_spoofed_sms_from_number_ignored(self):
        self.assertIsNone(parse_bank_alert(FAKE_FROM_NUMBER, "+919876543210", NOW))

    def test_debit_ignored(self):
        self.assertIsNone(parse_bank_alert("Rs.250 debited from A/c XX1234 UPI Ref 434512345678", "VM-HDFCBK", NOW))

    def test_comma_amount(self):
        c = parse_bank_alert("Your a/c is credited with Rs 1,250.50 UPI Ref No 111122223333", "AX-ICICIB", NOW)
        self.assertEqual(c.amount, 1250.50)


class VerifyTests(unittest.TestCase):
    def setUp(self):
        self.store = store_with((GENUINE, "VM-HDFCBK", NOW - timedelta(minutes=1)))

    def test_real_payment_verified(self):
        claim = extract_claim("Payment successful\n₹250\nUPI transaction ID 434512345678")
        self.assertEqual(verify(claim, self.store, NOW).verdict, Verdict.VERIFIED)

    def test_fake_screenshot_not_received(self):
        claim = extract_claim("Payment successful\n₹500\nUPI transaction ID 999988887777")
        self.assertEqual(verify(claim, self.store, NOW).verdict, Verdict.NOT_RECEIVED_YET)

    def test_fake_with_spoofed_sms_not_trusted(self):
        s = store_with((FAKE_FROM_NUMBER, "+919876543210", NOW))
        claim = extract_claim("₹250 UPI transaction ID 434512345678")
        self.assertEqual(verify(claim, s, NOW).verdict, Verdict.NOT_RECEIVED_YET)

    def test_amount_changed_on_screen(self):
        claim = extract_claim("₹2500\nUPI transaction ID 434512345678")
        self.assertEqual(verify(claim, self.store, NOW).verdict, Verdict.AMOUNT_MISMATCH)

    def test_replayed_real_screenshot_blocked(self):
        claim = extract_claim("₹250\nUPI transaction ID 434512345678")
        first = verify(claim, self.store, NOW)
        confirm_sale(first, self.store)
        second = verify(claim, self.store, NOW)
        self.assertEqual(first.verdict, Verdict.VERIFIED)
        self.assertEqual(second.verdict, Verdict.ALREADY_USED)

    def test_unreadable_reference_is_only_possible(self):
        claim = extract_claim("Payment successful ₹250")
        self.assertEqual(verify(claim, self.store, NOW).verdict, Verdict.POSSIBLE)

    def test_old_credit_not_reused_without_reference(self):
        s = store_with((GENUINE, "VM-HDFCBK", NOW - timedelta(hours=3)))
        claim = extract_claim("Payment successful ₹250")
        self.assertEqual(verify(claim, s, NOW).verdict, Verdict.NOT_RECEIVED_YET)

    def test_refund_guard_no_credit(self):
        # Customer says "I sent money by mistake, return it": nothing was received.
        empty = CreditStore()
        claim = extract_claim("Sent ₹800 UPI transaction ID 123123123123")
        self.assertEqual(verify(claim, empty, NOW).verdict, Verdict.NOT_RECEIVED_YET)


if __name__ == "__main__":
    unittest.main()
