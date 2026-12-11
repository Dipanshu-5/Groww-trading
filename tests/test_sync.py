import unittest
from unittest.mock import patch
from datetime import datetime

import groww_sync


class SyncTests(unittest.TestCase):
    def test_sync_chunks_and_upserts_candles(self):
        client = type("Client", (), {
            "EXCHANGE_NSE": "NSE", "SEGMENT_CASH": "CASH", "CANDLE_INTERVAL_MIN_1": "1minute",
            "get_historical_candles": lambda self, **kwargs: {"candles": [[kwargs["start_time"], 1, 2, 0.5, 1.5, 10]]},
        })()
        with patch("groww_sync.db.upsert_candles", return_value=1) as upsert:
            result = groww_sync.sync_nifty_1m(datetime(2026, 1, 1), datetime(2026, 2, 1), client)
        self.assertEqual(result["chunks"], 2)
        self.assertEqual(result["rows"], 2)
        self.assertEqual(upsert.call_count, 2)


if __name__ == "__main__":
    unittest.main()