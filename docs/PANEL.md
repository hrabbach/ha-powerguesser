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

The **Devices** tab lists your confirmed devices with their validation and drift status and, for each, shows:

- the **validation** figure and its basis, or the word **Unvalidated** with the explanation that no
  plug measurement has confirmed the device yet and its estimates are provisional — either way the
  panel never invents a number;
- the **Drift** status: **Drift detected**, the reason, and since when, or "not enough evidence to
  judge drift";
- the device's own **evidence** — the same recent runs, rhythm and profile as in Review;
- the **Latest validation report** — from the newest `run_validation` run, including the pass bars,
  the per-class figures and the plug sessions. No report yet reads as such, and a refused report
  names its reason.

Nothing else on this tab writes a device. While a device has a pending update its detail shows the
update card (below), and **Accept update**, **Discard update**, **Start merge** and **Undo merge** are the
tab's only writing controls. Retraining, retiring, rolling back and running a validation stay in the
options flow (*Configure → Review candidates → the device*).

### The device update card

While a device has a **pending update** — a newer version PowerGuesser proposed for it after a
learning run or a capture — its detail shows an **Update available** card above the validation card.
The card shows:

- **where the update comes from** (learning, a capture, or a merge);
- the **validation-split score before and after**, and the **change** between them, over the same-run
  validation days — a no-regression check, not measured accuracy;
- **what the update is based on** (when it was proposed and, for a capture, how many captured runs);
- **for a merge**, a **merge preview**: how many runs the candidate adds (with the first and last date),
  how many were already counted, and how many of the device's current runs the refit still claims, all
  fitted on data before the last seven days, with a neutral notice when the plug link may change or the
  added runs look like two different modes (see *Merging a candidate into a device*, below);
- a note that the **plug validation** figures belong to the device's **active version** and are **not
  changed** by accepting the update.

Two controls:

- **Accept update** makes the proposed version the device's active version. Nothing else changes: the
  entity IDs, the device name and the energy total all stay, and the previous version is kept so it can
  be restored in the options flow.
- **Discard update** drops the proposal and keeps the current active version and everything else. A
  later run can propose again.

The card is shown only while a proposal is pending. If the device changed since the page was loaded —
usually because a learning run replaced the proposal — the panel refuses the stale update, shows a
banner, and asks you to **Reload device**. Nothing is acted on against a device that has moved on.

## Merging a candidate into a device

A candidate can be folded into an already confirmed device instead of being confirmed on its own. This
ships as a proposal: PowerGuesser refits the device with the candidate's runs and checks the result on
held-out days, and nothing about the device changes until you accept.

Two ways in:

- **From a device** — its detail has an **Add a candidate…** button (not on a program device: program
  devices cannot be merged). Tick one or more switched candidates that are visible in **Review** and not
  already pending a merge, then press **Start merge**.
- **From a candidate** — a switched candidate's detail has a **Merge into device…** button. Pick one
  confirmed switched device and press **Start merge**. This is separate from **Merge candidates…**, which
  combines candidates with each other.

While the refit runs, the device shows a **Merge in progress** card naming the candidates whose runs are
being added, and those candidates are hidden from **Review** (a note under the last row says how many and
why). It can take several minutes. Press **Check again** to re-read the device; a result that passes the
checks then replaces that card in place.

**The merge proposal.** The update card for a merge shows the score before and after over the same
held-out days, and a preview of what the merge changes:

- **Runs added** — how many runs the candidate contributes, with the first and last date;
- **Already counted** — runs the device already claimed, counted once;
- **Current runs still claimed** — how many of the device's current runs the refit still matches;
- **Fitted on data before** — the cutoff: the last seven days were held out and never used to fit.

A neutral notice appears only when it applies: the plug link may drop or change with the merge, or the
added runs look like two different modes. The proposal is offered only because it passed the checks — the
same-days comparison with the current version and the check that the device's current runs are still
matched. **Accept update** makes the merge the device's active version; **Discard update** keeps the
current version and returns the candidates to Review.

**Undo.** After an accepted merge, the device shows a **Last merge** card with **Undo merge…**. Undoing
restores the parameter version from before the merge, removes the merged names from the device and returns
the candidates to **Review**; the sensors, entity IDs and energy total stay. If newer versions exist on top
of the merge, **Undo merge…** is disabled with the sentence that says to roll those back first (the panel
has no rollback control — use the options flow: *Configure → Review candidates → the device → Restore an
earlier parameter version*).

**When a merge is not applied.** If a check fails — the refit scores worse on the same held-out days, it
would stop matching too many of the device's current runs, there is too little data to check it, or the
device changed while the refit ran — the candidate comes back to **Review** with a **Merge not applied**
chip and a neutral notice giving the reason. Nothing about the device changes.

## Dismissing runs

A **run** (one occurrence of a candidate or a confirmed device) can be dismissed when you know it does
not belong to the load you are reviewing — a mis-detected switch-on, someone else's appliance, a false
pair. Dismissing is a review action, not a deletion.

- **Where.** Each row of **Recent runs** and each tile in **Power traces** (Small multiples) carries a
  **Dismiss run** button. One tap dismisses the run.
- **Captures ask first.** If the run is a **plug-labelled capture** (it overlaps a plug session of its
  own target), PowerGuesser asks you to confirm first, because that run is ground truth. Every other
  run, including a capture that is not plug-labelled, is dismissed at once.
- **Undo and Restore.** A dismissal shows a toast with **Undo** for **10 seconds**. Afterwards the run
  stays in a collapsed **Dismissed (N)** section under Recent runs, where each row names **where it was
  dismissed from** (this candidate or device, or another one) and offers **Restore**. Restoring is one
  tap and needs no confirmation, also for a plug-labelled capture.
- **Below the minimum.** While a target's remaining runs are fewer than a validation needs, a neutral
  notice at the end of Recent runs says so. It never blocks a dismissal.

Dismissals are **global**: a run you dismiss counts as dismissed for **every** candidate and device,
not only the one you dismissed it from. A run you dismiss from one candidate that truly belonged to
another is therefore lost for both — the deliberate cost of a single, simple rule.

What a dismissal changes, once and for all:

- It is left out of **learning**, **evidence**, **refits** and the **LLM examples** for every candidate
  and device.
- The **runs, counts and heatmap** lose it on the next read. A target with **25 runs or fewer** loses it
  from **every figure** at once (one exception: a **phase** figure whose remaining runs disagree on the
  phase keeps its stored value until the background refresh); for a target with **more** runs the
  **median and percentile** figures (typical step, duration, energy per run, phase, time-of-day range,
  gaps) keep their stored values until the background refresh updates them. While that refresh runs, the
  **recompute line** between Recent runs and the rhythm summary says so, with a **Check again** button.

What a dismissal **never** changes:

- The run stays in the **buffer** — no buffer data is ever deleted.
- **Live detection** is unaffected, and so are the device **power and energy sensors**.
- **Validation figures** (the plug-holdout measurements) are not affected — a dismissal is not a way to
  cherry-pick a flattering validation result.
- A later **back-fill** of a device's history (Phase 15) follows live detection, so it also ignores
  dismissals.
- The **capture hints** (the capture insight, the near-twin check and the earlier-runs count) still
  count a dismissed run.

**A fully dismissed capture preview.** If you dismiss every run of a capture preview, the preview
leaves Review (there is no clean capture left to fit it). It is not listed in any **Dismissed (N)**
section then: the only way back is the **10-second Undo** of that last dismissal.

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
