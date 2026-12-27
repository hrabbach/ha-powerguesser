<!-- generated-by: gsd-doc-writer -->
# Configuration

PowerGuesser is a Home Assistant custom integration. **It uses no environment variables and no config files of its own** — everything is configured in the Home Assistant UI — the integration's config flow for setup and the PowerGuesser panel for every setting — and persisted by Home Assistant in the config entry (`.storage/core.config_entries`) and in integration-owned storage files under `/config/.storage/`.

## Where configuration lives

| Location | Content |
| --- | --- |
| Config entry `data` | LLM endpoint settings: base URL, API key, model, probe profile. Written by the panel's **LLM endpoint** card after a successful test (**Save and test**). |
| Config entry `options` | Phase mapping, learning schedule, token/cost caps, name sharing, validation toggle. Written by the panel's other settings cards (see [Settings](#settings)). |
| Config entry subentries | Confirmed devices (`device` subentries). Devices are created only by confirming a learning candidate in the panel's **Review** tab — clicking the subentry "Add device" button aborts with the `use_review` reason directing you there. A device's **Configure** action in *Settings → Devices & services* only renames it (its entity IDs, history and energy total are kept). |
| `/config/.storage/powerguesser.*` | Runtime stores owned by the integration: sample-interval profile, learning state, candidates, consent record, review decisions, plug sessions (`powerguesser.review_sessions`), dismissed runs (`powerguesser.dismissals`), device records and hot device state, capture records (`powerguesser.captures`), history back-fill records (`powerguesser.backfill`), shadow/validation data, and the upload consent and upload status (`powerguesser.share_upload`). These are managed by the integration; do not edit them by hand. |
| `/config/powerguesser/` | SQLite sample buffer (`buffer.sqlite`), plus the `learning/` working directory with `prepare/` and `validation/` nested inside it, and the sibling `backfill/` (cached back-fill previews) and `export/` (built profile bundles) directories. The `learning/` directory is wiped on each full learning run; `backfill/` and `export/` are not nested under it for that reason. |

Energy dashboard sources (grid / gross power sensors and metered devices) are **not** configured in PowerGuesser at all — they are read automatically from Home Assistant's Energy preferences. Setup aborts with an explanatory message if no usable gross source exists.

PowerGuesser's own device sensors can be added to the Energy dashboard's individual devices: an entry whose energy sensor belongs to PowerGuesser is skipped, so it is never treated as plug-metered, subtracted from gross or remainder power, or used for validation. Use the same device's PowerGuesser power sensor in its power field, or leave that field empty; pairing another integration's energy sensor with a PowerGuesser power sensor raises the `self_reference` Repairs warning and the power field is ignored.

## Config flow (initial setup)

*Settings → Devices & services → Add integration → PowerGuesser.*

- Single-instance only: adding a second entry aborts with `single_instance_allowed`.
- Setup creates the entry with empty `data`; all real configuration happens afterwards in the panel.
- Setup aborts early if the Energy dashboard has no usable power source (see the abort reasons in `strings.json`).

## Settings

Every setting is edited in the **PowerGuesser panel** (see [The PowerGuesser panel](PANEL.md#settings)): the **Training** tab holds the **LLM endpoint**, **Token and cost limits**, **Schedule** and **Learning options** cards, the **Devices** tab holds **Phase power** and **Plug sessions**, and the **Share** tab holds the power-window toggle. Each card saves on its own and applies at once, with no restart.

**Configure** (the gear on the integration's entry in *Settings → Devices & services*) only points to the panel: it opens one screen with a link to it and changes nothing. There is no other place to edit a setting.

Two direct links open a card in the panel, and the Repairs notices use them: `/powerguesser/training/llm` opens the Training tab with the focus on the **LLM endpoint** card, and `/powerguesser/training/budget` opens it on the **Token and cost limits** card. The bare `/powerguesser` and any other sub-path open the **Review** tab.

### Without the panel

If the panel is missing — the sidebar shows no PowerGuesser entry (a non-admin never sees it, by design), or **Configure** says the panel is not available right now — there is no other place to edit a setting, so settings cannot be changed until the panel is back:

- check the Home Assistant log for PowerGuesser messages;
- reload the PowerGuesser integration or restart Home Assistant;
- reinstall PowerGuesser if the panel stays missing.

Nothing stored is lost while the panel is away. While the integration is loaded, two actions work without the panel (call them from *Developer tools → Actions* or an automation): `powerguesser.learn` starts a learning run, and `powerguesser.backfill_device` back-fills one confirmed device's past energy statistics. Both are described under [Learning, validation and back-fill actions](#learning-validation-and-back-fill-actions).

### Phase mapping (`phase_l1`, `phase_l2`, `phase_l3`, `invert_phases`)

The panel's **Phase power** card (Devices tab). Optional. Assign up to three power sensors (`sensor` with device class `power`) to phases L1–L3 so per-phase readings can be reconciled against the grid meter.

- Leaving all three empty clears the mapping.
- Validation rejects: the same entity in two fields (`duplicate_phase`), a PowerGuesser-owned sensor (`phase_self_reference`), and an entity that is already a gross/metered Energy source (`phase_is_source`).
- The **Phase check** compares the live phase sum with the grid reading and says whether it looks consistent, inverted or simply different. It is advisory and never blocks a save; **Invert phase sign** (`invert_phases`) is yours to set. The stored flag stays as saved when another card is saved.
- The card shows one read-only line, **Power sensors on your grid meter's device**, naming the power sensors found on the same Home Assistant device as the grid meter (or "none found"). It maps nothing and changes nothing you can save.

### LLM endpoint (`llm_base_url`, `llm_api_key`, `llm_model`)

The panel's **LLM endpoint** card (Training tab). Required before any learning run. Points PowerGuesser at an OpenAI-compatible chat-completions endpoint.

| Field | Required | Notes |
| --- | --- | --- |
| `llm_base_url` | Yes (to use LLM features) | Must be `http` or `https`, no userinfo, query, or fragment. Enter the address from your provider's documentation without `/chat/completions`; requests go to `{base_url}/chat/completions`. If a part of the path names an API version (`v1`, `v1beta`, `v4`), the address is used as entered; otherwise `/v1` is added. An address that needs `/v1` after another version, such as `https://api.cloudflare.com/client/v4/accounts/<id>/ai/v1`, must be entered with that `/v1`. Emptying the field over a saved endpoint turns the button into **Remove endpoint**, which clears the whole LLM configuration. |
| `llm_api_key` | No | Sent as `Authorization: Bearer …` when non-empty; local endpoints without auth work with an empty key. A stored key is reused only when scheme, host, and port of the new URL match the stored one — it is never forwarded to a different origin. Tick **Remove the stored API key** (`llm_clear_key`) to drop the stored key. |
| `llm_model` | Yes (when a base URL is set) | Model name sent in the request body. |

**Save and test** runs a capability probe (per-rung timeout 90 s) against the endpoint: it walks a strategy ladder, determines whether the endpoint wants `max_completion_tokens` or `max_tokens` and whether it accepts `temperature`, and verifies the model returns the expected JSON. The resulting profile is stored in the config entry as `llm_probe`. Failures surface as `invalid_auth` (401/403), `cannot_connect`, or `model_unusable`; the card names the cause in words and saves nothing. If the endpoint answers with a different model than requested (router fallback), the mismatch is stored and logged but not failed.

### Learning, limits and schedule (options)

Consent for sharing data with the LLM endpoint is not one of these options: it is granted in the PowerGuesser panel's **LLM endpoint** card, where **Grant consent** sits in the consent block under the endpoint fields, or through the Repairs/notification prompt the first time a learning run needs it. Either way it is stored per endpoint origin (scheme + host + port) together with the name-sharing flag, and changing the endpoint origin or the `share_entity_names` flag asks again.

The options below are edited on the panel's Training tab: the token, price and cost keys on **Token and cost limits** (**Save limits**), the three schedule keys on **Schedule** (**Save schedule**) and the rest on **Learning options** (**Save options**).

| Option key | Required | Default | Description |
| --- | --- | --- | --- |
| `share_entity_names` | Yes | `false` | Share entity/device names with the LLM. Off = anonymised labels. Changing it invalidates stored consent. |
| `max_tokens_per_call` | Yes | `32000` | Max output tokens per LLM call (256–1 000 000). Must not exceed `run_output_tokens`. Reasoning models need headroom — they spend hidden reasoning tokens inside this budget. |
| `run_input_tokens` | Yes | `300000` | Input-token cap per learning run (1 000–1 000 000 000). |
| `run_output_tokens` | Yes | `256000` | Output-token cap per learning run (1 000–1 000 000 000). |
| `month_input_tokens` | Yes | `2000000` | Monthly input-token cap (1 000–1 000 000 000). |
| `month_output_tokens` | Yes | `600000` | Monthly output-token cap (1 000–1 000 000 000). |
| `price_input_per_1m` | No | unset | Price per 1M input tokens (0–1000, step 0.001), in your own currency. Only stored when set. |
| `price_output_per_1m` | No | unset | Price per 1M output tokens. Only stored when set. |
| `month_cost_limit` | No | unset | Monthly cost cap (0.01–100 000). Requires both prices to be set (`cost_limit_needs_prices` otherwise). |
| `schedule` | Yes | `off` | `off` or `weekly` automatic learning runs. |
| `schedule_weekday` | Yes | `sun` | Weekday for the weekly run (`mon`–`sun`). |
| `schedule_time` | Yes | `03:00:00` | Time of day for the weekly run (local time). |
| `truncation_guard` | Yes | `true` | Guards against truncated LLM JSON responses. |
| `validate_after_learning` | Yes | `false` | After each successful learning run, run the local holdout validation automatically. Sends nothing to the LLM. |

Hitting a token or cost cap pauses learning and raises a `learning_capped` repair issue; its "Learn more" button opens the **Token and cost limits** card.

### Review candidates & plug sessions

These panel actions manage learned devices rather than settings: on the **Review** and **Devices** tabs, confirming/dismissing candidates, accepting or discarding proposed parameter updates, rolling back device versions, merging candidates into a device (and undoing the last merge), renaming, dismissing or restoring individual runs, and, on the **Plug sessions** card of the Devices tab, starting/ending plug sessions (assigning a plug power sensor to a candidate or device to gather validation data). No persistent options are written here; decisions are stored in the integration's own stores (see above). Merging one *confirmed* device into another is not offered: see [Merging two confirmed devices](PANEL.md#merging-two-confirmed-devices).

Dismissing a run leaves that occurrence out of evidence, refits and LLM examples for every candidate and device; the run stays in the buffer, validation figures do not change, and a dismissed run can be restored. Dismissing a run that is a smart-plug-labelled capture asks for an extra confirmation, because it is measured ground truth.

Selecting a candidate — or a confirmed device — in the panel shows an **evidence** block, with run times in the Home Assistant time zone:

- a summary with the total run count and the observation span;
- the newest 5 occurrences (date, start, duration, step W, Wh), then "…and N more";
- a **Rhythm** summary (typical time of day and typical gap), suppressed below 5 runs;
- a **Profile** (typical step W, duration, Wh per run, Wh per day, and the phase when phase channels exist) — a missing value is shown as unknown, never as `0`;
- **Hints** under an explicit heuristic label (few runs, wide step spread, short coverage).

The hints describe the data behind the candidate; they are **heuristics, not an accuracy figure**, and no percentage is ever shown.

The evidence block has four states. It is **"being computed"** in the background right after a restart or an upgrade from an earlier version — check again in a few minutes. It becomes **ready** once the background `evidence` worker stage has run. After a run of failed refresh attempts it reads "**Evidence unavailable, will retry at the next learning run**". A confirmed device shows the same block, replayed from its **active learned parameters**, so it is directly comparable to the candidate it came from. Review is read-only: it never starts a learning or evidence job, and the background refresh sends nothing to the LLM endpoint.

The candidate and device details also show a **Weekday-and-hour heatmap**: a 7 × 24 table of how many detected runs start in each wall-clock hour, with the run count printed in every non-empty cell (so the cells always add up to the total run count). The hours are bucketed by wall clock in the **Home Assistant time zone** (correct across a clock change), so the heatmap matches the times you see in the panel; without a usable time zone the section reads **"heatmap unavailable"** rather than guessing UTC. The current evidence format is version 2: stored evidence from an earlier version is recomputed **once** in the background after the upgrade (it reads "being computed" until then), and that one-time recompute is what adds the heatmap.

Plug sessions (the **Plug sessions** card on the panel's Devices tab) assign a plug power sensor to a candidate or device to gather validation data; a candidate-target plug reading is subtracted from the remainder while the session is active, a confirmed device's own sensors keep running. Sessions stay open until you end them or their end date passes.

### Profile sharing (`share_power_window`)

| Option key | Required | Default | Description |
| --- | --- | --- | --- |
| `share_power_window` | No | `false` (absent reads as off) | Include the power window in shareable profiles. |

A shareable profile is built, previewed and downloaded in the PowerGuesser panel, on the **Share** tab; the **Power window** card of that tab carries this one toggle. It is a consent of its own, separate from `share_entity_names`: turning names sharing on never turns it on, and the other way round. Saving it does not reload the integration and does not touch learning.

When on, a profile built afterwards also contains a window of the last 28 days of whole-house power and unexplained (residual) power as means of at least 5 minutes, with times relative to the window start (no dates or clock times). The setting is read once when a build starts; changing it afterwards marks a shown preview as out of date until you build again. The setting itself sends nothing: uploading a file to the PowerGuesser project needs the separate upload consent on the Share tab (see [PRIVACY.md](PRIVACY.md) for what is sent and how long it is kept), and changing this setting pauses an active upload consent until it is given again.

## Required vs optional at a glance

- **Required for learning to run**: an LLM endpoint (base URL + model), a granted consent for that endpoint origin, at least 7 days of usable history (`MIN_LEARNING_DAYS`) and a measured sample interval (the Effective sample interval sensor's `interval_assumed` attribute is `false`; this normally happens within minutes of setup and a measured interval is kept across restarts). A missing LLM endpoint surfaces as the `llm_auth` repairs issue, and a missing consent as the `learning_consent` repairs prompt; insufficient history creates no repairs issue — it only blocks the run with the `insufficient_data` reason. While the interval is still assumed, a start is refused with the `interval_assumed` reason; the learning status is not changed and no repairs issue is raised.
- **Optional**: phase mapping, API key (for auth-less local endpoints), prices and cost limit, weekly schedule (default off), name sharing (default off), validation-after-learning (default off).

## Defaults

Defaults are applied when an option has never been saved. The token/cost cap and schedule defaults are defined in `custom_components/powerguesser/const.py` (`DEFAULT_*` constants); the `share_entity_names` (`false`) and `truncation_guard` (`true`) defaults are inline literals in `settings.py` and `learning.py`. Token and cap defaults:

| Setting | Default |
| --- | --- |
| `max_tokens_per_call` | 32 000 |
| `run_input_tokens` | 300 000 |
| `run_output_tokens` | 256 000 |
| `month_input_tokens` | 2 000 000 |
| `month_output_tokens` | 600 000 |
| `schedule` | `off` (weekly default: Sunday 03:00:00) |
| `share_entity_names` | off |
| `truncation_guard` | on |
| `validate_after_learning` | off |

Fixed (non-configurable) limits from `const.py` include: LLM request timeout 600 s (connect 15 s), 3 attempts with 2 s backoff, 256 KiB max response size, 60 s buffer flush interval, 10 s hub tick.

## Per-environment overrides

None. Home Assistant config entries are per-instance: there is no dev/staging/production layering, no `.env` files, and no `NODE_ENV`-style switching. To replicate a setup on another Home Assistant instance, configure the same options in its UI; the stored LLM API key and consent records are per-instance and are never exported. A diagnostics download includes the latest LLM endpoint probe result, with the base URL and the API key **redacted**. Its upload block shows no part of the sharing ID (the Share tab shows the first 8 characters to you only), and the `share_endpoint` override (a developer option, see [Development](DEVELOPMENT.md)) and any non-default collection origin are redacted.

## Learning, validation and back-fill actions

Besides the panel, PowerGuesser registers these actions (call them from *Developer tools → Actions* or an automation). `learn` and `backfill_device` also work when the panel is not available (see [Without the panel](#without-the-panel)). The Learn button entity (`button.powerguesser_learn`) is the same as `learn`.

| Action | Purpose |
| --- | --- |
| `learn` | Start a learning run in the background. Needs an LLM endpoint, a granted consent, at least 7 days of usable history and a measured sample interval. |
| `preview_learning_payload` | Return the exact request body the next learning run would send to the LLM endpoint, without sending anything. The API key and headers are never included. |
| `run_validation` | Measure each plug-metered device's estimate against its own plug readings over the most recent holdout window. Runs locally; optional `synthetic_overlap` (default `false`) adds a clearly labelled synthetic overlap block. |
| `backfill_device` | Back-fill one confirmed device's past energy statistics (see [Admin back-fill action](#admin-back-fill-action)). |
| `capture_*` | Seven capture actions (see [Admin capture actions](#admin-capture-actions)). |

## Guided capture

Guided capture teaches PowerGuesser one real device run without waiting for a learning pass. A
captured run gives you an immediate local **preview candidate** in Review **and** a labelled
example for the next learning run. Captures stay local, except that **every settled capture
becomes a numeric example in the next learning run** — numbers only (step, duration, energy,
hour, weekday and cluster). The capture's **label** is sent only when you have opted in to
`share_entity_names` (default off). You can start, stop and review captures from the dashboard,
the review panel's **Capture** tab (live, or drawing a window
on the residual chart with a read-only preview before you create), or the admin services described
at the end of this section.

### Capture from the dashboard

Four hub-level entities and one sensor drive a capture without any service call:

| Entity | Purpose |
| --- | --- |
| `sensor.powerguesser_capture_status` | Enum: `idle`, `recording` or `resolving`. |
| `button.powerguesser_start_capture` | Start a live capture using the select and label below. |
| `button.powerguesser_stop_capture` | Stop the open live capture. |
| `select.powerguesser_capture_target` | The kind of target: `new_device`, `candidate` or `device`. |
| `text.powerguesser_capture_label` | The target's name or id (max 64 characters). |

`select.powerguesser_capture_target` and `text.powerguesser_capture_label` restore their value
after a Home Assistant restart.

The **label** has two uses:

- For `new_device` it is the new device's name.
- For `candidate` and `device` it names the target, by display name or by signature id / device
  uuid, resolved the same way the services resolve it. An unknown or ambiguous name is refused
  with the error that lists the choices.

An **empty label** on `new_device` starts an unlabelled capture; it appears in Review at once as
"Unnamed capture" and is named later with the normal Review rename. An empty label on `candidate`
or `device` is refused. The label entity is cleared after a successful start; from the moment you
type it until then its state is kept in the recorder history so a rename and the capture agree.

The status sensor carries `capture_id`, `target_kind`, `target_name` and `started_at` for the open
capture, and a `last_result` summary (quality, reason, `near_twin`, `earlier_runs`) of the newest
finished capture. Nothing ticks: the state changes only on a transition.

### Capture insight

A capture that snaps to a rise/fall pair carries three read-only insights (the Capture tab shows the newest capture's; `powerguesser.capture_list` returns them for every stored capture, oldest first, as `result.similar`, the near-twin flag and twin inside it, and `earlier_runs`):

- **Most similar** — up to three candidates and confirmed devices, each with a similarity score,
  its step (W) and duration, computed from the capture's own tolerance box and the learned boxes.
- **Near twin** — a plain flag when a candidate or device is the same load as the capture: their
  state boxes claim the capture's run, or their features sit within the tolerance distance, in
  either direction. The named twin may sit outside the short list.
- **Earlier runs matched** — how many runs already in the buffer the captured signature would have
  matched, with the **basis** naming the days actually covered (a shorter buffer names the shorter
  span). It is computed once when the capture settles, never recomputed.

The insight is **advisory only**. It never blocks Confirm, and it is not an accuracy figure.

### Captures in learning runs

Every capture that finishes with a snapped pair becomes one numeric **example** in the next
learning run. Each example line carries an opaque id (`e1`, `e2`, …), an opaque group token (`t1`,
…), a quality verdict (`clean`, `contaminated`, `ambiguous`), the rise and fall step, the duration,
the energy (Wh), the coarse hour and weekday and the digest cluster the run falls in. It carries
**no timestamp** and no capture id.

- **Labels** are sent only under the `share_entity_names` opt-in, in a separate `<example_names>`
  block; without the opt-in only the opaque ids appear. A label names the load; it never tells the
  model how many states or clusters the load has.
- **Budget.** Examples share a byte budget derived from the run's input-token cap. What does not
  fit is left out and counted: `examples_left_out n=K` in the payload, `captures_left_out` in the
  preview action's response and `captures_left_out_this_run` on the learning status sensor. The
  order is deterministic (one example per target first, then newest first, ties by capture id).
- **Verdict.** The model may return an optional per-example verdict `consistent`, `inconsistent`
  or `cannot_tell`, keyed by example id. It is stored and returned as `llm_verdict` by
  `capture_list`; it never changes a candidate, a preview or a device.

The preview action's body is byte-identical to the body the learning run sends (tested), so what
you preview is exactly what leaves your network.

### Device updates from captures

Clean captures aimed at a **confirmed device** are batched into the next learning run:

- The run's `capture_refit` stage refits the device on its clean captured runs and the rows it
  already claims, then the existing **no-regression gate** decides: the refit is judged on
  validation days that **exclude every captured window**, so a capture can never validate the
  update it informed.
- At most one pending proposal exists per device. A newer gated update replaces an unaccepted one
  (the supersession is recorded on the device). Accept it on the device's
  **Update available** card in the panel (**Accept update**), which appends a new version that
  **rollback** can undo. Nothing changes in place without your Accept.
- **Many capture-driven refits end with no proposal.** A few extra runs rarely move the learned
  boxes (state boxes are fitted from percentiles widened by 5 %), so the value is mostly better
  coverage for a run the active version missed, not a new accuracy claim.
- **Contaminated and ambiguous captures never train** a proposal; they stay as labelled examples
  only, and the UI says so.
- The **replay check** ("would the active version have claimed this run?") is returned by
  `capture_list` as `replay` (with `would_claim`) for a capture aimed at a confirmed device, as
  **evidence only**; it never decides whether an update is proposed. A capture that is not used for
  retraining reads `not_teaching` under `attached_as`.

### Corrected phase ranges for older devices

A confirmed device that still carries a phase range from before 0.9.0 (no whole-step basis stamp)
is offered a corrected-range update by the next weekly or manual learning run, once the effective
sample interval is measured; a run is refused while the interval is still assumed, as since
0.8.2b2. The run's `range_refit` stage re-fits the device on the whole-step phase read and offers
the result as a normal pending proposal: nothing about the device changes until you accept it on
the **Update available** card, and discarding it leaves the device as it was. After a discard
the next learning run may offer the corrected ranges again, like any other update. No update is
offered when a state would lose its phase check because fewer than five runs carry phase data; the
device then keeps its present ranges.

### Automation event and recipes

When a capture reaches a terminal state, PowerGuesser fires one `powerguesser` event with
`type: capture_finished`, after the record is saved. The states are `done`, `failed`, `cancelled`
and `interrupted`; a capture that times out is `interrupted` with `reason_code: timeout`, and a
restart fires one event per capture it marks `interrupted`.

| Event data key | Meaning |
| --- | --- |
| `type` | Always `capture_finished`. |
| `capture_id` | The capture's id; read the label with `powerguesser.capture_list`. |
| `state` | `done`, `failed`, `cancelled` or `interrupted`. |
| `quality` | `clean`, `contaminated`, `ambiguous` or `none` (null without a pair). |
| `reason_code` | The terminal or refusal reason (`timeout`, `settle_error`, …), else null. |
| `target_kind` | `new_device`, `candidate` or `device`. |
| `target_id` | The opaque target id (signature id or device uuid), else null. |
| `step_w` | The captured rise step in W, else null. |
| `duration_s` | The run duration in seconds, else null. |
| `energy_wh` | The run energy in Wh, else null. |
| `near_twin` | Whether the capture is a near twin of an existing candidate or device. |
| `earlier_runs` | How many earlier buffer runs the captured signature would have matched, else null. |

The event carries **no label and no target display name** — a bus event is recorded and visible to
every websocket subscriber. Read the label with `powerguesser.capture_list` using the event's
`capture_id`.

**NFC tag** — one tag starts a capture, a second stops it:

```yaml
- alias: Kettle capture — start (NFC)
  triggers:
    - trigger: tag
      tag_id: kettle-start
  actions:
    - action: powerguesser.capture_start
      data:
        label: Kettle
        target_type: new_device
        target: Kettle
```

```yaml
- alias: Kettle capture — stop (NFC)
  triggers:
    - trigger: tag
      tag_id: kettle-stop
  actions:
    - action: powerguesser.capture_stop
```

**Voice** — a spoken command starts and stops a capture:

```yaml
- alias: Kettle capture — voice
  triggers:
    - trigger: conversation
      command:
        - start kettle capture
  actions:
    - action: powerguesser.capture_start
      data:
        label: Kettle
        target_type: new_device
        target: Kettle
```

```yaml
- alias: Capture — stop by voice
  triggers:
    - trigger: conversation
      command:
        - stop capture
  actions:
    - action: powerguesser.capture_stop
```

**Physical button** — set the target and label entities, then press the start button:

```yaml
- alias: Capture — button start
  triggers:
    - trigger: state
      entity_id: sensor.zigbee_remote_action
      to: "start"
  actions:
    - action: select.select_option
      target:
        entity_id: select.powerguesser_capture_target
      data:
        option: new_device
    - action: text.set_value
      target:
        entity_id: text.powerguesser_capture_label
      data:
        value: Kettle
    - action: button.press
      target:
        entity_id: button.powerguesser_start_capture
```

```yaml
- alias: Capture — button stop
  triggers:
    - trigger: state
      entity_id: sensor.zigbee_remote_action
      to: "stop"
  actions:
    - action: button.press
      target:
        entity_id: button.powerguesser_stop_capture
```

**Notify when a capture finishes and read its label** — the label never travels on the bus, so
read it from `capture_list`:

```yaml
- alias: Capture finished — notify
  triggers:
    - trigger: event
      event_type: powerguesser
      event_data:
        type: capture_finished
        state: done
  actions:
    - action: powerguesser.capture_list
      data:
        capture_id: "{{ trigger.event.data.capture_id }}"
      response_variable: capture
    - action: persistent_notification.create
      data:
        title: Capture finished
        message: >
          {{ capture.captures[0].label or capture.captures[0].capture_id }} —
          {{ trigger.event.data.quality }}, {{ trigger.event.data.step_w }} W,
          {{ trigger.event.data.duration_s }} s,
          {{ trigger.event.data.energy_wh }} Wh
```

### Admin capture actions

Besides the dashboard and the panel, PowerGuesser exposes seven **admin-only** capture
actions (call them as services, or from *Developer tools → Actions*).

| Action | Fields | Purpose |
| --- | --- | --- |
| `capture_window` | `start`, `end` (local datetimes), `label`, `target_type`, `target`, `device_id` (optional) | Snap a past window to the run's real rise/fall edges. |
| `capture_start` | `label`, `target_type`, `target`, `device_id` (optional) | Start a live "on now" capture (one at a time). |
| `capture_stop` | `capture_id` (optional) | Stop the open live capture; returns at once with state `resolving`, and the result is read with `capture_list`. |
| `capture_cancel` | `capture_id` (optional) | Cancel an open capture (idempotent on a finished one). |
| `capture_list` | `capture_id` (optional) | Read every stored capture, oldest first (or the one named), each with its result, window and resolved target, plus `llm_verdict`, `replay`, `earlier_runs` and `attached_as`; `result.similar` holds the most similar loads at the time of the capture. |
| `capture_delete` | `capture_id` | Delete a stored capture. |
| `capture_reassign` | `capture_id`, `target_type`, `target`, `device_id` (optional) | Re-target a capture. |

`start`/`end` are read in the **Home Assistant time zone**. A time in a repeated hour (DST
fold) is refused with `capture_ambiguous_local_time` and a time in a skipped hour with
`capture_nonexistent_local_time`; a window can also be refused for `capture_invalid_window`,
`capture_future_end`, `capture_window_too_long`, `capture_too_short_for_rate`,
`capture_interval_too_coarse`, `capture_outside_buffer` or `capture_across_gap` (a grid or
battery sensor sent no reading for more than a minute inside the window or the 2 minutes
around it; a shorter pause, such as one late report, does not refuse; the message names the
sensor and when the gap starts and ends). Every refusal names its reason
and changes nothing.

`target_type` is one of:

- `new_device` — `target` is the new device's name; PowerGuesser fits a preview from it.
- `candidate` — `target` is an existing Review candidate's name or **signature id**.
- `device` — a confirmed device, chosen with the `device_id` device picker or named by its
  `target` (name or uuid); the result carries a read-only replay check ("would the active
  version have claimed this run?"). Nothing is written to the device.

Display names can change after an LLM relabel, so automations should address candidates by
**signature id** (and address a confirmed device by uuid or the device picker).

Each capture result carries a quality **verdict**: `clean` (teaches), `contaminated`,
`ambiguous`, or `none` (no pair). Only `clean` captures teach a preview.

A capture aimed at a new device or an existing preview appears in Review at once as a preview
card reading "from N captured examples". Backed by fewer than `CONFIRM_MIN_RUNS` clean runs it
cannot be confirmed by default; the panel offers a **Confirm anyway** option, which shows a
warning, is logged, and is recorded as an attempted override on the decision. The gate never
blocks reconciliation with the LLM's candidate.

Dismissing a capture-backed preview keeps its captured examples; deleting a capture is the
separate `capture_delete` action. Captures whose target no longer resolves surface in Review
with a notice and as a non-fixable `capture_orphans` Repairs issue until they are reassigned or
deleted.

Captured windows are **excluded from holdout validation**: every capture record carries a
holdout-exclusion marker from day one, and `run_validation` drops the capture windows from the
validation metrics. The report's `holdout.excluded_capture` counts the capture windows whose
padded span overlaps the holdout (`windows` — not every stored capture) and the holdout samples
removed (`samples`).

### Admin back-fill action

The `powerguesser.backfill_device` action back-fills one confirmed device's past energy (BKF-01). It
is **admin-only**. Fields:

| Field | Required | Default | Purpose |
| --- | --- | --- | --- |
| `device_id` | yes | — | The confirmed device to back-fill (device picker, filtered to PowerGuesser). |
| `dry_run` | no | `true` | Return the preview summary (range, total kWh, per-day table) without writing. |
| `acknowledge_estimate` | no | `false` | Required to write an unvalidated device, whose back-fill is an estimate. |
| `expect` | no | — | The 16-character preview token; omit it to write the most recent cached preview. |

**A dry run always comes first.** With `dry_run: true` (the default) the action replays live detection
over the buffered history and returns the preview; with `dry_run: false` it imports **only that cached
dry run** and never re-runs the replay, then returns what it wrote. The response for a dry run carries
`status`, `expect`, the ISO `range_start`/`range_end`, `total_kwh`, `row_count`, `days_covered`,
`skipped_hours`, `coverage_min_pct`, `unvalidated`, `plug_warning`, `replaces_existing` and `days`; a
write carries `status`, the ISO `range_start`/`range_end`, `total_kwh`, `row_count` and `written_at`. An
empty `expect` (a cleared Developer Tools field) counts as omitted.

Refusals reuse the `backfill_*` exception names: `backfill_preview_required` (no cached dry run),
`backfill_conflict` (the cached preview changed, or the `expect` token does not match),
`backfill_acknowledge_required` (an unvalidated device without the acknowledgement),
`backfill_not_confirmed` (the `device_id` is not a confirmed PowerGuesser device), `backfill_busy` (a
preview or write is already running), the eligibility refusals `backfill_not_recorded`,
`backfill_no_live_history`, `backfill_already_covered`, `backfill_model_unavailable` and
`backfill_entity_missing`, and `backfill_nothing_to_write`, `backfill_unit_unsupported` and
`backfill_worker_failed`. Each names its reason and changes nothing. Dismissed runs do not change the
result: the back-fill mirrors live detection.

### Capture tuning constants

These are **code-level defaults** carried by `CaptureConfig`
(`engine/capture/constants.py`); they have no setting in the panel and are measured and tuned
post-ship on the reference install. Values are the shipped defaults:

| Constant | Default | Meaning |
| --- | --- | --- |
| `SNAP_MARGIN_S` | 120 | How far (s) the retro snap looks outside the drawn window: the switch-on is searched from start − margin to the end, the switch-off from the start to end + margin. |
| `CONTEXT_BEFORE_S` | 86,400 | Residual context (s) loaded before the window so edge detection sees the learner's neighbourhood. |
| `CONTEXT_AFTER_S` | 3,600 | Residual context (s) loaded after the window. |
| `AMBIGUITY_RATIO` | 2.0 | Runner-up score factor above which a result is `ambiguous`. |
| `INSIDE_EDGE_REL` | 0.25 | Inside-edge contamination threshold as a fraction of the rise. |
| `MIN_RUN_SAMPLES` | 2 | Fewest plateau samples a snapped run must have. |
| `TRACE_MAX_POINTS` | 300 | Most int values kept in a stored trace. |
| `TRACE_PAD_S` | 300 | Trace padding (s) either side of the snapped run. |
| `LIVE_RISE_BEFORE_S` | 180 | Live rise search (s) before the press. |
| `LIVE_RISE_AFTER_S` | 120 | Live rise search (s) after the press. |
| `LIVE_FALL_BEFORE_S` | 180 | Live fall search (s) before the stop press. |
| `LIVE_STOP_SETTLE_SAMPLES` | 3 | Settle wait = clamp(this x effective sample interval, min, max). |
| `LIVE_STOP_SETTLE_MIN_S` | 90 | Minimum settle wait (s). |
| `LIVE_STOP_SETTLE_MAX_S` | 180 | Maximum settle wait (s). |
| `LIVE_STOP_MAX_WAIT_S` | 300 | One extension of the still-on wait, then `no_off_edge`. |
| `LIVE_STILL_ON_FRAC` | 0.7 | "Still on" fraction of the rise. |
| `PRE_LEVEL_SAMPLES` | 4 | Samples for the still-on pre-level median. |
| `LIVE_MAX_OPEN_S` | 3,600 | An open live capture auto-expires after this many seconds. |
| `PREVIEW_W_TOL` | 0.15 | Preview watts tolerance fraction, floored at `threshold_w` / 2. |
| `PREVIEW_DUR_TOL` | 0.30 | Preview duration tolerance fraction, floored at one grid step. |
| `CONFIRM_MIN_RUNS` | 3 | Clean runs below which a preview cannot be confirmed by default. |
| `ANCHOR_TOL_STEPS` | 1.5 | Grid steps within which a capture anchor maps to an episode row. |
| `HOLDOUT_PAD_STEPS` | 2 | Grid steps each side a holdout window is padded. |
| `REPLAY_PRE_ROLL_S` | 600 | Pre-roll (s) before the rise for the read-only replay check. |
| `MAX_CAPTURE_RECORDS` | 200 | Most capture records retained. |
| `SIMILAR_TOP_K` | 3 | How many most-similar candidates/devices the insight lists (the near-twin flag is computed over the full pool, not this list). |
| `EARLIER_RUNS_LOOKBACK_DAYS` | 28 | How far back of the captured rise the earlier-runs replay looks, clipped to the buffer. |
