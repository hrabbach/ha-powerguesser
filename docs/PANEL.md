<!-- generated-by: gsd-doc-writer -->
# The PowerGuesser panel

The PowerGuesser panel is a Home Assistant sidebar page for reviewing candidates, capturing device
runs and inspecting confirmed devices. It shows the same data as the options flow's Review, with
more of it, and it writes through the same backend — so a change made in the panel is a change made
in the options flow.

The panel is **admin-only**: its websocket commands refuse a non-admin, and a non-admin sees no
sidebar entry at all.

## Opening it

- The panel appears as a **PowerGuesser** entry in the Home Assistant sidebar as soon as the
  integration is installed, **after the restart that follows install or update**. Home Assistant
  builds the sidebar before an integration loads, so a fresh install or an update needs that
  restart before the entry shows.
- A **non-admin sees no sidebar entry**. That is by design, not a bug.
- On a phone or tablet the entry is reached through the Home Assistant **sidebar menu** (the
  hamburger button); in the **Home Assistant Companion app** it is the same sidebar, opened with
  the app's menu or sidebar button.
- The panel follows your Home Assistant **theme**: light and dark both work, and a **cold load**
  (no cache at all) shows the right colours immediately.
- The interface is available in **English and German**, following your Home Assistant language.
- The panel makes **no external requests**. Everything it needs comes from your Home Assistant
  instance; the bundle is served from the integration itself.

The panel has three tabs.

## Review

The **Review** tab lists the candidates from the last learning run, ranked by the share of
unexplained energy they explain. The figures are local consistency checks, not measured accuracy.
Select a row to see its detail:

- **Evidence** — the recent runs, the rhythm summary, the power and energy profile and any
  heuristic hints, exactly as the options flow shows them.
- **Power traces** — press **Load power traces** to load the raw power around each run, starting at
  the switch-on step, so you can judge whether the runs look alike. The traces appear as **Small
  multiples** (one tile per run) or as an **Overlay**. When more runs are stored than are shown,
  the button below reads **Load {n} more**, where `{n}` is the number of older runs the next click
  adds. A tile whose power data has aged out of the buffer says so.
- **Weekday and hour** — a heatmap of when the runs happen, bucketed by **weekday and start hour in
  your Home Assistant time zone**. Captured runs the detector missed are not counted in it.
- **Compare with…** — pick any other candidate or confirmed device and see both median power
  traces side by side, aligned at the switch-on step, with the 10th-to-90th-percentile band and a
  difference table. A switched device's step and a program's plateau are **not comparable**, and
  the view says so.

Actions on a candidate:

| Action | What it does |
| --- | --- |
| **Confirm as device** | Creates the device with power and energy sensors that PowerGuesser estimates locally. |
| **Rename candidate** | Sets the name; the name also shows in the options flow. |
| **Merge candidates…** | Combines other candidates into the selected one. |
| **Dismiss candidate** | Removes it from the list. |

If a candidate changed or disappeared while you were looking at it — usually because a learning run
replaced it — the panel shows a **change banner** with the button **Reload list**. Reload, then
try the action again. Nothing is acted on against a candidate that has moved on.

## Capture

The **Capture** tab captures one real device run, live or from the past. Pick the **target first**
(a new device, an existing candidate, or a confirmed device) so the run is not reported as its own
near twin.

- **Live** — press **Start capture**, switch the device on, then press **Stop capture** once it has
  switched off. The result settles in 1 to 3 minutes and the tab follows it for you.
- **A drawn window** — the residual power chart shows the unexplained power over a range you can
  move with **Earlier** and **Later**. Press **Select window** to arm the chart, then drag across
  the run you mean. While the chart is armed an ordinary **scroll or tap still scrolls the page and
  draws nothing** — only a deliberate drag marks a window, so you can never create a capture by
  fumbling the screen. You can also type the **Window start** and **Window end**.
- **Preview** — press **Preview snapped window** to see what PowerGuesser would snap the window to.
  The preview is read-only: nothing is saved until you press **Create capture**. If the recorded
  power changed between the preview and the click, the panel refuses the stale preview and asks you
  to preview again.

The settled result shows one of the four verdicts (clean, contaminated, ambiguous, no pair found),
the most similar candidates or devices, a near-twin flag and the earlier-runs count. From there you
can **Delete capture** or **Reassign capture…**, and **Open Review** jumps to the new preview
candidate. The full walk-through, including all five capture surfaces and the automation recipes,
is in [Capturing a device run](CAPTURE.md).

## Devices

The **Devices** tab is **read-only**. It lists your confirmed devices and, for each, shows:

- the **validation** figure and its basis, or the word **Unvalidated** with the explanation that no
  plug measurement has confirmed the device yet and its estimates are provisional — either way the
  panel never invents a number;
- the **Drift** status: **Drift detected**, the reason, and since when, or "not enough evidence to
  judge drift";
- the device's own **evidence** — the same recent runs, rhythm and profile as in Review;
- the **Latest validation report** — from the newest `run_validation` run, including the pass bars,
  the per-class figures and the plug sessions. No report yet reads as such, and a refused report
  names its reason.

Nothing on this tab changes a device; accepting an update proposal stays in the options flow
(*Configure → Review candidates → the device → Accept the proposed update*).

## After an update

When PowerGuesser has been updated but the browser tab is still running the earlier panel bundle,
the panel shows a **reload banner** reading that PowerGuesser was updated, with the button
**Reload page**. Press it to load the new version. This is exactly the behaviour to expect after an
update — no manual cache clearing and no missing features.

## Troubleshooting

- **No PowerGuesser entry in the sidebar**: you are not an administrator, or Home Assistant has not
  been restarted since the install or update. Restart, then look again.
- **The heatmap is unavailable**: it reads "The heatmap is unavailable until the evidence has been
  recomputed." Evidence is recomputed once in the background after an update; the heatmap fills in
  once that pass has run.
- **A power trace says the data has aged out**: the raw power for that run is older than the
  **90-day buffer** and is no longer stored. The run itself and its figures stay.
- **An action fails after a learning run**: a learning run can replace the candidates you were
  looking at. Reload the list and try again.

## Next steps

- [Capturing a device run](CAPTURE.md) — how to teach one run, by panel, dashboard, options flow or automation.
- [Configuration](CONFIGURATION.md) — every option and default, including the capture surfaces.
- [Getting started](GETTING-STARTED.md) — first install and first learning run.
