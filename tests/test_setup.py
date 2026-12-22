"""Einrichtung: Entitäten hängen am Ring-Gerät, Startwerte aus der Cloud."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

from conftest import DING_ENTITY
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr, entity_registry as er, issue_registry as ir
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator

from common import DEVICE_API_ID, MAC, FakeRing, fake_intercom
from custom_components.ring_plus.const import DOMAIN

EXPECTED = {
    "switch.front_door_nachstes_klingeln_offnet": "off",
    "switch.front_door_ring_to_open": "off",
    "number.front_door_offnungsdauer": "3",
    "number.front_door_nachstes_klingeln_offnet_zeitfenster": "1",
    "sensor.front_door_zuletzt_geoffnet": "unknown",
    "binary_sensor.front_door_anruf_aktiv": "off",
    "binary_sensor.front_door_klingel": "off",
    "lock.front_door_turoffner": "locked",
    "button.front_door_neustart": "unknown",
    "sensor.front_door_hardware_revision": "RS-2",
    "sensor.front_door_anlagentyp": "analog",
    "sensor.front_door_entsperr_modus": "0",
}


async def test_entities(hass: HomeAssistant, setup: MockConfigEntry) -> None:
    for entity_id, state in EXPECTED.items():
        assert hass.states.get(entity_id) is not None, entity_id
        assert hass.states.get(entity_id).state == state, entity_id


async def test_attached_to_ring_device(
    hass: HomeAssistant, ring_entry: MockConfigEntry, setup: MockConfigEntry
) -> None:
    device = dr.async_get(hass).async_get_device_by_identifier(("ring", MAC), ring_entry.entry_id)
    assert device is not None
    ours = [e for e in er.async_entries_for_device(er.async_get(hass), device.id) if e.platform == DOMAIN]
    assert len(ours) == len(EXPECTED)
    assert len(dr.async_get(hass).devices) == 1  # kein zweites Gerät


async def test_waits_for_ring(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert entry.error_reason_translation_key == "ring_not_loaded"  # shown in the user's language


async def test_no_analog_no_duration(hass: HomeAssistant, ring: FakeRing, ring_entry: MockConfigEntry) -> None:
    ring.settings["config"] = '{"digital":{"audio_amp":1}}'
    ring.settings["intercom_type"] = "digital"
    hass.config.language = "de"
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("number.front_door_offnungsdauer") is None
    assert hass.states.get("switch.front_door_nachstes_klingeln_offnet") is not None


async def test_ring_structure_changed(hass: HomeAssistant, ring: FakeRing, ring_entry: MockConfigEntry) -> None:
    """Ring ohne devices.all_devices (Aufbau geändert): sauber „wird erneut versucht“ statt Traceback."""
    ring_entry.runtime_data = SimpleNamespace(api=ring)
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert entry.error_reason_translation_key == "ring_structure_changed"


@pytest.mark.parametrize("broken", ["missing_id", "error"])
async def test_profile_without_id(
    hass: HomeAssistant, ring: FakeRing, ring_entry: MockConfigEntry, broken: str
) -> None:
    """Without the user ID only the intercom's own 1 minute mode is missing; the switch stays (to switch off)."""
    if broken == "missing_id":
        ring.profile = {"name": "ohne id"}
    else:
        ring.profile_error = True
    hass.config.language = "de"
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    auto = "switch.front_door_nachstes_klingeln_offnet"
    assert hass.states.get(auto).state == "off"
    assert hass.states.get("lock.front_door_turoffner").state == "locked"
    with pytest.raises(ServiceValidationError, match="user ID"):
        await hass.services.async_call("switch", "turn_on", {"entity_id": auto}, blocking=True)
    await hass.services.async_call(
        "ring_plus", "next_ring_opens", {"entity_id": auto, "duration": {"minutes": 30}}, blocking=True
    )
    assert hass.states.get(auto).state == "on"
    await hass.services.async_call("switch", "turn_off", {"entity_id": auto}, blocking=True)
    assert hass.states.get(auto).state == "off"
    assert not [call for call in ring.calls if call[1].endswith("/device_rpc") and "autounlock" in str(call[2])]


async def test_ring_unloaded_at_runtime(
    hass: HomeAssistant, ring_entry: MockConfigEntry, setup: MockConfigEntry
) -> None:
    ring_entry.mock_state(hass, ConfigEntryState.NOT_LOADED)
    del ring_entry.runtime_data
    await setup.runtime_data.intercoms[0].async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("switch.front_door_ring_to_open").state == "unavailable"


async def test_ring_reload_reloads_ring_plus(
    hass: HomeAssistant, ring: FakeRing, ring_entry: MockConfigEntry, setup: MockConfigEntry
) -> None:
    """Lädt die Ring-Integration neu, lädt Ring Intercom Plus hinterher (sonst bliebe das alte Ring-Objekt kaputt)."""

    def profile_calls() -> int:
        return sum(1 for call in ring.calls if call[1] == "/clients_api/profile")

    before = profile_calls()
    # Datenänderung (Ring speichert Tokens) löst nichts aus
    hass.config_entries.async_update_entry(ring_entry, data={"token": "neu"})
    await hass.async_block_till_done()
    assert profile_calls() == before

    ring_entry.mock_state(hass, ConfigEntryState.NOT_LOADED)
    await hass.async_block_till_done()
    assert profile_calls() == before
    ring_entry.runtime_data = SimpleNamespace(api=ring, devices=SimpleNamespace(all_devices=[fake_intercom()]))
    ring_entry.mock_state(hass, ConfigEntryState.LOADED)
    await hass.async_block_till_done()
    assert setup.state is ConfigEntryState.LOADED
    assert profile_calls() == before + 1  # einmal neu eingerichtet
    assert hass.states.get("switch.front_door_ring_to_open").state == "off"


async def test_new_intercom_after_ring_reload(
    hass: HomeAssistant, ring: FakeRing, ring_entry: MockConfigEntry, setup: MockConfigEntry
) -> None:
    """A new intercom shows up in the Ring integration only after it reloads; Ring Intercom Plus follows."""
    second_mac = "aa:bb:cc:dd:ee:01"
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=ring_entry.entry_id, identifiers={("ring", second_mac)}, name="Back Door"
    )
    ring_entry.mock_state(hass, ConfigEntryState.NOT_LOADED)
    await hass.async_block_till_done()
    ring_entry.runtime_data = SimpleNamespace(
        api=ring,
        devices=SimpleNamespace(all_devices=[fake_intercom(), fake_intercom(654321, second_mac, "Back Door")]),
        listen_coordinator=SimpleNamespace(alerts={}),
    )
    ring_entry.mock_state(hass, ConfigEntryState.LOADED)
    await hass.async_block_till_done()
    assert setup.state is ConfigEntryState.LOADED
    assert len(setup.runtime_data.intercoms) == 2
    lock = er.async_get(hass).async_get("lock.back_door_turoffner")
    assert lock is not None and lock.unique_id == "654321-door" and lock.device_id == device.id
    assert hass.states.get("lock.front_door_turoffner").state == "locked"  # the first intercom keeps its entities


async def test_new_intercom_before_ring_reload_is_left_out(
    hass: HomeAssistant, ring_entry: MockConfigEntry, setup: MockConfigEntry
) -> None:
    """Ring already lists a new intercom but has no device or entities for it: no entities without a device."""
    ring_entry.runtime_data.devices.all_devices.append(fake_intercom(654321, "aa:bb:cc:dd:ee:01", "Back Door"))
    assert await hass.config_entries.async_reload(setup.entry_id)
    await hass.async_block_till_done()
    assert setup.state is ConfigEntryState.LOADED
    assert [coordinator.device_name for coordinator in setup.runtime_data.intercoms] == ["Front Door"]
    assert not [
        entry
        for entry in er.async_entries_for_config_entry(er.async_get(hass), setup.entry_id)
        if entry.unique_id.startswith("654321-")
    ]


def _new_intercom_issues(hass: HomeAssistant) -> dict[str, dict[str, str] | None]:
    issues = ir.async_get(hass).issues.values()
    return {i.issue_id: i.translation_placeholders for i in issues if i.translation_key == "new_intercom" and i.active}


async def test_new_intercom_repair_reloads_ring(
    hass: HomeAssistant, hass_client: ClientSessionGenerator, ring_entry: MockConfigEntry, setup: MockConfigEntry
) -> None:
    """Noticed while running with the next settings poll; confirming the repair reloads Ring."""
    assert _new_intercom_issues(hass) == {}
    ring_entry.runtime_data.devices.all_devices.append(fake_intercom(654321, "aa:bb:cc:dd:ee:01", "Back Door"))
    await setup.runtime_data.intercoms[0].async_refresh()
    assert _new_intercom_issues(hass) == {"new_intercom_654321": {"name": "Back Door"}}

    # Through the HTTP API of the repairs dashboard, its internals differ between HA versions
    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    issue = {"handler": DOMAIN, "issue_id": "new_intercom_654321"}
    form = await (await client.post("/api/repairs/issues/fix", json=issue)).json()
    assert (form["step_id"], form["description_placeholders"]) == ("confirm", {"name": "Back Door"})
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        result = await (await client.post(f"/api/repairs/issues/fix/{form['flow_id']}", json={})).json()
    assert result["type"] == "create_entry"
    reload.assert_called_once_with(ring_entry.entry_id)
    assert _new_intercom_issues(hass) == {}


async def test_new_intercom_repair_goes_away(
    hass: HomeAssistant, ring_entry: MockConfigEntry, setup: MockConfigEntry
) -> None:
    """Set up by Ring, taken out of the account again, or Ring Intercom Plus removed: no repair left over."""
    listed = ring_entry.runtime_data.devices.all_devices
    coordinator = setup.runtime_data.intercoms[0]
    listed.append(fake_intercom(654321, "aa:bb:cc:dd:ee:01", "Back Door"))
    await coordinator.async_refresh()
    ring_entry.mock_state(hass, ConfigEntryState.SETUP_IN_PROGRESS)
    await coordinator.async_refresh()
    assert len(_new_intercom_issues(hass)) == 1  # Ring is loading: no news
    ring_entry.mock_state(hass, ConfigEntryState.LOADED)
    await hass.async_block_till_done()
    coordinator = setup.runtime_data.intercoms[0]
    assert len(_new_intercom_issues(hass)) == 1  # reloaded, but Ring still has not set it up
    gone = listed.pop()
    await coordinator.async_refresh()
    assert _new_intercom_issues(hass) == {}

    listed.append(gone)
    await coordinator.async_refresh()
    assert len(_new_intercom_issues(hass)) == 1
    devices = ring_entry.runtime_data.devices
    ring_entry.runtime_data.devices = None  # structure changed: the next setup reports it
    await coordinator.async_refresh()
    ring_entry.runtime_data.devices = devices
    assert len(_new_intercom_issues(hass)) == 1
    await hass.config_entries.async_remove(setup.entry_id)
    assert _new_intercom_issues(hass) == {}


async def test_only_intercom_before_ring_reload_retries(hass: HomeAssistant, ring_entry: MockConfigEntry) -> None:
    """The first intercom of the account has no Ring device yet: retry and say what to do."""
    ring_entry.runtime_data.devices.all_devices = [fake_intercom(654321, "aa:bb:cc:dd:ee:01", "Back Door")]
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert entry.error_reason_translation_key == "intercom_not_ready"
    assert entry.error_reason_translation_placeholders == {"name": "Back Door"}


async def test_ring_removed(hass: HomeAssistant, ring_entry: MockConfigEntry, setup: MockConfigEntry) -> None:
    await hass.config_entries.async_remove(ring_entry.entry_id)
    await hass.async_block_till_done()
    assert setup.state is ConfigEntryState.SETUP_RETRY


async def test_ding_entity_renamed(hass: HomeAssistant, setup: MockConfigEntry) -> None:
    """Wird das Klingel-Ereignis von ring umbenannt, hört Ring Intercom Plus auf die neue ID."""
    new_id = "event.haustuer_klingel"
    er.async_get(hass).async_update_entity(DING_ENTITY, new_entity_id=new_id)
    await hass.async_block_till_done()
    hass.states.async_remove(DING_ENTITY)
    hass.states.async_set(new_id, "2026-10-12T10:05:00.000+00:00", {"event_type": "ding"})
    hass.states.async_set(new_id, "2026-10-12T10:06:00.000+00:00", {"event_type": "ding"})
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.front_door_klingel").state == "on"


async def test_ding_entity_appears_later(hass: HomeAssistant, ring_entry: MockConfigEntry) -> None:
    registry = er.async_get(hass)
    registry.async_remove(DING_ENTITY)
    hass.states.async_remove(DING_ENTITY)
    hass.config.language = "de"
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    registry.async_get_or_create(
        "event", "ring", f"{DEVICE_API_ID}-ding", suggested_object_id="main_entrance_klingeln", config_entry=ring_entry
    )
    await hass.async_block_till_done()
    hass.states.async_set(DING_ENTITY, "2026-10-12T10:05:00.000+00:00", {"event_type": "ding"})
    hass.states.async_set(DING_ENTITY, "2026-10-12T10:06:00.000+00:00", {"event_type": "ding"})
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.front_door_klingel").state == "on"
