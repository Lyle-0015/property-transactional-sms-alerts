from __future__ import annotations

import hashlib
import json
import os
import time
from dataclasses import dataclass
from typing import Any, Callable

import httpx


@dataclass(frozen=True)
class InfraiError(Exception):
    code: str
    details: dict[str, Any]
    status_code: int

    def __str__(self) -> str:
        return f"{self.code}: {self.details}"


class SmsApi:
    def __init__(
        self,
        api_key: str,
        *,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        max_attempts: int = 3,
    ) -> None:
        self._api_key = api_key
        self._client = httpx.Client(
            base_url="https://api.infrai.cc",
            transport=transport,
            timeout=10.0,
        )
        self._sleep = sleep
        self._max_attempts = max_attempts

    def send(self, *, to: str, body: str) -> dict[str, Any]:
        payload = {"to": to, "body": body}
        serialized = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        request_key = hashlib.sha256(serialized.encode("utf-8")).hexdigest()

        for attempt in range(self._max_attempts):
            response = self._client.request(
                method="POST",
                url="/v1/sms/send",
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Content-Type": "application/json",
                    "Idempotency-Key": request_key,
                },
                json=payload,
            )
            envelope = response.json()

            if response.status_code == 429 and attempt + 1 < self._max_attempts:
                retry_after = response.headers.get("Retry-After")
                delay = float(retry_after) if retry_after else float(2**attempt)
                self._sleep(delay)
                continue

            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                raise InfraiError(
                    code=str(error.get("code", "INFRAI_REQUEST_REJECTED")),
                    details=error,
                    status_code=response.status_code,
                )

            return dict(envelope.get("data") or {})

        raise RuntimeError("SMS request exhausted its retry policy")


class Infrai:
    def __init__(self, sms: SmsApi) -> None:
        self.sms = sms

    @classmethod
    def from_environment(cls) -> "Infrai":
        api_key = os.environ.get("INFRAI_API_KEY")
        if not api_key:
            raise RuntimeError("INFRAI_API_KEY is required")
        return cls(SmsApi(api_key))

