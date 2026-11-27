import json
import unittest
from decimal import Decimal
from unittest.mock import patch

import price_alert


class PriceAlertTests(unittest.TestCase):
    def test_evaluate_above_threshold(self):
        triggered, reason = price_alert.evaluate(Decimal("100.01"), Decimal("100"), Decimal("NaN"))
        self.assertTrue(triggered)
        self.assertEqual(reason, "price >= 100")

    def test_evaluate_below_threshold(self):
        triggered, reason = price_alert.evaluate(Decimal("0.00000012"), Decimal("NaN"), Decimal("0.00000013"))
        self.assertTrue(triggered)
        self.assertEqual(reason, "price <= 1.3E-7")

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

    def test_fetch_price_reports_missing_market_data(self):
        response = unittest.mock.MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({"other": {"usd": 1}}).encode()
        with patch.object(price_alert.request, "urlopen", return_value=response):
            with self.assertRaisesRegex(RuntimeError, "Price unavailable"):
                price_alert.fetch_price("token", "usd", 2)


if __name__ == "__main__":
    unittest.main()
