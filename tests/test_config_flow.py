"""Einrichtung über die Oberfläche."""

from __future__ import annotations

from types import SimpleNamespace

from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ring_plus.const import DOMAIN


async def test_ring_missing(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "ring_missing"


async def test_create(hass: HomeAssistant, ring_entry: MockConfigEntry) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Ring Intercom Plus"


async def test_no_intercom(hass: HomeAssistant, ring_entry: MockConfigEntry) -> None:
    """Ring is set up but has no intercom (e.g. only doorbells): stop with a message instead of an empty entry."""
    ring_entry.runtime_data.devices.all_devices = [SimpleNamespace(kind="doorbell_v3", id=1, device_id="x", name="D")]
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_intercom"


async def test_ring_structure_unknown_still_creates(hass: HomeAssistant, ring_entry: MockConfigEntry) -> None:
    """Device list not readable (Ring changed its structure): no wrong "no intercom", setup reports it instead."""
    del ring_entry.runtime_data.devices
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM


async def _options_step(hass: HomeAssistant, entry: MockConfigEntry, step: str) -> dict:
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.MENU
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": step})
    assert result["type"] is FlowResultType.FORM
    return result


async def test_options_pin(hass: HomeAssistant, setup: MockConfigEntry) -> None:
    lock = "lock.front_door_turoffner"
    result = await _options_step(hass, setup, "pin")
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"unlock_code": "12"})
    assert result["errors"] == {"unlock_code": "invalid_code"}
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"unlock_code": " 1234 "})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert setup.options == {"unlock_code": "1234"}
    assert hass.states.get(lock).attributes["code_format"] == r"^\d{4,8}$"  # Eintrag wurde neu geladen

    # Removing the PIN takes the explicit checkbox
    result = await _options_step(hass, setup, "pin")
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"remove_pin": True})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert setup.options == {}
    assert "code_format" not in hass.states.get(lock).attributes


async def test_options_pin_empty_keeps_pin(hass: HomeAssistant, setup: MockConfigEntry) -> None:
    """Opening the PIN step and submitting it without input must not silently remove the PIN.

    The password field never shows the current PIN, so an empty field looks the same with and without one.
    """
    lock = "lock.front_door_turoffner"
    result = await _options_step(hass, setup, "pin")
    assert "remove_pin" not in result["data_schema"].schema  # nothing to remove yet
    await hass.config_entries.options.async_configure(result["flow_id"], {"unlock_code": "1234"})
    await hass.async_block_till_done()

    result = await _options_step(hass, setup, "pin")
    assert "remove_pin" in result["data_schema"].schema
    result = await hass.config_entries.options.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert setup.options == {"unlock_code": "1234"}
    assert hass.states.get(lock).attributes["code_format"] == r"^\d{4,8}$"

    # A new PIN replaces the old one; without a PIN set, an empty field stays "no PIN"
    result = await _options_step(hass, setup, "pin")
    await hass.config_entries.options.async_configure(result["flow_id"], {"unlock_code": "98765"})
    await hass.async_block_till_done()
    assert setup.options == {"unlock_code": "98765"}
    result = await _options_step(hass, setup, "pin")
    await hass.config_entries.options.async_configure(result["flow_id"], {"remove_pin": True, "unlock_code": ""})
    await hass.async_block_till_done()
    result = await _options_step(hass, setup, "pin")
    await hass.config_entries.options.async_configure(result["flow_id"], {})
    await hass.async_block_till_done()
    assert setup.options == {}


async def test_options_schedule_keeps_pin(hass: HomeAssistant, setup: MockConfigEntry) -> None:
    """Setting the schedule must not drop the PIN, and the other way round."""
    result = await _options_step(hass, setup, "pin")
    await hass.config_entries.options.async_configure(result["flow_id"], {"unlock_code": "1234"})
    await hass.async_block_till_done()
    result = await _options_step(hass, setup, "auto_unlock")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"auto_unlock_schedule": "schedule.deliveries"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert setup.options == {"unlock_code": "1234", "auto_unlock_schedule": "schedule.deliveries"}
    assert setup.runtime_data.intercoms[0].schedule_entity_id == "schedule.deliveries"  # reloaded

    result = await _options_step(hass, setup, "auto_unlock")
    await hass.config_entries.options.async_configure(result["flow_id"], {})
    await hass.async_block_till_done()
    assert setup.options == {"unlock_code": "1234"}
