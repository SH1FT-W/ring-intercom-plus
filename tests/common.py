"""Nachgebaute Ring-Cloud + HA-Ring-Eintrag für die Tests."""

from __future__ import annotations

import copy
import json
import re
from types import SimpleNamespace
from typing import Any

DEVICE_API_ID = 123456
MAC = "aa:bb:cc:dd:ee:ff"
USER_ID = 98765

INTERCOM_SETTINGS: dict[str, Any] = {
    "config": json.dumps({"analog": {"unlock_duration": 3000, "audio_amp": 2}, "intercom_type": "analog"}),
    "intercom_type": "analog",
    "mic_index": None,
    "predecessor": "{}",
    "ring_to_open": False,
    "speaker_index": None,
    "unlock_mode": 0,
}


class FakeResponse:
    def __init__(self, data: Any) -> None:
        self._data = data

    def json(self) -> Any:
        return self._data


class FakeRing:
    """Ersetzt ring_doorbell.Ring.async_query; merkt sich alle Aufrufe."""

    def __init__(self) -> None:
        self.settings = copy.deepcopy(INTERCOM_SETTINGS)
        self.calls: list[tuple[str, str, Any]] = []
        self.active_call = [True, False]  # erste Abfrage: Gespräch läuft, danach vorbei
        self.rpc_error: dict[str, Any] | None = None
        self.active_call_error = False  # active_call schlägt fehl (Cloud-Hänger)
        self.profile: dict[str, Any] | None = {"id": USER_ID}
        self.profile_error = False

    async def async_query(self, url: str, method: str = "GET", json: Any = None, **_: Any) -> FakeResponse:
        self.calls.append((method, url, copy.deepcopy(json)))
        if url == "/clients_api/profile":
            if self.profile_error:
                raise RuntimeError("Profil nicht lesbar")
            return FakeResponse({"profile": self.profile})
        # Any device id answers the same (a second intercom shares the fake settings)
        if re.fullmatch(r"/devices/v1/devices/\d+/settings", url):
            if method == "PATCH":
                self.settings.update(json["intercom_settings"])
            return FakeResponse({"intercom_settings": copy.deepcopy(self.settings), "volume_settings": {}})
        if re.fullmatch(r"/commands/v1/devices/\d+/device_rpc", url):
            if self.rpc_error:
                return FakeResponse({"error": self.rpc_error})
            rpc = json["request"]["method"]
            result: dict[str, Any] = {"code": 0}
            if rpc == "active_call" and self.active_call_error:
                raise RuntimeError("Cloud hängt")
            if rpc == "active_call":
                result["active_call"] = self.active_call.pop(0) if self.active_call else False
            if rpc == "get_hw_revision":
                result["hw_revision"] = "RS-2"
            return FakeResponse({"id": json["request"]["id"], "jsonrpc": "2.0", "result": result})
        if re.fullmatch(r"/commands/v1/devices/\d+", url):
            return FakeResponse({})
        raise AssertionError(f"unerwartete URL {method} {url}")

    def rpcs(self, name: str) -> list[dict[str, Any]]:
        return [
            call[2]["request"]["params"]
            for call in self.calls
            if call[1].endswith("/device_rpc") and call[2]["request"]["method"] == name
        ]


def fake_intercom(api_id: int = DEVICE_API_ID, mac: str = MAC, name: str = "Front Door") -> SimpleNamespace:
    return SimpleNamespace(id=api_id, device_api_id=api_id, device_id=mac, name=name, kind="intercom_handset_audio")


_alert_ids = iter(range(1, 1_000_000))


def push_alert(hass: Any, kind: str, when: Any = None, alert_id: int | None = None) -> None:
    """Active alert of the Ring push listener, as the HA Ring integration keeps it (listen_coordinator.alerts)."""
    from homeassistant.util import dt as dt_util

    ring_entry = hass.config_entries.async_entries("ring")[0]
    stamp = (when or dt_util.utcnow()).timestamp()
    ring_entry.runtime_data.listen_coordinator.alerts[(DEVICE_API_ID, kind)] = SimpleNamespace(
        id=alert_id if alert_id is not None else next(_alert_ids), now=stamp, is_update=False
    )
