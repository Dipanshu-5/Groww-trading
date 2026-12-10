import os

import pyotp
from dotenv import load_dotenv
from flask import Flask, render_template
from growwapi import GrowwAPI


load_dotenv()


def create_app():
    app = Flask(__name__)

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/account")
    def account():
        api_key = os.getenv("GROWW_API_KEY")
        totp_secret = os.getenv("GROWW_TOTP_SECRET")
        if not api_key or not totp_secret:
            return render_template(
                "index.html",
                error="Add GROWW_API_KEY and GROWW_TOTP_SECRET to your local .env file.",
            ), 400

        try:
            totp = pyotp.TOTP(totp_secret).now()
            access_token = GrowwAPI.get_access_token(api_key=api_key, totp=totp)
            groww = GrowwAPI(access_token)
            profile = groww.get_user_profile()
            funds = groww.get_available_margin_details()
        except Exception:
            return render_template(
                "index.html",
                error="Could not connect to Groww. Check your API credentials, TOTP secret, and API access.",
            ), 502

        return render_template("index.html", profile=profile, funds=funds)

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)