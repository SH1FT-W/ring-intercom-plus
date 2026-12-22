"""Türöffner als Schloss.

Normal „verriegelt“; Aufschließen öffnet die Tür und zeigt 5 s „aufgeschlossen“. Auch Öffnungen aus der
Ring-App oder per Auto-Öffnen erscheinen kurz als aufgeschlossen. Optional verlangt das Aufschließen eine PIN
(Optionen), damit Sprachassistent, Dashboard oder Automationen die Tür nicht ohne Code öffnen können.
"""

from __future__ import annotations

import hmac
from typing import Any

from homeassistant.components.lock import ATTR_CODE, LockEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import RingPlusConfigEntry
from .const import CODE_FORMAT, CONF_UNLOCK_CODE, DOMAIN
from .coordinator import IntercomCoordinator
from .entity import RingPlusEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: RingPlusConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    code = str(entry.options.get(CONF_UNLOCK_CODE) or "")
    async_add_entities(DoorLock(coordinator, code) for coordinator in entry.runtime_data.intercoms)


class DoorLock(RingPlusEntity, LockEntity):
    _uses_settings = False

    def __init__(self, coordinator: IntercomCoordinator, code: str) -> None:
        super().__init__(coordinator, "door")
        self._code = code
        # Ohne PIN bleibt alles wie bisher (kein Code-Feld); mit PIN prüft HA das Format, wir den Wert
        self._attr_code_format = CODE_FORMAT if code else None

    @property
    def is_locked(self) -> bool:
        return not self.coordinator.door_unlocked

    async def async_unlock(self, **kwargs: Any) -> None:
        # Constant-time comparison, so the response time reveals nothing about the PIN. As bytes: `\d` in the code
        # format also accepts digits of other scripts, which compare_digest refuses in a str
        if self._code and not hmac.compare_digest(str(kwargs.get(ATTR_CODE) or "").encode(), self._code.encode()):
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="wrong_code")
        user = None
        if self._context is not None and self._context.user_id:
            ha_user = await self.hass.auth.async_get_user(self._context.user_id)
            user = ha_user.name if ha_user is not None else None
        await self._run(self.coordinator.async_open_door(user))

    async def async_lock(self, **kwargs: Any) -> None:
        # Die Intercom „verriegelt“ von selbst; nichts zu senden
        return
