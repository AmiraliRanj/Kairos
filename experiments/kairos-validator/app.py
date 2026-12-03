"""Standalone, single-process local demonstration; public key, no payments."""
import hashlib
import hmac
import re
import threading
import time

from fastapi import FastAPI, Form
from fastapi.responses import HTMLResponse

KEY = b"KAIROS-LAB-PUBLIC-KEY-NOT-A-SECRET-2026"
DEVICE = b"KAIROS-ESP32-DEMO"
INTERVAL = 30


def code_for_slot(slot: int) -> str:
    message = b"kairos-lab-v0.1\0" + DEVICE + b"\0" + slot.to_bytes(8, "big")
    digest = hmac.new(KEY, message, hashlib.sha256).digest()
    offset = digest[-1] & 15
    value = int.from_bytes(digest[offset:offset + 4], "big") & 0x7fffffff
    return f"{value % 1000:03d}"


class Validator:
    def __init__(self):
        self.failures = 0
        self.locked_until = 0.0
        self.consumed_slots = set()
        self.mutex = threading.Lock()

    def check(self, code: str, now: float) -> str:
        with self.mutex:
            if now < self.locked_until:
                return "LOCKED"
            if self.locked_until:
                self.locked_until = 0
                self.failures = 0
            if not re.fullmatch(r"[0-9]{3}", code):
                return "MALFORMED"
            slot = int(now) // INTERVAL
            if hmac.compare_digest(code_for_slot(slot), code):
                if slot in self.consumed_slots:
                    return "REPLAY"
                self.consumed_slots.add(slot)
                self.failures = 0
                return "APPROVED"
            self.failures += 1
            if self.failures >= 5:
                self.locked_until = now + 60
                return "LOCKED"
            return "INVALID"


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
validator = Validator()
MESSAGES = {"APPROVED": "Code approved.", "INVALID": "Invalid code.",
            "REPLAY": "This time slot has already been used.",
            "LOCKED": "The device is temporarily locked after failed attempts.",
            "MALFORMED": "The code must contain exactly three ASCII digits."}


def page(message: str = "") -> str:
    return f'''<!doctype html><html lang="en" dir="ltr"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Kairos Lab</title><style>
body{{font-family:Tahoma,sans-serif;background:#101823;color:#eef5f2;display:grid;place-items:center;min-height:90vh;margin:0}}
main{{background:#1b2935;padding:2rem;border-radius:20px;max-width:28rem;margin:1rem;line-height:2}}
input,button{{font:inherit;padding:.7rem;border-radius:8px;border:0}} input{{width:7rem;direction:ltr}}
button{{background:#79e3b2;cursor:pointer}} .result{{color:#79e3b2;font-weight:bold}}
small{{color:#b9c9c4}}</style><main><h1>Kairos · Local Lab</h1>
<p>Enter the code shown on the Wokwi display.</p><form method="post" action="/check">
<label for="code">Three-digit code</label> <input id="code" name="code" inputmode="numeric" pattern="[0-9]{{3}}" maxlength="3" required autocomplete="off">
<button>Check code</button></form><p class="result" role="status">{message}</p>
<small>Lab demo only; the key is public. State is lost when the process stops.</small></main></html>'''


@app.get("/", response_class=HTMLResponse)
def home():
    return page()


@app.post("/check", response_class=HTMLResponse)
def check(code: str = Form(...)):
    return page(MESSAGES[validator.check(code, time.time())])


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8002, access_log=False)
