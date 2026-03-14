"""Bridge to the Home Assistant REST API.

Encapsulates HTTP calls to query entity states
and execute services (turn_on, turn_off, toggle).
"""

import logging

import httpx

from . import config

logger = logging.getLogger(__name__)

# Entity domains exposed to the LLM
_SUPPORTED_DOMAINS = {"light", "switch", "fan", "climate", "cover"}


def _headers() -> dict:
    return {
        "Authorization": f"Bearer {config.HA_TOKEN}",
        "Content-Type": "application/json",
    }


async def ha_available(client: httpx.AsyncClient) -> bool:
    """Check connectivity with Home Assistant. Returns True if it responds."""
    try:
        resp = await client.get(
            f"{config.HA_URL}/api/",
            headers=_headers(),
            timeout=5,
        )
        return resp.status_code == 200
    except (httpx.RequestError, httpx.HTTPStatusError):
        return False


async def ha_get_states(client: httpx.AsyncClient) -> list[dict]:
    """Get the list of supported entities with their current state.

    Returns a list of dicts with:
        entity_id, friendly_name, state, domain
    Filters only domains relevant for home automation.
    """
    try:
        resp = await client.get(
            f"{config.HA_URL}/api/states",
            headers=_headers(),
            timeout=10,
        )
        resp.raise_for_status()
    except (httpx.RequestError, httpx.HTTPStatusError) as e:
        logger.error("Error getting HA states: %s", e)
        return []

    entities = []
    for item in resp.json():
        entity_id = item.get("entity_id", "")
        domain = entity_id.split(".")[0] if "." in entity_id else ""
        if domain not in _SUPPORTED_DOMAINS:
            continue
        attrs = item.get("attributes", {})
        entities.append({
            "entity_id": entity_id,
            "friendly_name": attrs.get("friendly_name", entity_id),
            "state": item.get("state", "unknown"),
            "domain": domain,
        })

    return entities


def format_devices_for_prompt(entities: list[dict]) -> str:
    """Format entity list as text for injection into the system prompt."""
    if not entities:
        return ""
    lines = []
    for e in entities:
        lines.append(f"- {e['entity_id']} ({e['friendly_name']}) — state: {e['state']}")
    return "\n".join(lines)


async def ha_call_service(
    client: httpx.AsyncClient,
    entity_id: str,
    action: str,
    brightness: int | None = None,
) -> dict:
    """Execute an action on a Home Assistant entity.

    Supported actions: turn_on, turn_off, toggle.
    Returns {"ok": True/False, "error": "..."}.
    """
    domain = entity_id.split(".")[0] if "." in entity_id else ""
    service_map = {
        "turn_on": "turn_on",
        "turn_off": "turn_off",
        "toggle": "toggle",
    }

    service = service_map.get(action)
    if not service:
        return {"ok": False, "error": f"Unsupported action: {action}"}

    url = f"{config.HA_URL}/api/services/homeassistant/{service}"
    payload: dict = {"entity_id": entity_id}

    # Brightness only applies to lights with turn_on
    if brightness is not None and domain == "light" and action == "turn_on":
        payload["brightness"] = max(0, min(255, brightness))

    try:
        resp = await client.post(
            url,
            headers=_headers(),
            json=payload,
            timeout=10,
        )
        resp.raise_for_status()
        logger.info("HA service OK: %s/%s -> %s", domain, service, entity_id)
        return {"ok": True}
    except httpx.HTTPStatusError as e:
        error_msg = f"HTTP {e.response.status_code}"
        logger.error("HA service error: %s", error_msg)
        return {"ok": False, "error": error_msg}
    except httpx.RequestError as e:
        logger.error("HA connection error: %s", e)
        return {"ok": False, "error": str(e)}
