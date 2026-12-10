# Groww Trading Desk

A local, read-only Flask dashboard for your Groww profile and available margin.
It does not place or modify orders.

## Setup on Windows

1. Open this folder in VS Code and install the recommended Python extension.
2. Create and activate a virtual environment:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. Install dependencies:

   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

4. Copy `.env.example` to `.env`. Add your Groww TOTP token as `GROWW_API_KEY`
   and its TOTP secret as `GROWW_TOTP_SECRET`. Do not commit `.env` or share either
   value. The app does not read `keys.txt`; move the matching secret into `.env`
   yourself and keep the original file private.
5. Start the dashboard:

   ```powershell
   python app.py
   ```

6. Visit <http://127.0.0.1:5000> and select **Connect to Groww**.

The dashboard binds to loopback only. Keep API credentials in a private local
environment and do not expose this development server to the network. Groww API
access may require an active Trading API subscription and an enabled TOTP token.