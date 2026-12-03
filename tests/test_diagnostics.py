"""Diagnostics download: useful state, but no PIN, names, IDs or users."""

from __future__ import annotations

import json

from homeassistant.core import Context, HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry, MockUser

from common import DEVICE_API_ID, MAC, USER_ID, FakeRing
from custom_components.ring_plus.const import CONF_AUTO_UNLOCK_SCHEDULE, CONF_UNLOCK_CODE, DOMAIN
from custom_components.ring_plus.diagnostics import async_get_config_entry_diagnostics

LOCK = "lock.front_door_turoffner"


async def test_diagnostics(
    hass: HomeAssistant, ring_entry: MockConfigEntry, ring: FakeRing, hass_admin_user: MockUser
) -> None:
    hass.config.language = "de"
    ring.settings["config"] = json.dumps({"analog": {"unlock_duration": 3000}, "name": "Home of someone"})
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Ring Intercom Plus",
        data={},
        options={CONF_UNLOCK_CODE: "4711", CONF_AUTO_UNLOCK_SCHEDULE: "schedule.deliveries"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    await hass.services.async_call(
        "lock",
        "unlock",
        {"entity_id": LOCK, "code": "4711"},
        blocking=True,
        context=Context(user_id=hass_admin_user.id),
    )
    await hass.async_block_till_done()

    result = await async_get_config_entry_diagnostics(hass, entry)

    assert result["options"] == {"pin_set": True, "schedule_set": True}
    (intercom,) = result["intercoms"]
    assert intercom["settings_readable"] is True
    assert intercom["user_id_known"] is True
    assert intercom["settings"]["intercom_type"] == "analog"
    assert intercom["settings"]["config"]["analog"] == {"unlock_duration": 3000}
    assert intercom["settings"]["config"]["name"] == "**REDACTED**"
    assert intercom["next_ring_opens"]["schedule_set"] is True
    assert intercom["last_opened_source"] == "home_assistant"
    assert intercom["last_opened"] is not None
    text = json.dumps(result)
    for secret in ("4711", "schedule.deliveries", str(DEVICE_API_ID), MAC, str(USER_ID), hass_admin_user.name):
        assert secret not in text, secret
    assert "Front Door" not in text and "Home of someone" not in text


async def test_diagnostics_without_options(hass: HomeAssistant, setup: MockConfigEntry) -> None:
    result = await async_get_config_entry_diagnostics(hass, setup)
    assert result["options"] == {"pin_set": False, "schedule_set": False}
    assert result["intercoms"][0]["next_ring_opens"]["active_mode"] is None
