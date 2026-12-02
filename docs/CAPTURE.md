<!-- generated-by: gsd-doc-writer -->
# Capturing a device run

A **capture** teaches PowerGuesser one real device run directly, without waiting for a learning
pass. You tell PowerGuesser "the kettle just ran" (live) or "the shower ran from 07:50 to 07:55"
(retroactive), and it snaps your window to the run's real switch-on and switch-off steps.

One capture gives you three things:

- an immediate **preview candidate** in the **Review** tab (or in the options flow under
  **Review candidates**) that you can confirm, rename, merge or dismiss like any other candidate;
- one **numeric example** added to the next learning run, so the next run knows about that load;
- for a **confirmed device**, the run becomes a labelled example for a **device update
  proposal** — but only after the run's no-regression gate passes and only once you accept it.
  Nothing changes on a device in place.

Captures stay local. The only thing that leaves your network is what the next learning run
already sends (see [What is sent to the LLM](#what-is-sent-to-the-llm)).

## What a capture can and cannot do

- A capture records **one rise/fall pair only** — a device that switches on once and off once.
  Multi-stage programmes (a washing machine cycle, a dishwasher programme) are **not** captured
  this way; PowerGuesser learns those from its own runs.
- Capture needs an **effective meter interval of 45 s or less**. On a coarser meter the switch-on
  and switch-off steps cannot be told apart, and the capture is refused with a reason.
- A capture aimed at a **confirmed device** is measured with a read-only replay check ("would the
  active version have claimed this run?"). The check is **evidence only** — it never decides
  whether an update is proposed.

## The five ways to capture

### 1. From the panel, live

1. Open the PowerGuesser panel and choose the **Capture** tab.
2. Pick the **target** first (a new device, an existing candidate, or a confirmed device), so the
   run is not reported as its own near twin.
3. Switch the device on, then press **Start capture**.
4. Press **Stop capture** once the device has switched off. The result settles in 1 to 3 minutes;
   the panel follows it for you.

### 2. From the panel, by drawing a window on the past

1. On the **Capture** tab, press **Select window** to arm the residual chart — a drag then marks a
   window, and an ordinary scroll or tap still scrolls the page and draws nothing.
2. Drag across the run you mean, or type the **Window start** and **Window end** directly.
3. Press **Preview snapped window** to see what PowerGuesser would snap to. The preview is
   read-only and saves nothing.
4. If it looks right, press **Create capture**. If the buffer changed under the preview the panel
   says so and asks you to preview again.

### 3. From the dashboard entities

Four hub entities and one sensor drive a capture without a service call. Set the target kind on
`select.powerguesser_capture_target` (`new_device`, `candidate` or `device`) and the name or id on
`text.powerguesser_capture_label`, then press `button.powerguesser_start_capture` and later
`button.powerguesser_stop_capture`. `sensor.powerguesser_capture_status` reads `idle`,
`recording` or `resolving`; its attributes carry the open capture's `capture_id`, `target_kind`,
`target_name` and `started_at`, and a `last_result` summary of the newest finished capture.

The select and label restore their value after a Home Assistant restart.

### 4. From the options flow

*Settings → Devices & services → PowerGuesser → Configure → **Capture a device run*** opens a
Capture menu with four entries:

- **Start a live capture** — a short form (a new-device name, or an existing candidate or
  confirmed device).
- **Stop the live capture** — offered only while a live capture is recording.
- **Capture a past run** — a start and an end time (in the Home Assistant time zone) that snap to
  the run's real edges.
- **Recent captures** — the newest ten captures with their result, the most similar entry, the
  earlier-runs count, the model's verdict and the replay-check evidence flag.

No menu step waits: each returns immediately with the result text.

### 5. From the admin capture actions

Seven **admin-only** actions cover every surface and are the right tool for automations:
`capture_window`, `capture_start`, `capture_stop`, `capture_cancel`, `capture_list`,
`capture_delete` and `capture_reassign`. Every field, and every refusal code, is listed under
[Admin capture actions](CONFIGURATION.md#admin-capture-actions). Display names can change after a
relabel, so automations should address a candidate by its **signature id** and a confirmed device
by its **uuid** or the device picker.

## Automate a capture with an NFC tag

One tag starts a capture, a second stops it. This is the full recipe for a kettle:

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

The **voice**, **physical button** and **notify-when-a-capture-finishes** recipes, and the full
`capture_finished` event-key table, live in one place:
[Automation event and recipes](CONFIGURATION.md#automation-event-and-recipes). There is one copy of
the event table, so both documents stay in step.

A finished capture fires one `powerguesser` event with `type: capture_finished`. The event carries
**no label and no target display name** — read the label back with `powerguesser.capture_list`
using the event's `capture_id`.

## Reading the result

Every settled capture carries one of four **verdicts**. Their stored values are `clean`,
`contaminated`, `ambiguous` and `none` (no pair found):

| Verdict | Meaning |
| --- | --- |
| **Clean** | One clear switch-on and switch-off pair. Only a clean capture teaches. |
| **Contaminated** | Something else happened inside the run (an extra step, or the two edges disagree), so it will not be used for teaching. |
| **Ambiguous** | Two pairs fit about equally well. Draw a narrower window around the run you mean. |
| **No pair found** | No rise and fall were found in the window. |

Alongside the verdict the capture carries two or three read-only **insights**:

- **Most similar** — up to three candidates and confirmed devices with a similarity score, their
  step and duration.
- **Near twin** — a flag when a candidate or device is the same load as the capture.
- **Earlier runs matched** — how many runs already in the buffer the captured signature would have
  matched, with the basis naming the days actually covered.

The insights are **advisory only**. They never block a confirmation, and they are not an accuracy
figure.

A capture aimed at a **new device** appears in Review at once as a preview card reading "from N
captured examples". Backed by fewer than the minimum number of clean runs it cannot be confirmed
by default; the confirmation form then offers **Confirm anyway**, which shows a warning, is logged,
and is recorded as an attempted override on the decision.

## Delete, re-assign and what a restart does

- **Delete a capture** with **Delete capture** in the panel, or the `capture_delete` action.
  Dismissing a capture-backed preview keeps its captured examples; deleting the capture is the
  separate step.
- **Re-assign capture…** (or the `capture_reassign` action) moves a capture to a new target. This
  is the only action that rewrites a capture's target.
- A capture whose target no longer resolves appears in Review with a notice and as a non-fixable
  `capture_orphans` Repair issue until it is re-assigned or deleted.
- **A Home Assistant restart during an open capture ends it as `interrupted`** — one
  `capture_finished` event per capture the restart marks interrupted. Nothing is taught from it.

## What is sent to the LLM

Every settled capture becomes one **numeric example** in the next learning run: the rise and fall
step, the duration, the energy, the coarse hour and weekday, and the digest cluster it falls in.
It carries **no timestamp and no capture id**.

The capture's **label** is sent only when you have opted in to `share_entity_names` (default
off). Without the opt-in only opaque ids appear. A label names the load; it never tells the model
how many states the load has.

Examples share a byte budget; what does not fit is counted as left out (shown as
`captures_left_out` in the preview action and `captures_left_out_this_run` on the learning status
sensor). The exact request body can be inspected with the
`powerguesser.preview_learning_payload` action before anything leaves your network.

## Refusals, in plain words

A capture can be refused before anything is stored. Each refusal names its reason:

- **The window is invalid** — the end is not after the start.
- **The end is in the future** — pick a window that has already finished.
- **The window is too long** — beyond the maximum the capture engine accepts.
- **The window is too short for this meter** — there are not enough samples in it.
- **This meter's interval is too coarse** — above 45 s, so no step can be detected.
- **The window is outside the stored power data** — it reaches past the start of the buffer.
- **The window contains missing power data** — a gap in the buffer falls inside it.
- **That local time is ambiguous or does not exist** — a daylight-saving change made the time fall
  in a repeated or a skipped hour; pick a time outside it.

Captured windows are always **excluded from holdout validation**, so a capture can never validate
the update it informed.

## Next steps

- [The review panel](PANEL.md) — the Review, Capture and Devices tabs in full.
- [Configuration](CONFIGURATION.md#guided-capture) — every capture surface, action and constant.
- [Getting started](GETTING-STARTED.md) — first install and first learning run.
