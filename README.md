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

## What is new in 0.6.0 (Share)

0.6.0 builds on 0.5.0 "Refine" and 0.4.0 "Teach & Review". It installs over 0.4.0 or later; restart
Home Assistant after the update and do one hard browser refresh (Ctrl+Shift+R) so the panel picks up
the new bundle.

- **Back-fill a device's past history** — a confirmed device used to count only from the moment you
  confirmed it. **Back-fill history…** is opt-in per device: it replays the same detection over your
  buffered data and shows a **preview** first (range, energy it would add, hours it skips, any plug
  warning). Nothing is written until you press **Write back-filled history**. You can run it again
  (the new range replaces the old one, never double-counts), remove exactly what was written, or
  cancel a replay while it runs. Also available as the `powerguesser.backfill_device` action.
- **Download a redacted profile file** — the **Share** tab builds a versioned profile bundle
  (schema v1) of what PowerGuesser has learned, with no names, entity IDs, dates or location. A
  preview shows the contents and the file's SHA-256. Building and downloading send nothing anywhere.
  An optional **power window** setting (off by default) can add one stretch of whole-house power.
  See [bundle-schema-v1.json](docs/bundle-schema-v1.json).
- **Upload it to the PowerGuesser project, with your consent** — uploading is **off by default**,
  needs **no account**, and has a consent of its own, separate from the LLM data-sharing notice. Upload
  manually or weekly, and withdraw at any time. An upgrade never turns it on. See
  [Privacy](docs/PRIVACY.md).

Earlier releases added:

- **0.5.0 Refine** — **Accept update** / **Discard update** for a device update right in the Devices
  tab, **dismiss and restore single runs** (never deleting buffer samples), and **merge a candidate
  into a confirmed device** as a proposal you accept or discard, with a one-step **Undo merge**.
- **0.4.0 Teach & Review** — **guided capture** of a device run (live or on a past window; see
  [Capturing a device run](docs/CAPTURE.md)), a **review panel** with evidence, per-run power traces,
  a weekday-by-hour heatmap and side-by-side compare, and a **devices view** with validation figures
  and drift status.

See [The PowerGuesser panel](docs/PANEL.md) for the Review, Capture, Devices and Share tabs.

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
3. Open the integration's options and enter your LLM endpoint: base URL (ending in `/v1`), API
   key if the endpoint needs one, and the model id. Saving runs a short capability test that
   sends only a fixed test prompt — no household data.
4. Confirm the data-sharing notice, then start a learning run with the `powerguesser.learn`
   service. Learning needs at least 7 days of usable history; validated candidates appear after
   about three weeks.
5. Review candidates under **Review device candidates** — in the options flow, or in the
   PowerGuesser panel in the sidebar — and confirm the ones you recognise.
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
