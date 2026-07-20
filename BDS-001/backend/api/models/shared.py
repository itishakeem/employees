"""Standard API response envelope for all TechNova OS v1 endpoints.

Every endpoint returns:
    { "data": <payload>, "error": null, "meta": {} }
or on failure:
    { "data": null, "error": "<message>", "meta": {} }
"""
from __future__ import annotations

from typing import Any, Generic, Optional, TypeVar

from fastapi import status
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from pydantic.generics import GenericModel

T = TypeVar("T")


class ApiResponse(GenericModel, Generic[T]):
    data: Optional[T] = None
    error: Optional[str] = None
    meta: dict[str, Any] = {}


def wrap_response(data: Any, meta: dict | None = None) -> dict:
    """Return a serialisable envelope dict for a successful response."""
    return {"data": data, "error": None, "meta": meta or {}}


def error_response(message: str, status_code: int = status.HTTP_400_BAD_REQUEST) -> JSONResponse:
    """Return a JSONResponse with the error envelope for a failed request."""
    return JSONResponse(
        status_code=status_code,
        content={"data": None, "error": message, "meta": {}},
    )
