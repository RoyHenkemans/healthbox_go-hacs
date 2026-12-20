# Renson Healthbox Go for Home Assistant

Unofficial Home Assistant custom integration for the local HTTP API of the
Renson Healthbox Go. It does not use the Renson cloud and does not require an
API key.

> This project is based on observed Healthbox Go firmware behaviour. It is not
> affiliated with or supported by Renson.

## Features

- Multiple Healthbox Go units, each identified by its serial number
- UI config flow using a local hostname or IP address
- Reconfigure flow for a changed address
- Temperature, relative/absolute humidity, CO2, VOC, current ventilation and
  ventilation reason
- Wi-Fi signal/status, uptime, firmware and CO2 diagnostics
- Normal ventilation level (10–50%)
- Eco, Health and Intensive profiles
- Manual ventilation (10–200%, including boost above 100%) with duration up to 12 hours
- Boost preset and binary sensor for boost status
- CO2 threshold (500–2000 ppm) and humidity sensitivity
- Breeze mode and temperature threshold
- Extra quiet mode, reduction and daily start/end times

## Installation

Version 0.1.4 requires Home Assistant 2026.8 or later for `UnitOfRatio`.

### HACS custom repository

HACS installs from a **public GitHub repository**, not directly from a local
zip file. Publish this package as a repository while keeping the included
directory structure unchanged. The integration uses the separate
`renson-healthbox-go` communication library. Publish version 0.1.2 of the
included `library/` project to PyPI first (or use its TestPyPI release while
developing), because Home Assistant installs manifest dependencies from a
package index. Then:

1. Open HACS in Home Assistant.
2. Open the menu (three dots) and choose **Custom repositories**.
3. Enter the GitHub repository URL and select **Integration**.
4. Add the repository and install **Renson Healthbox Go**.
5. Restart Home Assistant.
6. Go to **Settings → Devices & services → Add integration** and search for
   **Renson Healthbox Go**.
7. Enter the local IP address or hostname. Repeat this step for every unit.

### Manual installation

1. Extract the release zip.
2. Copy `custom_components/healthbox_go` into the `custom_components` folder
   inside the Home Assistant configuration directory. The final path must be:
   `/config/custom_components/healthbox_go/manifest.json`.
3. Restart Home Assistant.
4. Add **Renson Healthbox Go** under **Settings → Devices & services**.

## Manual ventilation actions

The manual ventilation controls use the duration selected in Home Assistant (15 minutes by default). For an exact duration, use the integration action:

```yaml
action: healthbox_go.set_manual_override
data:
  device_id: YOUR_DEVICE_ID
  percentage: 50
  duration: 900
```

Turn the fan entity off to stop the override, or use:

```yaml
action: healthbox_go.stop_manual_override
data:
  device_id: YOUR_DEVICE_ID
```

`duration` is required. In the action editor select a duration from the
dropdown (default 15 minutes). YAML accepts the same duration in seconds:
5–60 minutes in 5-minute steps, then 2–12 hours in hourly steps.
Zero, omitted, out-of-range and nonstandard durations are rejected.

### Boost and humidity automations

Each Healthbox now has a **Temporary ventilation** number slider (10–200%)
and a **Temporary ventilation duration** selector (5 minutes to 12 hours;
default 15 minutes). Set the duration first and then move the slider to
the desired percentage, for example 150%. Any change starts a timed manual
override. Above 100% is simply a higher ventilation level; no extra mode
needs to be activated. The duration is stored separately for each Healthbox
in the HA config entry. Changing the duration only affects the next override.
While automatic mode is active, the slider shows the default manual level
(not the live airflow). Use **Current ventilation level** for live airflow
and **Manual override** or **Boost active** to check if the override is active.

To automate, use the standard **Number: Set value** action (`number.set_value`)
with the Temporary ventilation number entity and a value of 150 or 200.
The selected duration is applied automatically. Use
`healthbox_go.set_manual_override` to specify percentage and duration together
in one action; it accepts 10–200%.

The standard Home Assistant fan percentage is still limited to 0–100%;
the climate fan pop-up cannot extend that scale. The **Boost** preset is a
shortcut to 200% for the configured duration; existing fan controls remain
available. Add the Temporary ventilation number and duration selector to
the Climate dashboard as separate controls, or use them on the device page.
Turn off the manual fan to stop the override early.

The **Boost active** binary sensor reports whether the device has an active
override above 100%. The **Manual override remaining** sensor exposes remaining
seconds and **Current ventilation level** reports actual ventilation, including
values above 100%.

Example: boost for 15 minutes once relative humidity crosses 70%. Replace the
example entity and device ID with the actual IDs of the same Healthbox in HA.

```yaml
alias: Bathroom ventilation boost
triggers:
  - trigger: numeric_state
    entity_id: sensor.healthbox_go_relative_humidity
    above: 70
    for:
      minutes: 1
actions:
  - action: healthbox_go.set_manual_override
    data:
      device_id: YOUR_DEVICE_ID
      percentage: 200
      duration: 900
mode: single
```

The device ends the override automatically. A numeric-state trigger fires when
the threshold is crossed, not repeatedly while humidity stays above it.
The existing relative humidity sensor keeps its unique ID.
Integration version 0.1.4 continues to use library version 0.1.2.

## Local API endpoints used

The integration polls these endpoints and tolerates optional endpoints that a
firmware version does not expose:

- `GET /v1/constellation`
- `GET /v1/constellation/global`
- `GET /v1/decision/room`
- `GET /v1/decision/breeze`
- `GET /v1/decision/silent`
- `GET /v1/global/uptime`
- `GET /v1/wifi/client/status`
- `GET /v1/decision/room/sensor_presets`

Writes use the matching decision endpoints. The normal ventilation value is
converted against the unit's `nominal` calibrated base specification. Manual
override percentages are sent directly, and the CO2 lower threshold is kept at
250 ppm below the selected upper threshold, matching the Renson app.
The humidity preset endpoint uses a JSON array containing the `rh` preset.

## Polling and recovery (0.1.2)

The coordinator still schedules a refresh every 15 seconds after the previous
refresh completes. Every poll reads the same eight endpoints, sequentially.
Each client has its own request lock shared by reads and writes, plus a lock
preventing overlapping complete polls. Different devices remain independent.
Home Assistant's shared HTTP session remains owned by Home Assistant.

A GET that fails at transport level gets one application-level retry after
0.5 seconds. Each attempt has a 10-second timeout; the whole poll is capped at
30 seconds, including time waiting for a concurrent write. Writes, HTTP errors
and invalid JSON get no additional application-level retry. aiohttp itself may
transparently retry an idempotent request when a reused connection closes.
Responses are released with a context manager, including on cancellation.

Failed live-endpoint connections still fail the poll and surface through the
coordinator. Optional endpoint failures are logged at debug level and omitted
from that update; old values are not cached as fresh. A full-poll timeout also
fails the update. The next scheduled poll tries again without a permanent
slowdown. Error messages include the method, endpoint, host and exception type;
full-poll timeout messages identify the host and overall time budget.

For transport diagnostics, temporarily enable:

```yaml
logger:
  logs:
    custom_components.healthbox_go: debug
    renson_healthbox_go: debug
```

Publish the library 0.1.2 to PyPI before distributing the integration, whose
manifest pins that exact version. Keep both existing config entries; no device
or entity identifiers changed. A short direct-device smoke test is not a
substitute for observing both units for 24 hours after installation.

## Notes

- Give each Healthbox Go a DHCP reservation so its address stays stable.
- Home Assistant must be able to reach TCP port 80 on the Healthbox VLAN.
- The first release targets the observed local API schema (`schema_version: 2`)
  and firmware 1.3.3. Unknown optional fields are ignored.
- If the address changes, use **Reconfigure** on the integration entry. The
  serial number is checked so an entry cannot silently switch to another unit.

## Development checks

The repository includes workflows for Hassfest and HACS validation. Before
publishing, update `codeowners`, documentation and issue-tracker URLs in
`manifest.json` if the GitHub account or repository name differs.

## Home Assistant Core path

All product communication lives in the standalone asynchronous Python library
under `library/`; the integration injects Home Assistant's shared aiohttp
session. This separation is required for a future Home Assistant Core proposal.
See `CORE_PROPOSAL.md` for the deliberately smaller first-PR scope and remaining
publication/branding work.
