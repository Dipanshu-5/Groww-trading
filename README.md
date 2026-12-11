# Orbit / NIFTY EMA Lab

Local Flask backtest and trade-audit workspace for a 9/21 EMA crossover on
NIFTY. The current build is paper-first: live broker order placement is locked.

## Run on Windows

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000.

Copy `.env.example` to `.env` and set `GROWW_API_KEY`, `GROWW_TOTP_SECRET`, and
`DATABASE_URL`. PostgreSQL 18 is now supported directly. Create the database
once from PowerShell; PostgreSQL will ask for the password you chose during
installation:

```powershell
& 'C:\Program Files\PostgreSQL\18\bin\createdb.exe' -h localhost -U postgres groww_trading
```

Then set this in `.env`, replacing only the placeholder locally:

```text
DATABASE_URL=postgresql://postgres:YOUR_POSTGRES_PASSWORD@localhost:5432/groww_trading
```

The app creates its tables automatically on startup. If PostgreSQL is not
configured, the default remains local SQLite (`groww_trading.sqlite3`).
Never paste credentials into chat or commit `.env`.

## Current functionality

- 5m, 15m, and 30m dashboard filters with a 09:15-anchored strategy engine.
- Strict 9/21 EMA crossover and exact-tie handling.
- Signal-close and next-open execution modes represented in the audit model.
- 0.5% premium slippage plus fixed points, 0.05 tick handling, brokerage,
  STT, exchange fee, SEBI fee, stamp duty, GST, gross/net PnL, and metrics.
- Scrollable trade list, keyboard up/down navigation, candlestick/EMA audit
  chart, entry/exit markers, metadata, costs, and dark/light themes.
- TOTP Groww client and chunked NIFTY 1-minute sync via the **Sync data** button.
  Groww limits historical 1-minute backtesting requests to 30 days per call;
  the sync layer chunks requests accordingly.
- Preview data is shown until a successful Groww sync. The live arm endpoint
  returns `403` by design until order safeguards are implemented and reviewed.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

All tests use synthetic candles or mocked Groww responses. They do not place
orders or call the broker.
