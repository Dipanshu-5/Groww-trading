import os
import unittest
from unittest.mock import patch

import app


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.client = app.app.test_client()

    def test_homepage_loads_without_credentials(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"EMA crossover lab", response.data)

    def test_account_explains_missing_credentials(self):
        with patch.dict(os.environ, {"GROWW_API_KEY": "", "GROWW_TOTP_SECRET": ""}):
            response = self.client.get("/account")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Configure Groww credentials", response.data)

    def test_account_displays_mocked_groww_data(self):
        profile = {
            "vendor_user_id": "test-user",
            "ucc": "TEST123",
            "nse_enabled": True,
            "bse_enabled": True,
            "ddpi_enabled": False,
            "active_segments": ["CASH"],
        }
        funds = {
            "clear_cash": 1234.5,
            "net_margin_used": 12.0,
            "collateral_available": 0,
            "equity_margin_details": {"cnc_balance_available": 1200},
            "fno_margin_details": {},
        }

        with (
            patch.dict(os.environ, {"GROWW_API_KEY": "test-key", "GROWW_TOTP_SECRET": "test-secret"}),
            patch("app.pyotp.TOTP") as totp,
            patch("app.GrowwAPI") as groww_api,
        ):
            totp.return_value.now.return_value = "123456"
            groww_api.get_access_token.return_value = "test-access-token"
            groww_api.return_value.get_user_profile.return_value = profile
            groww_api.return_value.get_available_margin_details.return_value = funds

            response = self.client.get("/account")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"TEST123", response.data)
        self.assertIn(b"1234.5", response.data)
        groww_api.get_access_token.assert_called_once_with(api_key="test-key", totp="123456")

    def test_preview_backtest_and_filters(self):
        response = self.client.get("/api/backtest?outcome=winners")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertTrue(payload["trades"])
        self.assertTrue(all(trade["net_pnl"] > 0 for trade in payload["trades"]))

    def test_live_trading_is_locked(self):
        response = self.client.post("/api/live/arm")

        self.assertEqual(response.status_code, 403)
        self.assertFalse(response.get_json()["armed"])


if __name__ == "__main__":
    unittest.main()