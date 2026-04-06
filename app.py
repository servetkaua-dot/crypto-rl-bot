from __future__ import annotations

import json
import os
from flask import Flask, jsonify

app = Flask(__name__)

BASE_DIR = os.path.dirname(__file__)
LOG_DIR = os.path.join(BASE_DIR, "logs")
STATE_PATH = os.path.join(LOG_DIR, "state.json")
SIGNAL_PATH = os.path.join(BASE_DIR, "signal.json")

def _load(path, default):
    if not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

@app.get("/")
def home():
    return jsonify({
        "status": "ok",
        "service": "rl-binance-render-env-bundle",
        "endpoints": ["/", "/health", "/state", "/signal"]
    })

@app.get("/health")
def health():
    return jsonify({"ok": True})

@app.get("/state")
def state():
    return jsonify(_load(STATE_PATH, {}))

@app.get("/signal")
def signal():
    return jsonify(_load(SIGNAL_PATH, {}))

if __name__ == "__main__":
    port = int(os.getenv("PORT", "10000"))
    app.run(host="0.0.0.0", port=port)
