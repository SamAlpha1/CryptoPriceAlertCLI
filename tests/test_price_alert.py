import json
import os
import sys
import unittest
from decimal import Decimal
from unittest.mock import patch

import price_alert


class PriceAlertTests(unittest.TestCase):

    def test_fetch_price_rejects_nonpositive_and_nonfinite_values(self):
        for raw in (b'{"token":{"usd":0}}', b'{"token":{"usd":-1}}', b'{"token":{"usd":NaN}}', b'{"token":{"usd":Infinity}}'):
            response = unittest.mock.MagicMock()
            response.__enter__.return_value.read.return_value = raw
            with patch.object(price_alert.request, "urlopen", return_value=response):
                with self.subTest(raw=raw), self.assertRaisesRegex((RuntimeError, ValueError), "Price unavailable|positive"):
                    price_alert.fetch_price("token", "usd", 2)

    def test_fetch_price_rejects_invalid_timeout_and_identifiers(self):
        for timeout in (0, -1, float("nan"), float("inf"), True):
            with self.subTest(timeout=timeout), self.assertRaisesRegex(ValueError, "timeout"):
                price_alert.fetch_price("token", "usd", timeout)
        with self.assertRaisesRegex(ValueError, "non-empty"):
            price_alert.fetch_price("", "usd", 2)

    def test_decimal_argument_returns_argparse_error_for_invalid_input(self):
        import argparse
        with self.assertRaisesRegex(argparse.ArgumentTypeError, "valid decimal"):
            price_alert.decimal_argument("not-a-number")

    def test_decimal_environment_reports_invalid_configuration(self):
        with patch.dict(os.environ, {"ALERT_ABOVE": "not-a-number"}):
            with patch.object(sys, "argv", ["price_alert.py"]):
                with self.assertRaisesRegex(SystemExit, "ALERT_ABOVE"):
                    price_alert.parse_args()

    def test_fetch_price_trims_identifiers_before_request(self):
        response = unittest.mock.MagicMock()
        response.__enter__.return_value.read.return_value = b'{"bitcoin":{"usd":42}}'
        with patch.object(price_alert.request, "urlopen", return_value=response) as request_mock:
            self.assertEqual(price_alert.fetch_price(" bitcoin ", " usd ", 2), Decimal("42"))
        self.assertIn("ids=bitcoin", request_mock.call_args.args[0].full_url)
        self.assertIn("vs_currencies=usd", request_mock.call_args.args[0].full_url)

    def test_evaluate_above_threshold(self):
        triggered, reason = price_alert.evaluate(Decimal("100.01"), Decimal("100"), Decimal("NaN"))
        self.assertTrue(triggered)
        self.assertEqual(reason, "price >= 100")

    def test_evaluate_below_threshold(self):
        triggered, reason = price_alert.evaluate(Decimal("0.00000012"), Decimal("NaN"), Decimal("0.00000013"))
        self.assertTrue(triggered)
        self.assertEqual(reason, "price <= 1.3E-7")

    def test_main_rejects_overlapping_thresholds(self):
        from argparse import Namespace
        args = Namespace(
            interval=60, timeout=10, above=Decimal("100"),
            below=Decimal("100"), coin="bitcoin", currency="usd",
            watch=False, json=False,
        )
        with patch.object(price_alert, "parse_args", return_value=args):
            with self.assertRaisesRegex(SystemExit, "--below must be lower"):
                price_alert.main()

    def test_watch_requires_at_least_one_threshold(self):
        from argparse import Namespace
        args = Namespace(
            interval=60, timeout=10, above=Decimal("NaN"),
            below=Decimal("NaN"), coin="bitcoin", currency="usd",
            watch=True, json=False,
        )
        with patch.object(price_alert, "parse_args", return_value=args):
            with self.assertRaisesRegex(SystemExit, "--watch requires at least one"):
                price_alert.main()

    def test_no_threshold_does_not_trigger(self):
        self.assertEqual(
            price_alert.evaluate(Decimal("12.5"), Decimal("NaN"), Decimal("NaN")),
            (False, ""),
        )

    def test_fetch_price_preserves_small_decimal(self):
        response = unittest.mock.MagicMock()
        response.__enter__.return_value.read.return_value = b'{"token":{"usd":0.000000000000000123}}'
        with patch.object(price_alert.request, "urlopen", return_value=response):
            value = price_alert.fetch_price("token", "usd", 2)
        self.assertEqual(value, Decimal("0.000000000000000123"))

    def test_fetch_price_reports_network_failures_without_traceback_details(self):
        with patch.object(price_alert.request, "urlopen", side_effect=OSError("socket details")):
            with self.assertRaisesRegex(RuntimeError, "Price API request failed"):
                price_alert.fetch_price("bitcoin", "usd", 2)

    def test_fetch_price_rejects_invalid_json_response(self):
        response = unittest.mock.MagicMock()
        response.__enter__.return_value.read.return_value = b"not-json"
        with patch.object(price_alert.request, "urlopen", return_value=response):
            with self.assertRaisesRegex(RuntimeError, "invalid JSON"):
                price_alert.fetch_price("bitcoin", "usd", 2)

    def test_fetch_price_rejects_oversized_api_response(self):
        response = unittest.mock.MagicMock()
        response.__enter__.return_value.read.return_value = b"x" * (price_alert.MAX_RESPONSE_BYTES + 1)
        with patch.object(price_alert.request, "urlopen", return_value=response):
            with self.assertRaisesRegex(RuntimeError, "1 MiB safety limit"):
                price_alert.fetch_price("bitcoin", "usd", 2)

    def test_fetch_price_reports_missing_market_data(self):
        response = unittest.mock.MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({"other": {"usd": 1}}).encode()
        with patch.object(price_alert.request, "urlopen", return_value=response):
            with self.assertRaisesRegex(RuntimeError, "Price unavailable"):
                price_alert.fetch_price("token", "usd", 2)


    def test_parse_coin_ids_trims_and_deduplicates(self):
        self.assertEqual(
            price_alert.parse_coin_ids("bitcoin", " bitcoin, ethereum,bitcoin , solana "),
            ["bitcoin", "ethereum", "solana"],
        )

    def test_parse_coin_ids_rejects_empty_entries(self):
        for raw in ("", "bitcoin,,ethereum", " , "):
            with self.subTest(raw=raw), self.assertRaisesRegex(ValueError, "--coins"):
                price_alert.parse_coin_ids("bitcoin", raw)

    def test_main_checks_every_coin_and_emits_one_json_record_per_coin(self):
        from argparse import Namespace
        from io import StringIO

        args = Namespace(
            interval=60, timeout=10, above=Decimal("100"),
            below=Decimal("NaN"), coin="bitcoin", coins="bitcoin,ethereum",
            currency="usd", watch=False, json=True,
        )
        output = StringIO()
        with patch.object(price_alert, "parse_args", return_value=args):
            with patch.object(price_alert, "fetch_price", side_effect=[Decimal("99"), Decimal("101")]) as fetch:
                with patch("sys.stdout", output):
                    self.assertEqual(price_alert.main(), 0)
        self.assertEqual([call.args[0] for call in fetch.call_args_list], ["bitcoin", "ethereum"])
        rows = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual([row["coin"] for row in rows], ["bitcoin", "ethereum"])
        self.assertEqual([row["triggered"] for row in rows], [False, True])

if __name__ == "__main__":
    unittest.main()
