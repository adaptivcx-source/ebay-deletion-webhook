"""
eBay Marketplace Account Deletion Webhook
-----------------------------------------
eBay requires all Developer Program apps to host a public HTTPS endpoint
that receives MARKETPLACE_ACCOUNT_DELETION notifications.

GET  /ebay-deletion  — eBay sends a challenge_code to verify you own this URL
POST /ebay-deletion  — eBay sends deletion payloads; we acknowledge with 204

Environment variables (set in Render dashboard):
    VERIFICATION_TOKEN  — the token you create in the eBay Developer Portal
                          (32–80 characters, keep secret)
    ENDPOINT_URL        — the full public URL of THIS endpoint, e.g.
                          https://your-app.onrender.com/ebay-deletion
"""

import hashlib
import json
import logging
import os
from datetime import datetime, timezone

from flask import Flask, jsonify, request

app = Flask(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

VERIFICATION_TOKEN = os.environ.get("VERIFICATION_TOKEN", "")
ENDPOINT_URL       = os.environ.get("ENDPOINT_URL", "")


# ---------------------------------------------------------------------------
# Health check — lets Render know the service is alive
# ---------------------------------------------------------------------------
@app.route("/", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "eBay deletion webhook"}), 200


# ---------------------------------------------------------------------------
# Main endpoint
# ---------------------------------------------------------------------------
@app.route("/ebay-deletion", methods=["GET", "POST"])
def ebay_deletion():

    # ── GET: eBay challenge/validation ──────────────────────────────────────
    if request.method == "GET":
        challenge_code = request.args.get("challenge_code", "")
        if not challenge_code:
            log.warning("GET /ebay-deletion called without challenge_code")
            return jsonify({"error": "missing challenge_code"}), 400

        if not VERIFICATION_TOKEN or not ENDPOINT_URL:
            log.error("VERIFICATION_TOKEN or ENDPOINT_URL env var not set")
            return jsonify({"error": "server misconfigured"}), 500

        # eBay spec: SHA-256( challenge_code + verification_token + endpoint_url )
        # Concatenate in exactly this order, no separator, UTF-8 encoded
        raw = challenge_code + VERIFICATION_TOKEN + ENDPOINT_URL
        challenge_response = hashlib.sha256(raw.encode("utf-8")).hexdigest()

        log.info("Challenge validated successfully")
        # Must return exactly this JSON with Content-Type: application/json
        return jsonify({"challengeResponse": challenge_response}), 200

    # ── POST: actual deletion notification ──────────────────────────────────
    if request.method == "POST":
        try:
            payload = request.get_json(force=True, silent=True) or {}
            username = (payload.get("notification", {})
                               .get("data", {})
                               .get("username", "unknown"))
            user_id  = (payload.get("notification", {})
                               .get("data", {})
                               .get("userId", "unknown"))
            log.info(
                "Deletion notification received | userId=%s username=%s | %s",
                user_id, username,
                datetime.now(timezone.utc).isoformat()
            )
        except Exception as exc:
            log.error("Error parsing deletion payload: %s", exc)

        # eBay requires HTTP 204 (No Content) to acknowledge receipt
        return "", 204


# ---------------------------------------------------------------------------
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)
