# Changelog

## Unreleased

## 26.12.7 – 22.12.2026

- **Fix:** removing the integration left the notice "Ring push messages are not arriving" under Repairs until the next restart. It now goes with it.

## 26.12.6 – 22.12.2026

- **New intercom under Repairs:** when you add another Ring Intercom to your account, Home Assistant's Ring integration sets it up only after a reload. This was only a line in the log; now a repair names the intercom, and confirming it reloads Ring and adds the intercom with all its functions. The repair goes away by itself if you reload Ring yourself. (Needs Home Assistant 2026.12.3 or newer, older versions learn about a new intercom only when Ring reloads.)

## 26.12.5 – 22.12.2026

- **Fix for Home Assistant 2026.12.3:** its Ring integration now lists a new intercom before it has set it up. If Ring Intercom Plus reloaded in that time (for example after setting a PIN), the new intercom got entities without a device that never showed a ring. It is now added when the Ring integration reloads; if it is the only intercom, the setup says to reload the Ring integration.
- **Fix:** changing Ring-to-Open or the unlock duration in Home Assistant could reset a setting changed in the Ring app in the last 5 minutes, and changing both at once (a scene) could lose one of them. The settings are now read right before each change.
- The reasons for "Retrying setup" are shown in your language (they were always German), and log lines and error details are in English instead of German.

## 26.12.4 – 20.12.2026

- **PIN no longer lost by accident:** opening Configure > PIN for the door opener and saving without typing anything used to remove the PIN, because the password field never shows the current one. An empty field now keeps the current setting; removing the PIN takes the new checkbox "Remove PIN" (shown only while a PIN is set).
- Clearer texts: the PIN protects only the door opener. The options, the action "Next ring opens for a time window", the README and the website now say that with a time window or a schedule anyone who rings opens the door, without the PIN.
- README and website: "New in 26.12" instead of 26.11; the website's fallback version line is current again.
- Tests: saving the PIN step without input keeps the PIN, "Remove PIN" removes it.

## 26.12.3 – 20.12.2026

- **More languages:** Ring Intercom Plus now speaks French, Dutch, Spanish and Italian too (entities, setup, options, messages, repair and action).
- **New intercom:** checked that a new intercom in the Ring account is added by itself. The Ring integration lists it only after a reload or a restart, and Ring Intercom Plus reloads together with it; the README said before that Ring Intercom Plus had to be reloaded by hand.
- Tests: a second intercom after a reload of the Ring integration (also against the real Ring integration of Home Assistant, which keeps its device list until it reloads).

## 26.12.2 – 20.12.2026

- **Fix:** when Ring did not answer the regular settings check (every 5 minutes), all entities went unavailable until the next check, so a ring in that time did not show and the door opener could not be used. Now only the entities that show those settings (Ring-to-Open, unlock duration, intercom type, unlock mode) go unavailable; ding, call active, last opened, the door opener, restart and the time window keep working.
- Setup stops with a clear message if the Ring account has no Ring Intercom, instead of adding Ring Intercom Plus without entities.
- Options: short hints under the PIN and schedule fields, including where to create a schedule helper.
- Tests: settings check failing, Ring account without intercom.

## 26.12.1 – 03.12.2026

- **Diagnostics download:** Settings > Devices & services > Ring Intercom Plus > three dots > Download diagnostics now gives the intercom settings, the state of Next ring opens, Last opened and missed push messages. PIN, names, IDs, the schedule helper and users are left out, so it can be attached to an issue.
- Tests: checked against Home Assistant 2026.12; the fake Ring entry in the tests now unloads the way Home Assistant 2026.12 expects from a core integration.

## 26.11.2 – 11.11.2026

- **Next ring opens with a time window:** new number "Next ring opens: time window" (1 to 480 minutes) and action `ring_plus.next_ring_opens` with an optional `duration`. 1 minute stays the default and works as before (the intercom's own 60 seconds). Longer windows are handled by Home Assistant: it opens the door when the next ring arrives by push, then the switch turns off. A ring seen only later through "Last activity" never opens the door. The window survives restarts and is never longer than 8 hours.
- **Schedule for Next ring opens (optional):** pick a schedule helper in the options. While it is on, every ring that arrives by push opens the door. Switching "Next ring opens" off pauses the schedule until it turns off, also across restarts.
- **Last opened:** new sensor with the time of the last opening and its source (`home_assistant` with the user, `auto_unlock`, `ring_app`, `ring_history`, `unknown`). It survives restarts.
- The options now start with a menu (PIN, schedule); changing one keeps the other.
- The switch "Next ring opens" stays available while the intercom settings cannot be read, and it now exists even if Ring does not return the user ID of the account (then only the 1 minute mode is missing), so it can always be switched off.
- The intercom's own 60 seconds survive a reload of Ring Intercom Plus: the switch keeps showing them and switching off still disarms the intercom.
- Home Assistant opens only for a new ring as Ring identifies it (its own id and time), not when the Ring integration repeats an earlier ring event, for example after an unlock or a restart.
- **Fix:** a reload of the Ring integration no longer counts as a ring or an unlock (its event entities come back with their old state); before, the ding sensor and the door opener briefly switched on. A ring event that the Ring integration repeats while the ring is still active (for example on the next unlock) no longer counts as a second ring.
- Tests: time window, schedule, restarts, repeated and old ring events (also against the real Ring integration of Home Assistant).

## 26.11.1 – 02.11.2026

- **Fix:** a cloud error while checking "Call active" no longer switches the sensor off during a call. The last known state is kept and checking continues until the usual limit.
- Tests: Ring Intercom Plus now also runs against the real Ring integration of Home Assistant, so a change there that breaks it shows up in the tests.

## 26.10.3 – 19.10.2026

- **Rings without push:** if the official Ring integration stops receiving its instant push messages (a known problem), Ring Intercom Plus now still detects a ring from the integration's regular "Last activity" check, about a minute later. A ring that arrives by push is never counted twice.
- **Repair issue:** after two rings in a row that only arrived through this fallback, Home Assistant shows a repair issue suggesting to reload or reconfigure the Ring integration. It disappears with the next ring that arrives by push.

## 26.10.2 – 19.10.2026

- **Fix:** A ring while the "Call active" polling is still running no longer starts a second polling chain.
- PIN comparison in constant time; an unreadable unlock duration value makes the entity "unknown" instead of
  crashing it.
- Errors while reading the settings are translated; a ring updates the entities only once.
- Tests: second ring during polling, settings errors, unreadable unlock duration.
- **Security:** Optional PIN for the door opener (Configure). With a PIN, `lock.unlock` opens only with the right
  code; the default stays without a PIN as before. The README clearly warns that voice assistants, dashboards and
  automations can open the real door.
- **Fix:** If the ding or unlock event entity of the Ring integration is renamed (or only shows up later), Ring Intercom Plus
  keeps listening; before, the handlers were bound to the old entity ID.
- **Fix:** If the Ring integration reloads or is removed, Ring Intercom Plus reloads too; before, its entities stayed
  "unavailable" with the old Ring object.
- The attribute of the switch "Next ring opens" is called `until` (translated) instead of `bis`.
- Error wrapper once in `entity.py` instead of copied five times; mypy strict; docstrings without installation
  specific entity IDs.
- New: `hacs.json`, `LICENSE`, `quality_scale.yaml` (honest: silver, gold with gaps). README with setup, options,
  removal and troubleshooting.
- Tooling: GitHub checks (ruff, mypy, translations, pytest with coverage limit, hassfest, weekly against the newest
  Home Assistant), `tools/pruefe-uebersetzungen.py`, `tools/next-version` from the shared template; template leftovers
  (ruff `dev/**`, mypy astral, pytest markers) removed.

## 26.10.1 – 16.10.2026

- **New version scheme:** From now on the version counts **year.month.release of the month**: `26.10.1` is the first
  release in October 2026, the next month starts at `.1` again (for example `26.11.1`). The jump from `1.0.2` to
  `26.10.1` is intended: Home Assistant and update tools see `26.10.1` as newer.

## 1.0.2 – 13.10.2026

- New icon: Ring logo with a "+" badge.

## 1.0.1 – 12.10.2026

- Own icon (intercom with plus) for the integrations page.

## 1.0.0 – 12.10.2026

First version: door opener (lock), ding, call active, next ring opens, unlock duration, Ring-to-Open, restart,
diagnostic sensors. Can replace the intercom functions of ring-mqtt.
