"""Diagnostics download: settings and state of each intercom, without PIN, names, IDs or users."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import RingPlusConfigEntry
from .api import parse_config
from .const import CONF_UNLOCK_CODE
from .coordinator import IntercomCoordinator

# Keys Ring might put into the intercom settings that could identify a person, place or device
TO_REDACT = {
    CONF_UNLOCK_CODE,
    "user_id",
    "owner_id",
    "location_id",
    "device_id",
    "serial_number",
    "mac_address",
    "address",
    "latitude",
    "longitude",
    "email",
    "name",
    "description",
    "id",
    "owner",
    "first_name",
    "last_name",
    "phone",
    "ssid",
    "ip_address",
    "local_ip",
}


def _time(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _intercom(coordinator: IntercomCoordinator) -> dict[str, Any]:
    settings = dict(coordinator.data or {})
    if "config" in settings:
        # Ring sends the config as a JSON string; parsed it can be redacted and read
        settings["config"] = parse_config(settings)
    return {
        "hw_revision": coordinator.hw_revision,
        "user_id_known": coordinator.user_id is not None,
        "settings_readable": coordinator.last_update_success,
        "settings": async_redact_data(settings, TO_REDACT),
        "active_call": coordinator.active_call,
        "next_ring_opens": {
            "active_mode": coordinator.auto_unlock_active_mode,
            "until": _time(coordinator.auto_unlock_until),
            "window_minutes": coordinator.auto_unlock_window,
            "schedule_set": coordinator.schedule_entity_id is not None,
            "schedule_active": coordinator.schedule_active,
        },
        "last_opened": _time(coordinator.last_opened),
        "last_opened_source": coordinator.last_opened_source,
        "push_misses": coordinator.push_misses,
    }


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: RingPlusConfigEntry) -> dict[str, Any]:
    return {
        "options": {
            "pin_set": bool(entry.options.get(CONF_UNLOCK_CODE)),
            "schedule_set": any(c.schedule_entity_id for c in entry.runtime_data.intercoms),
        },
        "intercoms": [_intercom(coordinator) for coordinator in entry.runtime_data.intercoms],
    }
