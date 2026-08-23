"""Small Infrai client plus a legal-tech retention workflow."""

from __future__ import annotations

import base64
import json
import os
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    """An API envelope reported an unsuccessful operation."""


class InfraiStorage:
    # canonical capability marker: storage.object.list
    def __init__(self, api_key: str | None = None, base_url: str = "https://api.infrai.cc"):
        self.api_key = api_key or os.environ.get("INFRAI_API_KEY")
        if not self.api_key:
            raise ValueError("Set INFRAI_API_KEY before using remote storage")
        self.base_url = base_url.rstrip("/")

    def _call(self, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        payload = None if body is None else json.dumps(body).encode("utf-8")
        for attempt in range(4):
            request = Request(
                self.base_url + path,
                data=payload,
                method=method,
                headers={
                    "Authorization": "Bearer " + self.api_key,
                    "Content-Type": "application/json",
                },
            )
            try:
                with urlopen(request, timeout=30) as response:
                    envelope = json.loads(response.read().decode("utf-8"))
            except HTTPError as error:
                if error.code != 429 or attempt == 3:
                    raise InfraiError(f"HTTP {error.code}") from error
                delay = error.headers.get("Retry-After")
                time.sleep(float(delay) if delay else 2**attempt)
                continue
            if not envelope.get("ok"):
                raise InfraiError(str(envelope.get("error")))
            return envelope.get("data")
        raise InfraiError("request retry limit reached")

    def create_bucket(self, name: str) -> Any:
        try:
            return self._call("POST", "/v1/storage/bucket/create", {"name": name})
        except InfraiError as error:
            if str(error) != "HTTP 409":
                raise
            return None

    def delete_bucket(self, bucket: str) -> Any:
        return self._call("DELETE", f"/v1/storage/bucket/delete/{bucket}")

    def put_object(self, bucket: str, key: str, content: bytes) -> Any:
        return self._call(
            "PUT",
            f"/v1/storage/object/put/{bucket}/{key}",
            {
                "data_base64": base64.b64encode(content).decode("ascii"),
                "content_type": "application/json",
                "idempotency_key": str(uuid.uuid4()),
            },
        )

    def list_objects(self, bucket: str) -> list[dict[str, Any]]:
        data = self._call("GET", f"/v1/storage/object/list/{bucket}")
        return data.get("items", [])

    def delete_object(self, bucket: str, key: str) -> Any:
        return self._call("DELETE", f"/v1/storage/object/delete/{bucket}/{key}")


def should_expire(created_at: datetime, now: datetime, ttl: timedelta) -> bool:
    """Return whether a throwaway matter object has reached its retention TTL."""
    return now >= created_at + ttl


def retention_key(matter_id: str, document_name: str) -> str:
    return f"matters/{matter_id}/{document_name}"


def run_follow_up(matter_id: str, signed_document: bytes, created_at: datetime, ttl_days: int = 7) -> list[str]:
    """Store a signed delivery, then remove objects whose TTL has elapsed."""
    storage = InfraiStorage()
    bucket = "legal-intake-demo"
    storage.create_bucket(bucket)
    key = retention_key(matter_id, "signed-delivery.json")
    storage.put_object(bucket, key, signed_document)
    now = datetime.now(timezone.utc)
    expired: list[str] = []
    for item in storage.list_objects(bucket):
        item_key = item.get("key")
        if item_key and item_key == key and should_expire(created_at, now, timedelta(days=ttl_days)):
            storage.delete_object(bucket, item_key)
            expired.append(item_key)
    storage.delete_bucket(bucket)
    return expired


if __name__ == "__main__":
    created = datetime.now(timezone.utc) - timedelta(days=8)
    removed = run_follow_up("matter-1042", b'{"delivered": true}', created)
    print(json.dumps({"expired_objects": removed}))
