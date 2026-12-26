<!-- generated-by: gsd-doc-writer -->
# The PowerGuesser panel

The PowerGuesser panel is a Home Assistant sidebar page where PowerGuesser is set up and operated:
reviewing candidates, capturing device runs, inspecting confirmed devices, training and every setting.
It is the only settings surface — **Configure** on the integration's entry in *Settings → Devices &
services* only points here and changes nothing (see [Configuration](CONFIGURATION.md#settings)).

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

The panel has five tabs: **Review**, **Capture**, **Devices**, **Share** and **Training**.

## Review

The **Review** tab lists the candidates from the last learning run, ranked by the share of
unexplained energy they explain. The figures are local consistency checks, not measured accuracy.
Select a row to see its detail:

- **Evidence** — the recent runs, the rhythm summary, the power and energy profile and any
  heuristic hints.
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

When a switched candidate looks like a confirmed device — a similar typical step and duration — its row
and its detail show a **Resembles {device}** hint with both devices' typical step and duration side by
side. The hint is a resemblance, never a score, and it never merges anything on its own. When the
hint names the device **Overlaps** already names, they become a single **Resembles and overlaps {device}**
chip. Two buttons open the existing dialogs with that device already picked: **Compare with {device}**
opens the comparison, and **Merge into {device}…** opens the merge-into-device picker. Nothing is merged
until you confirm it there.

Actions on a candidate:

| Action | What it does |
| --- | --- |
| **Confirm as device** | Creates the device with power and energy sensors that PowerGuesser estimates locally. |
| **Rename candidate** | Sets the name. |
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
candidate. The full walk-through, including all four capture surfaces and the automation recipes,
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
update card (below), and **Accept update**, **Discard update**, **Start merge**, **Undo merge**,
**Roll back…** and **Rename…** change a device. The back-fill controls — **Back-fill history…**,
**Write back-filled history**, **Run again…**, **Remove back-filled history…** and **Cancel back-fill** —
add or remove the device's back-filled statistics (see *Back-filling a device's history*, below).
Folding one confirmed device into another is described under *Merging two confirmed devices*, below.

Below the list and the detail, this tab also carries the Settings area's **Phase power** and **Plug
sessions** cards (see *Settings*, below).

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
  entity IDs, the device name and the energy total all stay, and the previous version is kept, so you can
  restore it from the device's **Parameter versions** card (see *Rolling back and renaming a device*,
  below).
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
of the merge, **Undo merge…** is disabled with the sentence that says to roll those back first; do that on
the device's **Parameter versions** card, then undo the merge (see *Rolling back and renaming a device*,
below).

**When a merge is not applied.** If a check fails — the refit scores worse on the same held-out days, it
would stop matching too many of the device's current runs, there is too little data to check it, or the
device changed while the refit ran — the candidate comes back to **Review** with a **Merge not applied**
chip and a neutral notice giving the reason. Nothing about the device changes.

### Rolling back and renaming a device

The device detail's header carries **Rename…** after **Compare with…**, **Add a candidate…** (not on a
program device) and **Back-fill history…**. It opens a dialog with the current name preselected; renaming
changes the device's name and nothing else — the sensors, the entity IDs and the energy total stay. It is
disabled for a device that carries no name token, which older devices can lack. If the device changed
while the dialog was open, the panel refuses the rename, shows a banner and asks you to **Reload device**;
nothing is renamed against a device that has moved on.

Below the **Drift** card the detail shows a **Parameter versions** card: every stored version of the
device, newest first, each with its **Source** (**Confirmed**, **Update**, **Capture**, **Merge**,
**Learning run**), when it was accepted and its **State**. The active version reads **Active** and its
button is disabled with the sentence that names it; a version whose merge was undone reads **Merge undone**
and cannot be restored. Every other row has **Roll back…**, which opens a dialog naming that version: the
device keeps its sensors, entity IDs and energy total, and only the detection parameters change. The safe
choice **Keep current version** has the focus first; **Roll back** confirms. Rolling back past an accepted
merge also undoes that merge and returns its candidates to **Review**, and the dialog says so. If the
versions changed elsewhere, the panel refuses the rollback, shows a banner and asks you to **Reload
device**. **Roll back…** is what the **Undo merge…** sentence points at when newer versions sit on top of
a merge: roll those back first, then undo the merge.

## Merging two confirmed devices

The panel does not merge one confirmed device into another directly. To fold a duplicate into the device
you want to keep:

1. Delete the duplicate device in Home Assistant's own settings (*Settings → Devices & services →
   PowerGuesser*, the duplicate's device, **Delete**). Deleting a device **removes its entities** (its power
   and energy sensors) and ends their history being written, so do this only for the duplicate.
2. The duplicate returns to **Review** as a candidate.
3. Merge that candidate into the device you keep with **Merge into device…** (see *Merging a candidate
   into a device*, above). The merge is a proposal: you accept it with **Accept update** or discard it, and
   **Undo merge…** reverts an accepted one.

This works for **switched** devices only. Program devices (a washing machine, a dishwasher, a dryer) cannot
be merged, so a duplicate program device has no merge path: delete it as in step 1, and dismiss its
candidate when it returns to **Review**.

## Back-filling a device's history

A confirmed device starts counting from the moment you confirm it, so its power and energy history begins
then. **Back-fill history…** fills in the past: PowerGuesser re-runs the same detection it would have run
live over your buffered data and writes the result as the device's own hourly energy statistics, so the
Energy dashboard shows its past use. The back-fill is available both here and as the
`powerguesser.backfill_device` action (see [Configuration](CONFIGURATION.md)).

You always see a **preview first**, and nothing is written until you press **Write back-filled history**.
The preview shows the range, the energy it would add, how many days are covered, the hours it skips, the
coverage rule, the validation status and any plug warning:

- **Day i of N** with a progress bar. The replay can take a while on a large buffer; **Cancel back-fill**
  stops it and leaves everything as it was.
- **The range and energy.** The window is your buffered history, at most 90 days. An hour is written only
  when enough of it is covered by real data; the **hours skipped (gaps)** are the rest, and they get **no
  bar** rather than a zero — a gap in your data stays a gap.
- **The validation status.** For a device that no plug measurement has validated, the back-fill is an
  **estimate**, and you must tick **I understand that the back-filled energy is an estimate** before you
  can write it. Back-filling an unvalidated device is allowed; it just never pretends to be measured.
- **A plug warning** when a plug that already meters this load could double-count. It is a warning, not a
  refusal.
- A line that **dismissals do not change this**: the back-fill mirrors live detection, so a run you
  dismissed is still counted in the past (see *Dismissing runs*, below).

When a back-fill already exists, the device shows a **Back-filled history** card with its range, when it
was written and the energy it added. From there:

- **Run again…** starts a fresh preview; writing it **replaces** the earlier range rather than adding to
  it, so the result is never double-counted.
- **Remove back-filled history…** asks you to confirm, then clears exactly the range it wrote and reverses
  the shift; your live history, the sensor and its energy counter are left as they are.
- A **Stale** chip appears when the device's parameter version changed since the back-fill was written (a
  re-learn or a merge). It is never re-run on its own; **Run again…** is offered so you decide.

Two honest limits. The replay uses **today's configuration** — the plugs that are metered now and the
current sample grid — so a back-filled history can differ from what live detection would have counted back
then if the metered set or the interval changed since. And the energy of the **first live hour**, the hour
the device was confirmed, is not back-filled: a newly confirmed device can be back-filled once that first
live hour has been recorded.

In the **Energy dashboard** the back-filled hours sit next to your live history with **no jump and no
negative bar** in the hour, day, week and month views. One accepted exception: a **5-minute** statistics
view (a statistics graph using the 5-minute period) can show the whole back-filled amount once, at the
first live 5-minute row of a freshly confirmed device, until the recorder purges its short-term rows after
about 10 days. That is expected, not a fault.

## Sharing a profile

The **Share** tab builds a **profile file** of what PowerGuesser has learned about your household, shows you
exactly what is in it, and saves it on the device you are using. Building, previewing and downloading never
leave your Home Assistant instance and your browser: the only request the page makes for them is the
authenticated download of the file from your own instance. Sending the file to the PowerGuesser project is a
separate, optional step with a consent of its own (see [Uploading to the PowerGuesser
project](#uploading-to-the-powerguesser-project) below). Without that consent the file is for you to keep or
to hand to someone yourself; the schema is documented in [bundle-schema-v1.json](bundle-schema-v1.json).

**What the file contains.** Signatures and fingerprints of your devices and candidates with one category each,
power traces and captures with times relative to the start of each run, validation results, and the local
**hour of day** (0 to 23) at which each run started. When per-phase power is configured it also carries the
electrical phase each load mostly sits on.

**What it never contains.** Names, entity IDs, location, time zone, dates, and your solar, grid or battery
series. Names are shown on the Share tab only so you can recognise a row; they are not in the file.

**The time pattern can identify a household.** The hour of day, and the spread of a device's runs over the 24
hours and the 7 weekdays, tell a reader when your household uses things. The file has no dates, no weekday per
run and no time zone, but this time pattern makes it easier to link to a household. The page says so next to
the file contents and the notice cannot be dismissed.

**The power window.** An optional extra, **off by default**: one stretch of whole-house power and the part
PowerGuesser cannot explain, as means of at least 5 minutes with times relative to the start of the stretch.
Daily patterns, such as when the house is empty or when the sun rises, can still be read from the values. Tick
the checkbox on the **Power window** card to include it; the setting is saved at once and sends nothing (an
upload needs the separate consent described below, and changing this setting pauses an active one). It is
the `share_power_window` setting described in [Configuration](CONFIGURATION.md#profile-sharing-share_power_window).

**Categories.** Each device and candidate in the file carries one category. The **Categories** card lists them
with the category PowerGuesser suggested (**Suggested automatically**) or the one you chose (**Set by you**).
Pick another category in a row's list to change it, or press **Confirm** on a suggestion to accept it as it is;
either marks the row **Set by you**. Rows whose category is still Unknown are called out above the list. A
category change, like the power window, makes an existing preview out of date.

**File preview.** Press **Build preview** to build the file in the background at low priority (it can take a
while on small hardware; the page re-reads its progress every 3 seconds while you stay on the tab). When it is
done the card shows the contents per section with their entry counts and sizes (sizes are before compression),
the **compressed file size** against its limit, and the file's **SHA-256** in groups of eight characters.
**Copy SHA-256** puts the plain 64-character value on the clipboard. A profile over the size limit is refused,
never cut to fit.

**Out of date.** A preview becomes **Preview out of date** when you change the power window or a category, when
a learning run, merge, dismissal or refit changed the profile, or when the stored file is gone. The SHA-256 and
the total disappear (an old digest is never shown next to new settings), **Download file** is disabled with its
reason, and **Rebuild preview** is the filled button again.

**Download file.** Admin only. It saves `powerguesser-profile-v1-<first 8 characters of the SHA-256>.json.gz` on
the device you are using; the file's SHA-256 equals the one the page shows. If the stored file has been removed
the page returns to **Preview out of date** with focus on **Rebuild preview**; if the file does not match its
preview it is not saved and the page says so.

PowerGuesser keeps the **newest three** built files (plus any built in the last few minutes) and removes older
ones, so rebuilding does not fill your disk.

### Uploading to the PowerGuesser project

Uploading the file to the PowerGuesser project is **optional and off by default**. It has its own consent,
separate from the consent for the LLM endpoint and from the power window setting, and nothing leaves your
instance until you give it. The **How your data is used** card on the Share tab summarises what happens to the
file (who is responsible, the purpose, what is sent, where it goes, the 24-month retention, your rights, how to
ask for removal and the legal basis) and links the full privacy document: [PRIVACY.md](PRIVACY.md), with a
German translation in [PRIVACY.de.md](PRIVACY.de.md). Read it before you consent.

- **Giving consent.** On the **Upload to the PowerGuesser project** card, tick that you are entitled to
  share this household's data and that other occupants are informed, then press **Give consent**. The
  consent is bound to the collection server's address, the file format, the data-use text and whether the
  file includes the power window. If any of these changes, uploads **pause** and the card asks for your
  consent again, saying what changed. Nothing is sent while it is paused.
- **Uploading.** **Upload profile now** sends the built file exactly as you could download it (its SHA-256
  is the one the preview shows). With **Upload automatically every week** on, PowerGuesser builds the file
  in the background once a week and uploads it only if it changed since the last upload. A failed upload is
  tried again after 24 hours; after three failed attempts in a row Home Assistant shows a message under
  **Repairs**, which goes away after the next successful upload or when you turn the schedule off.
- **Status.** The card shows the last attempt and its outcome, the last and next upload, failed attempts in
  a row, when you gave consent, the scope, the collection server, and the **first 8 characters of your
  sharing ID**. Note these characters: they are what you quote to ask for removal of your files by email.
- **Withdrawing.** **Withdraw consent** stops all uploads at once and removes the sharing ID from this
  device. Files already received are kept until they expire (24 months), unless you ask for their removal
  by email.

## Training

The **Training** tab starts a learning run, follows it while it goes, cancels it, and shows the
runs so far — the panel's version of the **Learn devices** button. **Start training** runs the
**same checks** as that button and the `learn` service: an LLM endpoint set up, the data-sharing
notice confirmed, enough history, no other job running and the monthly token and cost limits not
already reached. It never confirms data sharing for you; if sending data has not been confirmed
yet, it stops and asks you to confirm the notice first.

- **Start training** — begins a run. When a check is not met, the reason appears under the button
  with the next step, which scrolls to the matching Settings card below: **Open LLM settings** for a
  missing endpoint, **Review and grant consent** for a missing consent, or **Open limits** when the
  monthly token or cost limit is already reached. Nothing is started until every check passes.
- **The live view.** While a run goes, the card shows the current **stage** (preparing data,
  asking the model, checking results, saving candidates, a final check), the **elapsed** time and
  the **tokens** used this run against the run's limits. It refreshes every 3 seconds **only while
  a run is going and the tab is visible** — there is no percentage and no time remaining. When
  another job holds the shared slot (a back-fill, a share build, a validation, a refit, a rescore
  or an evidence update) the card names it and **Start training** waits.
- **Cancel run** — asks first, then stops the run: **Keep running** by default, **Cancel run** to
  confirm. A cancelled run ends as **Cancelled**; requests already sent to the endpoint still
  count against your token and cost limits, **as an estimate** (marked `~`), and nothing else
  follows a cancelled run (no refit, no evidence update, no validation). The dialog waits until
  the run has actually stopped.
- **Last run** — the newest finished run, with its outcome, start time, duration, candidates
  found, tokens and cost, and a sentence for a **Failed**, **Cap reached**, **Cancelled** or
  **Interrupted** run.
- **Run history** — the **last 20 runs**, newest first, each with its start time, duration, the
  trigger (Scheduled, Button, Service or Panel), outcome, candidates, tokens and cost. A run that
  Home Assistant stopped or restarted during reads **Interrupted**. `~` marks an estimated figure.
  **Cost** is a bare number in **your own price unit** (no currency symbol), and a dash when the
  two prices are not both set.
- **Next scheduled run** — the status rows show when the weekly schedule will next start a run
  (**Next scheduled run**), or **Schedule is off**.
- **Run validation** and **Open the full report** — the **Validation** card starts a validation
  run, shows its outcome (No report / Refused / Measured, did not pass / Passed, or **Run
  failed**), and links to the full report through **Open the full report**, which switches to the
  Devices tab and moves focus to the report.

The tab polls `learning/state` every 3 seconds **only while a job is running and the tab is
visible**; it reads nothing while it is idle, hidden or offline. Leaving the tab clears its poll
and returns to a fresh read when you come back.

## Settings

Every integration setting is editable in the panel. Settings are not a sixth tab: they are a
**Settings** area at the bottom of the **Training** tab (**LLM endpoint** with its consent block,
**Token and cost limits**, **Schedule**, **Learning options**) and of the **Devices** tab (**Phase
power**, **Plug sessions**). The area sits below the daily-use content, so starting a run or looking at a
device stays where it was.

**Direct links.** Two sub-paths of the panel's address open a card with the focus on it, and the notices
under **Repairs** use them (their **Learn more** button): `/powerguesser/training/llm` opens the Training
tab with the focus on the **Base URL** field of the **LLM endpoint** card, and `/powerguesser/training/budget`
opens it on the **Token and cost limits** card. The bare `/powerguesser` and any other sub-path open
**Review**. Choosing a tab by hand never changes the address, and a link you already followed does not pull
you back to its tab.

Each card saves on its own with its own button, and **a save applies at once** — no restart, no reload,
and a save on one card never changes another. Editing a field sends nothing: your values stay a draft
until you press that card's save button. When a value was changed somewhere else since the card read it —
in another browser tab, or by the integration — the panel refuses the save and shows
a banner that another session changed these settings; **Reload section** is the only action there, and
your typed values stay on screen until you press it. No save can overwrite a value it did not read.

**LLM endpoint.** This card shows the saved endpoint and the last successful test, then the fields **Base
URL** (the address from your provider's documentation, without `/chat/completions`), **Model** and **API
key**, and the button **Save and test**. Saving sends only a short, fixed test prompt — no household data
— and stores the endpoint only if that test passes. While the test runs the button reads **Testing…** and
the fields are locked; a failure names its cause on the card
(the endpoint rejected the key, could not be reached, or did not answer with usable structured output),
and nothing is saved. The **API key is write-only**: the field is empty every time the card is read, the
card shows only **Key set** or **No key set**, and the key is never sent back to the browser. Tick
**Remove the stored API key** to drop it; a key typed in the same save is still used. While the Base URL
is empty over a saved endpoint the button reads **Remove endpoint** instead: it clears the address, the
model, the stored key and the consent given for that endpoint, and a neutral notice says so before you
press.

**Consent to send data.** The same card carries the consent block. Until consent is granted it shows
exactly what a learning run sends to this endpoint: the endpoint, whether it is on the **local network**
or **remote**, whether the transport is `https` or unencrypted `http`, the model, whether **device names**
are included, and the estimated size of the first request. Then the list of what is sent — statistics of
similar power steps, reference sessions of plug-metered devices, your captures, and refinement scores —
the line that no raw readings, timestamps or entity IDs are sent, and the note that the provider may keep
requests under its own terms. **Grant consent** is a write of its own: no save, no training start and no
other control grants it. Consent is stored for that endpoint origin and that device-names setting, so
changing either makes the next start ask again, and the block says so.

**Token and cost limits.** Input and output caps per run and per month, the maximum completion tokens per
call, the optional prices per million tokens and the monthly cost limit, saved with **Save limits**. Each
field's allowed range is shown as its hint, and a value outside it is refused on the field. Cross-field
rules are refused too: a monthly cost limit needs both prices, and the per-call maximum cannot exceed the
output cap per run. A reached limit pauses learning and shows a message under **Repairs**.

**Schedule.** Automatic learning **Off** or **Weekly**, with the weekday and the time in your Home
Assistant time zone, saved with **Save schedule**. The token and cost limits still apply to a scheduled
run, and the Training tab shows when the next run will start.

**Learning options.** Include device names in the prompt, the truncation guard, and validate after each
learning run, saved with **Save options**. Including names is the device-names fact the consent block
refers to; turning it on or off asks for consent again.

### Phase power and plug sessions (Devices tab)

**Phase power.** If your meter reports active power for single grid phases, map one to three of them
(**Phase L1 power**, **Phase L2 power**, **Phase L3 power**) to record per-phase data; total power stays
the basis for gross and remainder power either way. Only power sensors are listed, and the list is cut off
at 300 entries — a sensor that is not in it is reached through **Other sensor (enter its entity ID)** and
its entity ID is checked to be a power sensor. Two power sensors cannot be mapped to the same phase,
PowerGuesser's own sensors are refused, and so is a sensor that is already an Energy dashboard source or
metered device. **Invert phase sign** is for a meter whose phase sensors report the opposite sign of grid
power. Below the three selects the card shows one read-only line,
**Power sensors on your grid meter's device**, naming the power sensors found on the same Home Assistant
device as the grid meter (or "none found"); it maps nothing and changes nothing you can save. **Save phases** saves the mapping; saving with no phase mapped removes it. **Phase check** (run by
**Check again**, or when you change a phase) compares the mapped phases' sum with the current grid reading
and says whether it looks consistent, inverted or simply different — the check is advisory and never
blocks a save.

**Plug sessions.** A plug session uses the power sensor of a smart plug as a reference measurement for one
candidate or device. Pick a **Plug power sensor** and what it is **Measured for** (a candidate or a
confirmed device), optionally a **Planned end**, and press **Start session**. A candidate's session
reading is subtracted from the remainder while it runs; a confirmed device's own sensors keep running.
**Running sessions** lists what is open with its start and planned end, and each row has **End session**
(no confirmation). The plug cannot be one PowerGuesser already owns, one that is already an Energy
dashboard source or metered device, or one already used by a running session; a planned end must be in the
future. **Earlier sessions** lists the finished ones with their range and why they ended (**Ended by
you**, **Planned end reached**, **Plug became a power source**); a session whose target no longer exists
reads **A target that no longer exists** and can still be ended.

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
- A later **back-fill** of a device's history follows live detection (see *Back-filling a device's
  history*, above), so it also ignores dismissals.
- The **capture hints** (the capture insight, the near-twin check and the earlier-runs count) still
  count a dismissed run.

**A fully dismissed capture preview.** If you dismiss every run of a capture preview, the preview
leaves Review (there is no clean capture left to fit it). It is not listed in any **Dismissed (N)**
section then: the only way back is the **10-second Undo** of that last dismissal.

## After an update

When PowerGuesser has been updated but the browser tab is still running the earlier panel bundle,
the panel shows a **reload banner** reading that PowerGuesser was updated, with the button
**Reload page**. Press it to load the new version: the button reloads the page at its current address
with a one-time cache-busting parameter, so the browser fetches the new panel instead of reusing an old
copy. This is exactly the behaviour to expect after an update — no manual cache clearing and no missing
features.

## Troubleshooting

- **No PowerGuesser entry in the sidebar**: you are not an administrator, or Home Assistant has not
  been restarted since the install or update. Restart, then look again. If **Configure** says the panel
  is not available right now, see [Without the panel](CONFIGURATION.md#without-the-panel).
- **The heatmap is unavailable**: it reads "The heatmap is unavailable until the evidence has been
  recomputed." Evidence is recomputed once in the background after an update; the heatmap fills in
  once that pass has run.
- **A power trace says the data has aged out**: the raw power for that run is older than the
  **90-day buffer** and is no longer stored. The run itself and its figures stay.
- **An action fails after a learning run**: a learning run can replace the candidates you were
  looking at. Reload the list and try again.

## Next steps

- [Capturing a device run](CAPTURE.md) — how to teach one run, by panel, dashboard or automation.
- [Configuration](CONFIGURATION.md) — every option and default, including the capture surfaces.
- [Getting started](GETTING-STARTED.md) — first install and first learning run.
