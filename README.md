# PowerGuesser

![PowerGuesser](custom_components/powerguesser/brand/icon.png)

PowerGuesser is a Home Assistant custom integration for non-intrusive load monitoring (NILM).
It learns the power fingerprints of individual household devices from the whole-house signal you
already have configured in the Energy dashboard, then estimates and tracks the energy use of
consumers that cannot be metered directly.

Day-to-day detection runs **locally and deterministically** from the learned signatures: no cloud
and no AI. An OpenAI-compatible LLM endpoint is used **only during the learning
(pattern-detection) phase**.

## Requirements

- Home Assistant **2026.11.0** or newer.
- Energy dashboard sources configured, including at least the grid `stat_rate` power entity
  (solar and battery are used when present).
- An OpenAI-compatible LLM endpoint (base URL, API key, model) for the learning phase.
- About **three weeks** of data before validated candidates can be discovered.

## Installation

PowerGuesser is installed as a custom repository in Home Assistant's built-in Marketplace (HACS
is part of HA since 2026.11).

1. Open **Settings → Devices & Services → Add Integration → Marketplace** and choose
   **"Add from link"** (custom repository).
2. Enter the repository URL:

   ```
   https://github.com/hrabbach/ha-powerguesser
   ```

3. Install **PowerGuesser** and restart Home Assistant.
4. Add the integration: **Settings → Devices & Services → Add Integration → PowerGuesser**.

[Add PowerGuesser to Home Assistant](https://my.home-assistant.io/redirect/hacs_repository/?owner=hrabbach&repository=ha-powerguesser&category=integration)

Listing PowerGuesser in the default catalog follows once the 0.x line is stable.

## What is sent to the LLM

The learning phase sends the LLM **power-data summaries** (event and cluster features derived
from your own buffer), never your raw history. Each device run you **capture** is also sent as a
**numeric example** in the next learning run — the run's step (W), duration, energy (Wh) and the
coarse hour and weekday, plus which digest cluster it falls in. Capture **labels** (and entity
names) are sent only if you opt in; the default is off. Before any request leaves your network you see a consent step that names the
destination host, whether it is local or remote, the scheme, the model, the token and byte
estimates, and whether entity names are included. A transport downgrade (for example HTTPS to
HTTP) requires fresh consent.

## What is new in 0.9.0 (Detection)

0.9.0 is about recognising confirmed devices more often. It installs over 0.4.0 or later, including
0.8.3; restart Home Assistant after the update and do one hard browser refresh (Ctrl+Shift+R). Not
every device is reliable yet: short runs and appliances that work in many steps can still be
missed or reported when they are off.

- **Steadier gross power** - it is published once the sources of a reading have settled, usually about
  half a second later than before, so it no longer uses values that are replaced a few milliseconds
  later and no longer skips meter readings beside a battery or solar sensor that writes only on change.
  When a sensor's value still comes late, gross power is published once more with it. A battery resting
  within 5 W or an inverter that goes offline at night no longer makes it unavailable, and the sample
  interval follows the meter.
- **Better detection** - the phase of a load is read over its whole switch-on, a switch-on that fits
  two devices is decided at the switch-off, and a device no longer stays `unavailable` after a run.
- **Updates instead of new candidates** - after a change of the sample interval, and for phase ranges
  learned before 0.9.0, a confirmed device is offered an update. For the phase ranges this needs
  enough runs with phase data. Nothing changes until you press **Accept update**; do not go back to
  0.8.x after accepting one.
- **LLM addresses that name their own API version**, such as Google's address for Gemini, are used as
  entered.

Earlier releases added:

- **0.8.0 Settings** — **all settings are in the panel** (on the **Training** and **Devices** tabs;
  **Configure** only points there, see [Configuration](docs/CONFIGURATION.md)), Repairs notices that
  open the right card, and **Roll back…** and **Rename…** for a confirmed device. Merging one
  confirmed device into another was removed.
- **0.7.0 Panel First** — the **Training** tab (start, cancel and follow a learning run, the last 20
  runs, the next scheduled run, **Run validation**) and a **resemblance hint** on Review (**Resembles
  {device}**, never merges by itself).
- **0.6.0 Share** — **Back-fill history…** for a confirmed device (preview first, nothing written
  until you press **Write back-filled history**, removable again), a redacted **profile file** built
  on the **Share** tab (schema v1, see [bundle-schema-v1.json](docs/bundle-schema-v1.json)), and its
  **consent-gated upload** to the PowerGuesser project (off by default, no account, withdraw at any
  time; see [Privacy](docs/PRIVACY.md)).
- **0.5.0 Refine** — **Accept update** / **Discard update** for a device update right in the Devices
  tab, **dismiss and restore single runs** (never deleting buffer samples), and **merge a candidate
  into a confirmed device** as a proposal you accept or discard, with a one-step **Undo merge**.
- **0.4.0 Teach & Review** — **guided capture** of a device run (live or on a past window; see
  [Capturing a device run](docs/CAPTURE.md)), a **review panel** with evidence, per-run power traces,
  a weekday-by-hour heatmap and side-by-side compare, and a **devices view** with validation figures
  and drift status.

See [The PowerGuesser panel](docs/PANEL.md) for the Review, Capture, Devices, Share and Training tabs.

## Accuracy

<!-- accuracy-table:start -->
The accuracy report status is 'none', so every class reads not validated (no validation report has been published for this release).

| Class | Description | Status | Passing peers | Median energy error % | Max energy error % | Holdout events |
| --- | --- | --- | --- | --- | --- | --- |
| switched_under_0.5kw_1_level | Switched load, under 0.5 kW, single level | not validated |  |  |  |  |
| switched_under_0.5kw_multi_level | Switched load, under 0.5 kW, multi level | not validated |  |  |  |  |
| switched_0.5_1.5kw_1_level | Switched load, 0.5-1.5 kW, single level | not validated |  |  |  |  |
| switched_0.5_1.5kw_multi_level | Switched load, 0.5-1.5 kW, multi level | not validated |  |  |  |  |
| switched_1.5_3kw_1_level | Switched load, 1.5-3 kW, single level | not validated |  |  |  |  |
| switched_1.5_3kw_multi_level | Switched load, 1.5-3 kW, multi level | not validated |  |  |  |  |
| switched_over_3kw_1_level | Switched load, over 3 kW, single level | not validated |  |  |  |  |
| switched_over_3kw_multi_level | Switched load, over 3 kW, multi level | not validated |  |  |  |  |
| program_under_0.5kw_1_level | Program appliance, under 0.5 kW, single level | not validated |  |  |  |  |
| program_under_0.5kw_multi_level | Program appliance, under 0.5 kW, multi level | not validated |  |  |  |  |
| program_0.5_1.5kw_1_level | Program appliance, 0.5-1.5 kW, single level | not validated |  |  |  |  |
| program_0.5_1.5kw_multi_level | Program appliance, 0.5-1.5 kW, multi level | not validated |  |  |  |  |
| program_1.5_3kw_1_level | Program appliance, 1.5-3 kW, single level | not validated |  |  |  |  |
| program_1.5_3kw_multi_level | Program appliance, 1.5-3 kW, multi level | not validated |  |  |  |  |
| program_over_3kw_1_level | Program appliance, over 3 kW, single level | not validated |  |  |  |  |
| program_over_3kw_multi_level | Program appliance, over 3 kW, multi level | not validated |  |  |  |  |

Figures come from one household's holdout validation (plug-masked shadow models replayed on the most recent 7 days). A class reads validated only when at least two plug devices of that class pass; other installations may differ, and every unvalidated device carries `unvalidated: true`.
<!-- accuracy-table:end -->

## Known limitations

- This is a **0.x release**: the hardware UAT is still open, so version 1.0.0 comes later.
- **30 s meters are the design baseline**, not an edge case. Faster meters unlock finer features
  when available.
- Step detection needs an **effective interval of 45 s or less**. Coarser sampling disables it.
- program devices cannot be merged in v0.x: neither as a merge source nor as a merge target.
- After an update the panel needs **one hard browser refresh**; a normal reload can keep serving the
  old panel.
- A custom repository's update can take up to 48 hours to be offered by the Marketplace.

## Licence

PowerGuesser is licensed under the **Apache License, Version 2.0**. See [LICENSE](LICENSE) and
[NOTICE](NOTICE).

## Quick start

1. Install PowerGuesser as described above and restart Home Assistant.
2. Add the integration: **Settings → Devices & Services → Add Integration → PowerGuesser**.
   Setup detects your gross power sources and metered devices from the Energy dashboard. The
   sign self-check needs up to about 45 minutes of data before it can flag a problem.
3. Open the PowerGuesser panel in the sidebar, go to its **Training** tab and enter your LLM
   endpoint on the **LLM endpoint** card: base URL (the address from your provider's
   documentation, without `/chat/completions`), API key if the endpoint needs one, and the model
   id. **Save and test** runs a short capability test that sends only a fixed test prompt — no
   household data.
4. Confirm the data-sharing notice, then start a learning run with the `powerguesser.learn`
   service. Learning needs at least 7 days of usable history; validated candidates appear after
   about three weeks.
5. Review candidates on the panel's **Review** tab and confirm the ones you recognise.
   Confirming creates a device with power and energy sensors that PowerGuesser estimates
   locally. You can also **teach** a run directly: see [Capturing a device run](docs/CAPTURE.md).

## Usage examples

Call the services from **Developer Tools → Actions** or from an automation:

```yaml
# Start a learning run in the background (needs an LLM endpoint, a confirmed
# data-sharing notice and at least 7 days of usable history)
action: powerguesser.learn
```

```yaml
# See the exact request body the next learning run would send to the LLM
# endpoint, without sending anything. The API key and headers are never included.
action: powerguesser.preview_learning_payload
response_variable: payload
```

```yaml
# Measure each plug-metered device's estimate against its own plug readings
# over the most recent holdout window. Runs locally, sends nothing to the LLM.
action: powerguesser.run_validation
response_variable: report
```
