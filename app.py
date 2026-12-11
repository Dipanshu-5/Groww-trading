from __future__ import annotations

import os
from datetime import datetime, timedelta

import pyotp
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from growwapi import GrowwAPI

import db
import groww_sync

load_dotenv()


def demo_run() -> dict:
    trades = []
    base = datetime(2026, 1, 5, 9, 45)
    examples = [("CE", 148.2, 166.4, "OPPOSITE_CROSS"), ("PE", 132.5, 119.8, "EOD_SQUAREOFF"), ("CE", 94.0, 81.2, "OPPOSITE_CROSS"), ("PE", 177.6, 202.3, "OPPOSITE_CROSS"), ("CE", 108.4, 101.1, "EOD_SQUAREOFF"), ("PE", 215.2, 187.4, "OPPOSITE_CROSS")]
    for index, (direction, entry, exit_price, reason) in enumerate(examples, 1):
        entry_time = base + timedelta(days=index - 1, minutes=index * 5)
        exit_time = entry_time + timedelta(minutes=30 + index * 5)
        quantity = 65
        raw_gross = (exit_price - entry) * quantity
        if direction == "PE" and index % 2 == 0:
            raw_gross *= -1
        charges = {"brokerage": 40.0, "stt": 7.0 + index, "exchange": 8.0, "sebi": 0.1, "stamp_duty": 1.8, "gst": 8.9, "total": 65.8 + index}
        slippage = 18.5 + index
        net = raw_gross - slippage - charges["total"]
        candles = []
        for offset in range(-8, 41):
            timestamp = entry_time + timedelta(minutes=offset)
            spot = 23000 + offset * (1 if direction == "CE" else -1) + index * 13
            candles.append({"time": int(timestamp.timestamp()), "open": spot, "high": spot + 8, "low": spot - 7, "close": spot + 2, "ema9": spot - 6, "ema21": spot - 8})
        trades.append({
            "id": index, "trade_date": entry_time.strftime("%Y-%m-%d"), "direction": direction,
            "cross_number": (index % 3) + 1, "entry_time": entry_time.isoformat(), "exit_time": exit_time.isoformat(),
            "spot_entry": 23000 + index * 13, "spot_exit": 23035 + index * 9,
            "option_symbol": f"NIFTY26JAN{23000 + index * 50}{direction}", "option_entry": entry,
            "option_exit": exit_price, "expiry_date": "2026-01-29", "dte": 24 - index,
            "exit_reason": reason, "execution_mode": "SIGNAL_CLOSE" if index % 2 else "NEXT_OPEN",
            "gross_pnl": round(raw_gross, 2), "slippage_cost": slippage, "charges": charges,
            "net_pnl": round(net, 2), "is_whipsaw": index in (3, 5), "candles": candles,
        })
    net_values = [trade["net_pnl"] for trade in trades]
    winners = [value for value in net_values if value > 0]
    losers = [abs(value) for value in net_values if value < 0]
    return {"id": "preview", "parameters": {"timeframe": 5, "start_time": "09:30", "cutoff_time": "14:30", "data_status": "preview"}, "metrics": {
        "trades": len(trades), "win_rate": len(winners) / len(trades) * 100, "gross_pnl": sum(t["gross_pnl"] for t in trades),
        "net_pnl": sum(net_values), "profit_factor": sum(winners) / sum(losers), "payoff_ratio": sum(winners) / len(winners) / (sum(losers) / len(losers)),
        "expectancy": sum(net_values) / len(trades), "max_drawdown": 0.0, "max_drawdown_pct": 0.0,
    }, "no_trade_days": [], "trades": trades}


def create_app():
    app = Flask(__name__)
    db.init_db()

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/account")
    def account():
        api_key = os.getenv("GROWW_API_KEY")
        totp_secret = os.getenv("GROWW_TOTP_SECRET")
        if not api_key or not totp_secret:
            return render_template("index.html", error="Configure Groww credentials in .env before connecting.")
        try:
            token = GrowwAPI.get_access_token(api_key=api_key, totp=pyotp.TOTP(totp_secret).now())
            client = GrowwAPI(token)
            return jsonify({"profile": client.get_user_profile(), "funds": client.get_available_margin_details()})
        except Exception:
            return jsonify({"error": "Groww connection failed. Check credentials and API subscription."}), 502

    @app.get("/backtest")
    def backtest():
        return render_template("index.html")

    @app.get("/api/backtest")
    def backtest_data():
        result = db.latest_run() or demo_run()
        mode = request.args.get("mode", "all")
        outcome = request.args.get("outcome", "all")
        if mode != "all":
            result["trades"] = [trade for trade in result["trades"] if trade["execution_mode"].lower() == mode.lower()]
        if outcome == "winners":
            result["trades"] = [trade for trade in result["trades"] if trade["net_pnl"] > 0]
        elif outcome == "losers":
            result["trades"] = [trade for trade in result["trades"] if trade["net_pnl"] <= 0]
        return jsonify(result)

    @app.post("/api/live/arm")
    def arm_live():
        return jsonify({"armed": False, "error": "Live trading is intentionally disabled until broker-order safeguards are configured."}), 403

    @app.post("/api/sync-data")
    def sync_data():
        try:
            end = datetime.now()
            start = end - timedelta(days=30)
            result = groww_sync.sync_nifty_1m(start, end)
            return jsonify({"status": "complete", **result})
        except Exception as error:
            return jsonify({"status": "error", "message": str(error)}), 400

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
