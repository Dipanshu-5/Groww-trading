import unittest
from datetime import datetime, time, timedelta

from strategy import Candle, StrategyConfig, calculate_costs, cross_signal, ema, metrics, resample_anchored, slippage_fill


class StrategyTests(unittest.TestCase):
    def test_resampling_is_anchored_at_0915(self):
        candles = [
            Candle(datetime(2026, 1, 2, 9, 15) + timedelta(minutes=index), 100 + index, 101 + index, 99 + index, 100.5 + index)
            for index in range(10)
        ]
        bars = resample_anchored(candles, 5)
        self.assertEqual([bar.timestamp.time() for bar in bars], [time(9, 15), time(9, 20)])
        self.assertEqual(bars[0].open, 100)
        self.assertEqual(bars[0].close, 104.5)

    def test_ema_warmup_and_strict_cross(self):
        values = [1, 1, 1, 2, 3]
        result = ema(values, 3)
        self.assertEqual(result[:2], [None, None])
        self.assertEqual(cross_signal(1.0, 1.0, 1.1, 1.0), "CE")
        self.assertIsNone(cross_signal(1.0, 1.0, 1.0, 1.0))

    def test_slippage_respects_tick_and_sell_floor(self):
        config = StrategyConfig(fixed_slippage_points=0)
        self.assertEqual(slippage_fill(100, "buy", config), 100.5)
        self.assertEqual(slippage_fill(0.01, "sell", config), 0.05)

    def test_costs_and_metrics_are_itemized(self):
        config = StrategyConfig()
        total, charges = calculate_costs(100, 110, 65, config)
        self.assertGreater(total, charges["brokerage"])
        self.assertAlmostEqual(charges["total"], total)
        self.assertEqual(metrics([])["trades"], 0)


if __name__ == "__main__":
    unittest.main()