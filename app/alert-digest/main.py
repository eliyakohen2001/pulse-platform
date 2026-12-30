"""alert-digest: receives an Uptime Kuma webhook and forwards it to ntfy as text."""

import logging
import os

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

NTFY_URL = os.getenv("NTFY_URL", "http://localhost:8080")
NTFY_TOPIC = os.getenv("NTFY_TOPIC", "alerts")
NTFY_TIMEOUT_SECONDS = 5.0

STATUS_NAMES = {0: "DOWN", 1: "UP", 2: "PENDING", 3: "MAINTENANCE"}

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("alert-digest")

app = FastAPI(title="alert-digest")


class Heartbeat(BaseModel):
    status: int | None = None
    msg: str | None = None


class Monitor(BaseModel):
    name: str | None = None


class KumaPayload(BaseModel):
    # Kuma's "Test" button sends heartbeat and monitor as null.
    heartbeat: Heartbeat | None = None
    monitor: Monitor | None = None
    msg: str | None = None


def format_alert(payload: KumaPayload) -> str:
    if payload.monitor is None or payload.heartbeat is None:
        return payload.msg or "Alert with no details"

    name = payload.monitor.name or "unknown monitor"
    status = STATUS_NAMES.get(payload.heartbeat.status, "UNKNOWN")
    detail = payload.heartbeat.msg or payload.msg
    return f"{name} is {status}" + (f": {detail}" if detail else "")


@app.get("/health")
def health() -> dict[str, str]:
    # Does not check ntfy: an ntfy outage must not mark this app as broken.
    return {"status": "ok"}


@app.post("/webhook/kuma")
def kuma_webhook(payload: KumaPayload) -> dict[str, str]:
    text = format_alert(payload)
    try:
        response = httpx.post(
            f"{NTFY_URL.rstrip('/')}/{NTFY_TOPIC}",
            content=text.encode("utf-8"),
            timeout=NTFY_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
    except httpx.HTTPError as error:
        # The log is the only remaining copy of the alert, so write all of it.
        log.error("ntfy delivery failed (%r). Lost alert: %r", error, text)
        raise HTTPException(status_code=502, detail="ntfy delivery failed") from error

    log.info("forwarded alert: %r", text)
    return {"status": "forwarded"}
