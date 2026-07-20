"""n8n Data Store client for BDS-001 episodic memory.

Provides CRUD operations for the n8n Data Store via the n8n REST API.
All operations are synchronous (psycopg2-compatible calling style).
"""
from __future__ import annotations

from typing import Any

import httpx

from src.config import Config


class N8NClientError(Exception):
    pass


class N8NClient:
    def __init__(self, config: Config) -> None:
        self._base = config.n8n_host.rstrip("/")
        self._headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        if config.n8n_api_key:
            self._headers["X-N8N-API-KEY"] = config.n8n_api_key

    def _url(self, path: str) -> str:
        return f"{self._base}{path}"

    def _raise_for(self, resp: httpx.Response) -> None:
        if not resp.is_success:
            raise N8NClientError(
                f"n8n API error {resp.status_code}: {resp.text[:400]}"
            )

    # ------------------------------------------------------------------
    # Data Store CRUD
    # ------------------------------------------------------------------

    def list_data_stores(self) -> list[dict]:
        resp = httpx.get(self._url("/api/v1/data-store"), headers=self._headers, timeout=10)
        self._raise_for(resp)
        return resp.json().get("data", [])

    def get_records(self, store_id: str, filters: dict | None = None) -> list[dict]:
        params: dict[str, Any] = {}
        if filters:
            params.update(filters)
        resp = httpx.get(
            self._url(f"/api/v1/data-store/{store_id}/items"),
            headers=self._headers,
            params=params,
            timeout=15,
        )
        self._raise_for(resp)
        return resp.json().get("data", [])

    def create_record(self, store_id: str, key: str, data: dict) -> dict:
        payload = {"key": key, "value": data}
        resp = httpx.post(
            self._url(f"/api/v1/data-store/{store_id}/items"),
            headers=self._headers,
            json=payload,
            timeout=15,
        )
        self._raise_for(resp)
        return resp.json()

    def update_record(self, store_id: str, key: str, data: dict) -> dict:
        payload = {"value": data}
        resp = httpx.put(
            self._url(f"/api/v1/data-store/{store_id}/items/{key}"),
            headers=self._headers,
            json=payload,
            timeout=15,
        )
        self._raise_for(resp)
        return resp.json()

    def delete_record(self, store_id: str, key: str) -> None:
        resp = httpx.delete(
            self._url(f"/api/v1/data-store/{store_id}/items/{key}"),
            headers=self._headers,
            timeout=10,
        )
        self._raise_for(resp)

    def upsert_record(self, store_id: str, key: str, data: dict) -> dict:
        """Create if not exists, otherwise update."""
        try:
            return self.create_record(store_id, key, data)
        except N8NClientError:
            return self.update_record(store_id, key, data)

    # ------------------------------------------------------------------
    # Workflow execution (used by escalation workflow trigger)
    # ------------------------------------------------------------------

    def execute_workflow(self, workflow_id: str, payload: dict) -> dict:
        resp = httpx.post(
            self._url(f"/api/v1/workflows/{workflow_id}/execute"),
            headers=self._headers,
            json=payload,
            timeout=30,
        )
        self._raise_for(resp)
        return resp.json()
