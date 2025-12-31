from __future__ import annotations

import json
from typing import Any, Dict

import httpx


async def create_realtime_call_sdp_answer(
    api_key: str,
    sdp_offer: str,
    session_config: Dict[str, Any],
) -> str:
    url = "https://api.openai.com/v1/realtime/calls"

    headers = {
        "Authorization": f"Bearer {api_key}",
        # DO NOT set Content-Type here; httpx must set it with boundary.
    }

    session_json = json.dumps(session_config)

    # Use list-of-tuples to force true multipart handling and stable field ordering.
    # Key trick: filename=None makes it a form field, matching curl -F semantics.
    # This variant is the most reliable with picky multipart parsers.
    files = [
        ("sdp", ("offer.sdp", sdp_offer, "application/sdp")),
        ("session", (None, session_json, "application/json")),
    ]

    async with httpx.AsyncClient(timeout=30.0, trust_env=False) as client:
        req = client.build_request("POST", url, headers=headers, files=files)

        # Debug: ensure multipart boundary exists
        ct = req.headers.get("Content-Type", "")
        if "multipart/form-data" not in ct or "boundary=" not in ct:
            raise RuntimeError(f"Bad outgoing Content-Type for multipart: {ct}")

        r = await client.send(req)

        if r.status_code >= 400:
            raise RuntimeError(f"OpenAI realtime error {r.status_code}: {r.text}")

        return r.text

