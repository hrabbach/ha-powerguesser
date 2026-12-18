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

## What is new in 0.8.0 (Settings)

0.8.0 builds on 0.7.0 "Panel First". It installs over 0.4.0 or later, including 0.7.0; restart Home
Assistant after the update and do one hard browser refresh (Ctrl+Shift+R) so the panel picks up the
new bundle.

- **All settings are in the panel** - a **Settings** area at the bottom of the **Training** tab (**LLM
  endpoint** with **Save and test** and the consent block, **Token and cost limits**, **Schedule**,
  **Learning options**) and of the **Devices** tab (**Phase power**, **Plug sessions**). Each card saves
  on its own and applies at once; the API key is write-only.
- **The settings moved** - **Configure** now opens one screen that points to the panel and changes
  nothing. If the panel is missing it says what to do, and the actions `powerguesser.learn` and
  `powerguesser.backfill_device` keep working without it.
- **Repairs notices open the right card** - a rejected API key and a reached limit each have a **Learn
  more** button that lands on the card.
- **Roll back… and Rename…** for a confirmed device, from the Devices tab.
- **Two things are gone** - merging one confirmed device into another (delete the duplicate device in
  Home Assistant instead, which **removes its entities**; it returns to **Review** as a candidate and
  **Merge into…** adds it to the other device as a proposal), and the capture list, notes and
  per-device totals of the old Configure screens (the panel shows the newest capture, and
  `powerguesser.capture_list` returns every stored one with its own result, but no totals). See
  [The PowerGuesser panel](docs/PANEL.md) and [Configuration](docs/CONFIGURATION.md).

Earlier releases added:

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
   endpoint on the **LLM endpoint** card: base URL (ending in `/v1`), API key if the endpoint
   needs one, and the model id. **Save and test** runs a short capability test that sends only a
   fixed test prompt — no household data.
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
