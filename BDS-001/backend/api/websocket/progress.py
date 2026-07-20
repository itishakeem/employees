"""WebSocket endpoint — real-time assignment progress updates.

WS /ws/assignments/{assignment_id}/progress

The orchestrator puts ProgressEvent objects into a per-assignment asyncio.Queue.
This endpoint dequeues them and pushes JSON to the connected browser client.
Disconnection is handled gracefully: the endpoint stops consuming the queue
but does not cancel the background orchestrator task.
"""
from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from api.runtime.orchestrator import ProgressEvent, get_event_bus
from src.utils.logging import get_logger

log = get_logger(__name__)

router = APIRouter()


@router.websocket("/ws/assignments/{assignment_id}/progress")
async def assignment_progress(websocket: WebSocket, assignment_id: str):
    """Stream stage progress events for the given assignment to the browser."""
    await websocket.accept()
    log.info("WebSocket connected", extra={"assignment_id": assignment_id})

    event_bus: asyncio.Queue = get_event_bus(assignment_id)

    try:
        while True:
            try:
                # Poll with a short timeout so we can respond to disconnects promptly
                event: ProgressEvent = await asyncio.wait_for(
                    event_bus.get(), timeout=30.0
                )
                await websocket.send_text(json.dumps(event.to_dict()))

                # Stop streaming once the orchestrator signals completion
                if event.status == "complete" and event.stage_name == "complete":
                    break

            except asyncio.TimeoutError:
                # Send a keepalive ping so the browser knows the connection is alive
                await websocket.send_text(json.dumps({"type": "ping"}))

    except WebSocketDisconnect:
        log.info("WebSocket disconnected", extra={"assignment_id": assignment_id})
    except Exception as exc:
        log.error(
            "WebSocket error",
            extra={"assignment_id": assignment_id, "error": str(exc)},
        )
    finally:
        log.info("WebSocket closed", extra={"assignment_id": assignment_id})
