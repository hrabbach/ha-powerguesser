// The English panel string table (UI-SPEC Copywriting Contract, D-07).
//
// Every user-visible string in the panel lives here, never inline in a view.
// `de.ts` is typed `Record<StringKey, string>`, so tsc enforces key parity and
// `test/i18n.test.ts` enforces placeholder parity. Typographic quotes are
// U+201C/U+201D; the ellipsis is U+2026; rhythm.tod_range uses an en dash U+2013.
export const en = {
  "app.title": "PowerGuesser",

  "nav.menu": "Open sidebar",
  "nav.back": "Back to candidates",
  "nav.refresh": "Refresh candidates",

  "common.na": "n/a",
  "common.loading": "Loading",

  "list.heading_count": "Candidates ({n})",
  "list.note":
    "Ranked by the share of unexplained energy they explain. The figures are local consistency checks, not measured accuracy.",
  "list.truncated": "Showing {shown} of {total} candidates.",

  "candidate.unnamed": "Unnamed candidate",
  "row.share": "{pct} % of residual energy",
  "row.examples.one": "1 captured example",
  "row.examples.other": "{n} captured examples",
  "row.runs.one": "1 run",
  "row.runs.other": "{n} runs",

  "chip.preview": "Preview",
  "chip.capture": "From captures",
  "chip.overlaps": "Overlaps {device}",
  "chip.overlaps_unknown": "Overlaps a confirmed device",
  "chip.similar_dismissed": "Similar to a dismissed candidate",
  "chip.merged": "{n} merged",
  "chip.plug_session": "Plug session active",

  "detail.empty": "Select a candidate to see its evidence.",
  "detail.share_validated":
    "Explains {train} % of residual energy (training {train} %, validation {val} %)",
  "detail.share_preview": "Explains {train} % of residual energy",
  "detail.examples.one": "Based on 1 captured example",
  "detail.examples.other": "Based on {n} captured examples",
  "detail.preview_note":
    "Preview, not yet validated: based on less than 21 days of data. Its estimates are provisional.",

  "action.confirm": "Confirm as device",
  "action.rename": "Rename candidate",
  "action.merge": "Merge candidates…",
  "action.dismiss": "Dismiss candidate",

  "evidence.heading": "Evidence",
  "evidence.caveat": "Heuristics, not accuracy",
  "evidence.pending":
    "Evidence is being computed in the background. Check again in a few minutes.",
  "evidence.pending_action": "Check again",
  "evidence.failed": "Evidence unavailable, will retry at the next learning run.",
  "evidence.recomputing":
    "Dismissed runs are already left out of the runs, counts and heatmap. The stored figures are being refreshed in the background after a dismissal or restore; some figures update only after that refresh.",

  "ov.runs": "Runs",
  "ov.captured": "Captured",
  "ov.first": "First run",
  "ov.last": "Last run",
  "ov.observed": "Days observed",
  "ov.observed_value": "{observed} of {days}",
  "ov.tz": "Time zone",

  "runs.heading": "Recent runs, newest first",
  "runs.none": "No runs yet",
  "runs.col.when": "When",
  "runs.col.duration": "Duration",
  "runs.col.step": "Step",
  "runs.col.energy": "Energy",
  "runs.col.source": "Source",
  "runs.source.detected": "Detected",
  "runs.source.captured": "Captured",
  "runs.source.captured_unmatched": "Captured, not matched by the detector",
  "runs.more": "…and {n} more",
  "runs.show_all": "Show all {n}",
  "runs.show_less": "Show fewer",
  "runs.col.action": "Action",
  "runs.all_dismissed":
    "Every run is dismissed. Restore runs under Dismissed to use them again.",

  "rhythm.heading": "Rhythm",
  "rhythm.too_few": "Too few runs yet ({n} of {min} needed)",
  "rhythm.freq": "Frequency",
  "rhythm.freq_value": "about {perDay} per day ({perWeek} per week)",
  "rhythm.tod": "Time of day",
  "rhythm.tod_range": "mostly {from}–{to}",
  "rhythm.tod_none": "no fixed time of day",
  "rhythm.weekdays": "Weekdays",
  "rhythm.weekdays_top": "most often {days}",
  "rhythm.weekdays_flat": "spread over the week",
  "rhythm.gap": "Typical gap",
  "rhythm.basis": "From {n} runs over {d} observed days",

  "profile.heading": "Profile",
  "profile.step": "Typical step",
  "profile.duration": "Typical duration",
  "profile.per_run": "Energy per run",
  "profile.per_day": "Energy per day",
  "profile.phase": "Phase",

  "hints.heading": "Hints (heuristic)",
  "hints.none": "None triggered",
  "hint.few_runs": "Few runs ({n})",
  "hint.wide_step_spread": "Step size varies widely",
  "hint.short_coverage": "Short coverage ({d} observed days)",
  "hint.unknown": "Other hint ({code})",

  "confirm.title": "Confirm device",
  "confirm.body":
    "Confirming creates a device with power and energy sensors that PowerGuesser estimates locally.",
  "confirm.field": "Device name",
  "confirm.warn_preview":
    "Unvalidated: this candidate is based on less than 21 days of data. Its estimates are provisional.",
  "confirm.warn_gate":
    "Preview from captures: based on {runs}; confirming needs at least {required}, or tick Confirm anyway.",
  "runs_captured.one": "1 captured run",
  "runs_captured.other": "{n} captured runs",
  "confirm.anyway": "Confirm anyway",
  "confirm.cta": "Confirm device",
  "confirm.cancel": "Cancel confirmation",
  "confirm.pending": "Confirming…",

  "rename.title": "Rename candidate",
  "rename.field": "Name",
  "rename.first_seen": "First seen as: {label}",
  "rename.cta": "Save name",
  "rename.cancel": "Cancel rename",
  "rename.pending": "Saving name…",
  "name.invalid": "Enter a name of 1 to 64 characters without control characters.",

  "merge.title": "Merge into {name}",
  "merge.body":
    "The selected candidates are combined into this one. They will no longer be listed, and later learning runs map them to this candidate. The shares and scores shown update at the next learning run.",
  "merge.field": "Candidates to merge into this one",
  "merge.none_selected": "Select at least one candidate.",
  "merge.cta": "Merge candidates",
  "merge.cancel": "Cancel merge",
  "merge.pending": "Merging…",

  "dismiss.title": "Dismiss {name}?",
  "dismiss.body":
    "It disappears from this list and cannot be restored from here.",
  "dismiss.cta": "Dismiss candidate",
  "dismiss.cancel": "Keep candidate",
  "dismiss.pending": "Dismissing…",

  "occ.dismiss": "Dismiss run",
  "occ.dismiss_aria": "Dismiss run from {when}",
  "occ.dismiss_pending": "Dismissing…",
  "occ.undo": "Undo",
  "occ.restore": "Restore run",
  "occ.restore_aria": "Restore run from {when}",
  "occ.restore_pending": "Restoring…",
  "occ.section": "Dismissed ({n})",
  "occ.list_label": "Dismissed runs ({n})",
  "occ.global_note":
    "Dismissed runs are left out of learning, refits and LLM examples for every candidate and device, not only this one. They stay in the buffer, and validation figures do not change.",
  "occ.from_here": "Dismissed here",
  "occ.from_other": "Dismissed from {name}",
  "occ.from_gone": "Dismissed from a candidate or device that no longer exists",
  "occ.below_min.one":
    "Too few runs remain after this dismissal: 1, fewer than the {min} needed for dependable results. Restore runs or wait for more.",
  "occ.below_min.other":
    "Too few runs remain after this dismissal: {n}, fewer than the {min} needed for dependable results. Restore runs or wait for more.",

  "occcfm.title": "Dismiss the plug-labelled capture from {when}?",
  "occcfm.body":
    "This run is a capture labelled by a smart plug, so it is measured ground truth. Dismissing it leaves it out of learning, refits and LLM examples for every candidate and device. It stays in the buffer, validation figures do not change, and you can restore it under Dismissed.",
  "occcfm.cta": "Dismiss run",
  "occcfm.cancel": "Keep run",

  "toast.confirmed": "\u201C{name}\u201D confirmed as a device.",
  "toast.renamed": "Renamed to \u201C{name}\u201D.",
  "toast.merged": "Candidates merged into \u201C{name}\u201D.",
  "toast.dismissed": "\u201C{name}\u201D dismissed.",

  "banner.reload_required":
    "PowerGuesser was updated. Reload this page to use the new version.",
  "banner.reload_action": "Reload page",
  "banner.offline":
    "Connection to Home Assistant lost. Actions are unavailable until it returns.",
  "banner.conflict":
    "This candidate changed or is no longer available because a learning run replaced it. Reload the list, then try again.",
  "banner.conflict_action": "Reload list",

  "error.generic": "The action failed. Try again. ({code})",
  "error.not_loaded":
    "PowerGuesser is not running. Reload the integration, then try again.",
  "error.load_heading": "Could not load candidates",
  "error.load_body":
    "Check that PowerGuesser is loaded and the connection to Home Assistant is up, then try again.",
  "error.retry": "Try again",

  "empty.heading": "No candidates to review yet",
  "empty.body":
    "Run learning first. Candidates appear here once a learning run has found repeating loads.",

  "orphans.one":
    "1 captured run has no target. Reassign or delete it with the PowerGuesser capture actions.",
  "orphans.other":
    "{n} captured runs have no target. Reassign or delete them with the PowerGuesser capture actions.",

  "forbidden.heading": "Administrator access required",
  "forbidden.body": "Only administrators can review PowerGuesser candidates.",

  "chart.unit": "W",
  "chart.gap_legend": "No data",

  "traces.heading": "Power traces",
  "traces.intro":
    "Raw power around each run, starting at the switch-on step, so you can judge whether runs look alike.",
  "traces.load": "Load power traces",
  "traces.hide": "Hide power traces",
  "traces.need_evidence": "Available once the evidence is ready.",
  "traces.view_multiples": "Small multiples",
  "traces.view_overlay": "Overlay",
  "traces.shown":
    "Showing {shown} of {total} stored runs, newest first.",
  "traces.all.one": "The only stored run is shown.",
  "traces.all.other": "All {n} stored runs are shown.",
  "traces.more.one": "Load 1 more",
  "traces.more.other": "Load {n} more",
  "traces.loading_more": "Loading\u2026",
  "traces.scale":
    "Same scale in every panel: 0 to {x} since switch-on, 0 to {y} W.",
  "traces.axis_x": "Time since switch-on",
  "traces.none":
    "No runs to show yet. New runs appear here when PowerGuesser detects this pattern again.",
  "traces.aged_tile": "Power data aged out of the buffer",
  "traces.aged_all":
    "None of these runs has power data left in the 90-day buffer.",
  "traces.gaps": "Gap in data",
  "traces.error": "Could not load the power traces.",
  "traces.tile_label": "Run {when}: {duration}, {step}, peak {peak}",
  "traces.overlay_label": "{n} runs overlaid, peak up to {peak}",
  "traces.overlay_dismiss_hint": "To dismiss a run, use Small multiples or Recent runs.",
  "traces.dismissed_note.one":
    "1 dismissed run is hidden here. See Dismissed under Recent runs.",
  "traces.dismissed_note.other":
    "{n} dismissed runs are hidden here. See Dismissed under Recent runs.",
  "traces.all_dismissed": "Every stored run is dismissed.",
  "traces.no_loaded_runs":
    "No loaded runs are left; the rest are dismissed. Load again to read the current runs.",

  "heat.heading": "Weekday and hour",
  "heat.caption.one":
    "1 detected run, by weekday and start hour ({tz}). Captured runs the detector missed are not counted.",
  "heat.caption.other":
    "{n} detected runs, by weekday and start hour ({tz}). Captured runs the detector missed are not counted.",
  "heat.table_label": "Detected runs by weekday and start hour",
  "heat.corner": "Weekday and hour",
  "heat.cell.one": "{day} {from}\u2013{to}: 1 run",
  "heat.cell.other": "{day} {from}\u2013{to}: {n} runs",
  "heat.legend": "Runs in that hour",
  "heat.none":
    "No detected runs yet, so there is nothing to plot. The heatmap fills in as PowerGuesser detects runs.",
  "heat.unavailable":
    "The heatmap is unavailable until the evidence has been recomputed.",

  "tab.label": "Sections",
  "tab.review": "Review",
  "tab.capture": "Capture",
  "tab.devices": "Devices",
  "nav.refresh_tab": "Refresh this view",
  "nav.back_devices": "Back to devices",
  "nav.back_compare": "Back to {name}",
  "group.candidates": "Candidates",
  "group.devices": "Devices",
  "kind.switched": "Switched",
  "kind.program": "Program",
  "compare.kind_candidate": "Candidate",
  "compare.kind_device": "Device",

  "action.compare": "Compare with…",
  "compare.title": "Compare {name} with…",
  "compare.body": "Pick a candidate or a confirmed device.",
  "compare.cta": "Show comparison",
  "compare.cancel": "Cancel comparison",
  "compare.none_selected": "Select one item to compare.",
  "compare.empty":
    "Nothing else to compare with yet. Capture a new device on the Capture tab, or wait until PowerGuesser finds more candidates.",
  "compare.heading": "Comparison",
  "compare.change": "Change comparison…",
  "compare.close": "Close comparison",
  "compare.trace_heading": "Median power trace",
  "compare.legend.one": "{side}: {name}, 1 run",
  "compare.legend.other": "{side}: {name}, median of {n} runs",
  "compare.band_note":
    "Band: 10th to 90th percentile of the runs (flat tint for A, hatched for B).",
  "compare.no_band": "Too few runs for a band.",
  "compare.no_trace": "No trace available.",
  "compare.aligned": "Aligned at the switch-on step.",
  "compare.chart_label":
    "Median traces of {a} and {b}, aligned at the switch-on step",
  "compare.diff_heading": "Differences",
  "compare.diff_note": "Difference is B minus A.",
  "compare.col_metric": "Measure",
  "compare.col_diff": "Difference",
  "compare.runs_per_day": "Runs per day",
  "compare.pattern_heading": "Pattern",
  "compare.not_comparable": "not comparable",
  "compare.step_note":
    "A switched device's step is its switch-on step, a program's is its plateau, so the two cannot be compared.",
  "compare.state_none": "{name} has no evidence yet.",
  "compare.state_pending": "Evidence for {name} is still being computed.",
  "compare.state_failed": "Evidence for {name} is unavailable.",
  "compare.error": "Could not load the comparison.",

  "cap.heading": "Capture",
  "cap.target.heading": "Capture target",
  "cap.target.field": "Capture for",
  "cap.target.choose": "Choose a target",
  "cap.target.new": "New device\u2026",
  "cap.target.hint":
    "Choose the target before you preview or start, so it is not reported as its own twin.",
  "cap.live.heading": "Live capture",
  "cap.live.idle":
    "Switch the device on, press Start capture, and press Stop capture once it has switched off.",
  "cap.start": "Start capture",
  "cap.start_pending": "Starting\u2026",
  "cap.stop": "Stop capture",
  "cap.stop_pending": "Stopping\u2026",
  "cap.cancel": "Cancel capture",
  "cap.live.recording":
    "Recording since {time}. Press Stop capture after the device has switched off. It stops by itself after {min} min.",
  "cap.live.target_for": "Capturing for {name}.",
  "cap.live.settling": "Stopped. Settling the result takes 1 to 3 minutes.",
  "cap.live.state.recording": "Recording",
  "cap.live.state.resolving": "Settling",
  "cap.live.state.done": "Settled",
  "cap.live.state.failed": "Failed",
  "cap.live.state.cancelled": "Cancelled",
  "cap.live.state.interrupted": "Interrupted",
  "cap.live.failed.no_off_edge":
    "No switch-off was found. The device may still have been running when the capture ended.",
  "cap.live.failed.no_edge_pair": "No switch-on and switch-off pair was found.",
  "cap.live.failed.timeout": "The capture ran out of time and stopped by itself.",
  "cap.live.failed.restart": "Home Assistant restarted during the capture.",
  "cap.live.failed.metered_or_flat":
    "The run is already covered by a metered device, so it leaves no step in the unexplained power.",
  "cap.live.failed.generic": "The capture did not finish ({code}).",
  "cap.live.busy_elsewhere":
    "A capture is already open. Stop or cancel it before starting another.",
  "cap.live.none":
    "No capture yet. Start a live capture and its settled result appears here.",
  "cap.err.invalid_window": "The end must be after the start.",
  "cap.err.future_end": "The end is in the future.",
  "cap.err.window_too_long": "The window is longer than {max_hours} hours.",
  "cap.err.too_short_for_rate":
    "The window is shorter than {min_seconds} seconds, too short for this meter.",
  "cap.err.interval_too_coarse":
    "This meter's sample interval is too coarse to detect steps.",
  "cap.err.outside_buffer": "The window is outside the stored power data.",
  "cap.err.across_gap": "The window contains missing power data.",
  "cap.err.ambiguous_local_time":
    "That local time occurs twice because of a clock change. Choose a time outside the repeated hour.",
  "cap.err.nonexistent_local_time":
    "That local time does not exist because of a clock change.",
  "cap.err.name": "Enter a device name for the new device.",
  "cap.err.target": "The target no longer exists. Choose another.",
  "cap.err.store_full":
    "The capture store is full of teaching captures. Delete one first.",

  "chart.empty":
    "No power data in this range. Choose another range, or move with Earlier and Later.",
  "chart.residual_name": "Unexplained power",
  "chart.residual_summary": "Unexplained power, {from} to {to}: {min} to {max} W.",
  "chart.residual_gaps.one": "1 gap in the data.",
  "chart.residual_gaps.other": "{n} gaps in the data.",
  "chart.error": "Could not load the power data.",
  "chart.loaded_at": "Loaded at {time}",
  "chart.stale_buffer":
    "The newest sample is from {when}. PowerGuesser may not be receiving power data right now.",

  "win.heading": "Select a past window",
  "win.intro":
    "Mark the time the device ran. PowerGuesser snaps it to the real switch-on and switch-off steps.",
  "win.range_label": "Time range",
  "win.earlier": "Earlier",
  "win.later": "Later",
  "win.buffer_start": "The stored power data starts {when}.",
  "win.loading_range": "Loading {range}\u2026",
  "win.arm": "Select window",
  "win.disarm": "Stop selecting",
  "win.armed_hint": "Drag across the chart to mark the window.",
  "win.zoom_hint":
    "Select a point on the chart to zoom to 6 hours, then mark the window.",
  "win.start": "Window start",
  "win.end": "Window end",
  "win.tz": "Times are in {tz}.",
  "win.span": "Selected: {duration}",
  "win.status_none": "No window selected.",
  "win.status_set":
    "Window selected: {from} to {to}, {duration}. Adjust the handles or times, then preview.",
  "win.too_short_drag": "That selection was too short. Drag a longer span.",
  "win.handle_start": "Window start handle",
  "win.handle_end": "Window end handle",
  "win.clear": "Clear selection",
  "win.preview": "Preview snapped window",
  "win.preview_pending": "Previewing\u2026",
  "win.stale":
    "The window changed since the preview. Preview again before creating.",
  "win.legend_draft": "Selected window",

  "result.heading_preview": "Preview of the snapped window",
  "result.heading_settled": "Latest capture",
  "result.nothing_saved": "Nothing is saved until you create the capture.",
  "result.stale_chip": "Out of date",
  "result.resnap_chip": "Snap changed",
  "result.resnap":
    "The snapped window changed while you were reviewing it. Check the new result, then create again.",
  "result.verdict.clean": "Clean",
  "result.verdict.contaminated": "Contaminated",
  "result.verdict.ambiguous": "Ambiguous",
  "result.verdict.none": "No pair found",
  "result.verdict_text.clean":
    "One clear switch-on and switch-off pair. It can teach PowerGuesser.",
  "result.verdict_text.contaminated":
    "It will not be used for teaching because of the points below.",
  "result.verdict_text.ambiguous":
    "Two pairs fit about equally well, so it will not be used for teaching. Draw a narrower window around the run you mean.",
  "result.flag.inside_edges": "Other steps happen inside the run.",
  "result.flag.magnitude_mismatch": "The switch-on and switch-off sizes differ.",
  "result.flag.timing_pm_1_sample": "The timing is uncertain by about one sample.",
  "result.on": "Switched on",
  "result.off": "Switched off",
  "result.window_echo": "Chosen window: {from} to {to}",
  "result.similar_heading": "Most similar",
  "result.similar_none": "Nothing similar found.",
  "result.twin": "Near twin",
  "result.twin_text": "This looks the same as {name}. You can still create it.",
  "result.earlier.one": "1 earlier run in the last {days} days looks like this.",
  "result.earlier.other":
    "{n} earlier runs in the last {days} days look like this.",
  "result.earlier_unavailable": "Earlier runs could not be counted.",
  "result.teaching_yes": "Used for teaching.",
  "result.teaching_no": "Not used for teaching.",
  "result.target_gone":
    "The target of this capture no longer exists. Reassign it or delete it.",
  "result.create": "Create capture",
  "result.create_pending": "Creating\u2026",
  "result.create_none_hint": "Nothing to save: no pair was found.",
  "result.created": "Saved. It now appears in Review as \u201C{name}\u201D.",
  "result.open_review": "Open Review",
  "result.delete": "Delete capture",
  "result.reassign": "Reassign capture\u2026",

  "capdel.title": "Delete this capture?",
  "capdel.body":
    "It is removed from PowerGuesser and no longer teaches it. Your power data is not changed.",
  "capdel.cta": "Delete capture",
  "capdel.cancel": "Keep capture",
  "capdel.pending": "Deleting\u2026",
  "capre.title": "Reassign capture",
  "capre.body": "Choose the target this capture should teach.",
  "capre.cta": "Reassign capture",
  "capre.cancel": "Keep assignment",
  "capre.pending": "Reassigning\u2026",
  "toast.capture_created": "Capture saved for \u201C{name}\u201D.",
  "toast.capture_deleted": "Capture deleted.",
  "toast.capture_reassigned": "Capture reassigned to \u201C{name}\u201D.",

  "dev.heading_count": "Devices ({n})",
  "dev.note":
    "Confirmed devices with their validation and drift status. Pending updates can be accepted or discarded here, and candidates can be merged into a device.",
  "dev.empty.heading": "No confirmed devices yet",
  "dev.empty.body": "Confirm a candidate in Review and it appears here.",
  "dev.error_heading": "Could not load devices",
  "dev.detail_empty": "Select a device to see its details.",
  "dev.chip.unvalidated": "Unvalidated",
  "dev.chip.validated_session": "Validated (plug session)",
  "dev.chip.validated_class": "Validated (peer plugs)",
  "dev.chip.drift": "Drift detected",
  "dev.row.error": "Energy error {pct} %",
  "dev.row.no_figure": "No validation figure yet",
  "dev.figure.validated": "Energy error {pct} % against real plug measurements",
  "dev.figure.unvalidated":
    "Unvalidated: no validation has passed yet. Its estimates are provisional.",

  "dev.val.heading": "Validation",
  "dev.val.error": "Energy error",
  "dev.val.basis.plug_session": "Measured in a plug session from {from} to {to}.",
  "dev.val.basis.class_holdout":
    "Median of {peers} comparable plug devices (class {class}) over the latest 7-day holdout window.",
  "dev.val.nde": "Normalised error (NDE)",
  "dev.val.mae": "Mean absolute error",
  "dev.val.baseline": "Baseline NDE (constant-power guess)",
  "dev.val.events": "Plug events measured",
  "dev.val.holdout": "Holdout window",
  "dev.val.cutoff": "Trained up to",
  "dev.val.unvalidated_heading": "Unvalidated",
  "dev.val.unvalidated_body":
    "No plug measurement has confirmed this device yet, so its estimates are provisional.",
  "dev.val.split":
    "Consistency check on the learning data: {pct} % energy difference. This is not measured accuracy.",

  "val.excluded.one":
    "1 run excluded from learning. Validation figures are not affected.",
  "val.excluded.other":
    "{n} runs excluded from learning. Validation figures are not affected.",

  "drift.heading": "Drift",
  "drift.none": "No drift detected.",
  "drift.insufficient": "Not enough evidence to judge drift.",
  "drift.since": "Since {date}",
  "drift.reason.match_score_low":
    "Detections match the learned pattern less well than before.",
  "drift.reason.edges_refused": "More steps than before are being refused.",
  "drift.reason.validation_error_rising":
    "The error against real plug measurements is rising.",
  "drift.reason.unknown": "Reason: {code}",

  "report.heading": "Latest validation report",
  "report.run_at": "Report from {when}",
  "report.state.none": "No report",
  "report.state.refused": "Refused",
  "report.state.not_passed": "Measured, did not pass",
  "report.state.passed": "Passed",
  "report.none":
    "No validation report yet. Run the run_validation action in Home Assistant to create one.",
  "report.refused": "The latest validation run was refused: {reason}",
  "report.reason.no_shadow_set":
    "there is no learned data set to validate yet. Run learning first.",
  "report.reason.grid_mismatch":
    "the meter's sample interval changed since learning.",
  "report.reason.event_types_mismatch":
    "the enabled event types changed since learning.",
  "report.reason.insufficient_data":
    "there is not enough data: at least {min_usable_days} usable days and {min_covered_holdout_days} covered holdout days are needed.",
  "report.reason.unknown": "reason code {code}.",
  "report.not_passed":
    "Plug devices measured: {n}. None passed the bars, so every estimate stays unvalidated.",
  "report.passed": "Plug devices measured: {n}, passed: {p}.",
  "report.classes_passed": "Classes passing: {p} of {n}",
  "report.sessions_passed": "Sessions passed: {p} of {n}",
  "report.show": "Show report details",
  "report.hide": "Hide report details",
  "report.classes": "Classes",
  "report.classes_none": "No class has a figure.",
  "report.col.class": "Class",
  "report.col.peers": "Peers",
  "report.col.passing": "Passing",
  "report.col.median": "Median error",
  "report.col.max": "Largest error",
  "report.col.result": "Result",
  "report.col.device": "Device",
  "report.col.window": "Window",
  "report.col.error": "Energy error",
  "report.result.pass": "Passed",
  "report.result.fail": "Did not pass",
  "report.session_reason.insufficient_data": "Not enough data",
  "report.session_reason.model_error": "Model error",
  "report.session_reason.unknown": "reason code {code}.",
  "report.sessions": "Plug sessions",
  "report.sessions_none": "No plug sessions.",
  "report.thresholds": "Pass bars",
  "report.th.max_device_error_pct": "Largest energy error for a device",
  "report.th.min_events_pass": "Plug events needed to pass",
  "report.th.min_events_figure": "Plug events needed for a figure",
  "report.th.min_usable_days": "Usable days needed",
  "report.th.min_covered_holdout_days": "Covered holdout days needed",
  "report.th.class_min_passing": "Passing peers needed per class",
  "report.th.class_max_median_pct": "Largest class median error",
  "report.th.class_max_peer_pct": "Largest single peer error",
  "report.holdout": "Holdout window",
  "report.cutoff": "Trained up to",

  "prop.heading": "Update available",
  "prop.source.learning": "From a learning run",
  "prop.source.capture": "From your captures",
  "prop.source.merge": "From a merge",
  "prop.source.unknown": "From another source ({code})",
  "prop.intro":
    "PowerGuesser proposes new detection parameters for this device. Nothing changes until you accept. The device keeps its sensors, entity IDs and energy total.",
  "prop.score": "Validation-day score",
  "prop.active": "Active version",
  "prop.proposed": "Proposed version",
  "prop.change": "Change",
  "prop.score_note":
    "Both versions were replayed on the validation days of the same learning run. This is a no-regression check, not measured accuracy.",
  "prop.score_basis_unknown":
    "Score basis: {code}. This is a consistency check, not measured accuracy.",
  "prop.ev.heading": "What this update is based on",
  "prop.ev.proposed_at": "Proposed",
  "prop.ev.captures": "Captured runs used",
  "prop.ev.merged": "Merged from",
  "prop.ev.added": "Runs added",
  "prop.validation_note":
    "Validation against real plug measurements belongs to the active version and is not changed by this proposal.",
  "prop.reversible":
    'The previous version is kept. Restore it in the device options under "Restore an earlier parameter version".',
  "prop.discard_hint":
    "Discarding keeps the active version. A later learning run or capture can propose again.",
  "prop.accept": "Accept update",
  "prop.accept_pending": "Accepting\u2026",
  "prop.discard": "Discard update",
  "prop.discard_pending": "Discarding\u2026",

  "chip.update_available": "Update available",
  "toast.prop_accepted": "Update accepted for \u201C{name}\u201D.",
  "toast.prop_discarded": "Update for \u201C{name}\u201D discarded.",
  "banner.prop_stale":
    "This update changed or is no longer available because a newer one replaced it. Reload the device, then try again.",
  "banner.prop_stale_action": "Reload device",

  "toast.occ_dismissed": "Run from {when} dismissed.",
  "toast.occ_dismissed_low":
    "Run from {when} dismissed. Runs are now below the recommended minimum, see the note under Recent runs.",
  "toast.occ_restored": "Run restored.",
  "banner.occ_stale":
    "This run is no longer listed because the evidence was recomputed. Reload to see the current runs.",
  "banner.occ_stale_action": "Reload runs",

  // --- Phase 14: merge into a confirmed device (MRG-04, MRG-05, MRG-07) -----

  "action.merge_device": "Merge into device…",
  "chip.merge_pending": "Merge pending",
  "chip.merge_returned": "Merge not applied",

  "mrg.dev.open": "Add a candidate…",
  "mrg.dev.title": "Add candidates to {name}",
  "mrg.dev.body":
    "PowerGuesser refits this device with the runs of the candidates you select and checks the result on held-out days. Nothing changes now: if the refit passes, it appears on this page as an update you can accept or discard. The selected candidates are hidden from Review while the merge is pending.",
  "mrg.dev.field": "Candidates to add to this device",
  "mrg.dev.none":
    "No candidate can be added right now. Only switched candidates that are visible in Review and not already pending a merge can be added.",
  "mrg.dev.replace_note":
    "A merge is already pending for this device. Starting another one refits with all pending candidates and replaces the open proposal.",
  "mrg.dev.cta": "Start merge",
  "mrg.dev.cancel": "Cancel merge",
  "mrg.dev.pending": "Starting merge…",

  "mrg.cand.title": "Merge {name} into a device",
  "mrg.cand.body":
    "PowerGuesser refits the device you pick with this candidate's runs and checks the result on held-out days. Nothing changes now: if the refit passes, it appears on the device as an update you can accept or discard. This candidate is hidden from Review while the merge is pending. To combine candidates with each other, use Merge candidates instead.",
  "mrg.cand.field": "Device",
  "mrg.cand.none":
    "No confirmed switched device is available. Confirm a candidate as a device first.",
  "mrg.cand.none_selected": "Select a device.",
  "mrg.cand.cta": "Start merge",
  "mrg.cand.cancel": "Cancel merge",
  "mrg.cand.pending": "Starting merge…",

  "mrg.open_device": "Open device",
  "toast.mrg_started":
    "Merge started. \u201C{name}\u201D is hidden from Review until the result is ready.",
  "toast.mrg_started_device":
    "Merge of \u201C{name}\u201D into \u201C{device}\u201D started. Review the proposal on the device page.",
  "banner.mrg_start_stale":
    "A candidate or this device changed while you were choosing. Reload, then try again.",

  "mrg.review_note.one":
    "1 candidate is hidden while its merge into a device is pending. It returns here if the merge does not go ahead.",
  "mrg.review_note.other":
    "{n} candidates are hidden while their merge into a device is pending. They return here if the merge does not go ahead.",

  "mrg.pend.heading": "Merge in progress",
  "mrg.pend.body":
    "PowerGuesser is refitting this device with the runs of the candidates below. This can take several minutes. Nothing about the device has changed. If the result passes the checks, it appears here as an update you can accept.",
  "mrg.pend.list_label": "Candidates in this merge",
  "mrg.pend.outcome_hint":
    "If a check fails, the candidates return to Review with the reason.",

  "prop.intro_merge":
    "You asked to merge candidates into this device. PowerGuesser refitted it with their runs and proposes the result. Nothing changes until you accept. The candidates stay hidden from Review until then. The device keeps its sensors, entity IDs and energy total.",
  "prop.score_note.merge_holdout":
    "Both versions were replayed on the same {days} held-out days, which the refit never saw. This is a no-regression check, not measured accuracy.",
  "prop.mrg.heading": "What this merge changes",
  "prop.mrg.runs.one": "1 run",
  "prop.mrg.runs.other": "{n} runs",
  "prop.mrg.range": "{first} to {last}",
  "prop.mrg.dup": "Already counted",
  "prop.mrg.kept": "Current runs still claimed",
  "prop.mrg.kept_value": "{x} of {y}",
  "prop.mrg.cutoff": "Fitted on data before",
  "prop.mrg.cutoff_note":
    "The last {days} days were held out and never used to fit.",
  "prop.mrg.checks":
    "This update was only proposed because it passed the quality gate, the comparison with the current version on the same days, and the check that the device's current runs are still matched.",
  "prop.mrg.plug_notice":
    "The plug link may drop or change with this merge. Accepting ends the current plug validation session, as any new version does. Check the link afterwards.",
  "prop.mrg.multimodal_notice":
    "The runs being added look like two different modes. Merging them may blur this device's model. Check the score change before you accept.",
  "prop.mrg.undo_hint":
    "After you accept, you can undo this merge on this page while no newer version is active. The candidates then return to Review.",
  "prop.mrg.discard_hint":
    "Discarding returns the candidates to Review with the reason. The device stays as it is.",

  "toast.mrg_accepted": "Merge accepted for \u201C{name}\u201D.",
  "toast.mrg_discarded":
    "Merge for \u201C{name}\u201D discarded. The candidates are back in Review.",

  "mrg.undo.heading": "Last merge",
  "mrg.undo.body": "Merged on {when}:",
  "mrg.undo.body_nonames": "Merged on {when}.",
  "mrg.undo.list_label": "Merged candidates",
  "mrg.undo.hint":
    "Undoing restores the version from before the merge, removes the merged names from this device and returns the candidates to Review. Sensors, entity IDs and the energy total stay.",
  "mrg.undo.open": "Undo merge…",
  "mrg.undo.blocked": "Newer versions exist; roll back those first, then undo the merge.",
  "mrg.undo.title": "Undo the merge into \u201C{name}\u201D?",
  "mrg.undo.dialog_body":
    "This restores the parameter version from before the merge and removes the merged names from this device. The candidates return to Review. Nothing is deleted: versions, sensors, entity IDs, the energy total and the candidates' runs are kept. A later merge needs a new refit and a new proposal.",
  "mrg.undo.cta": "Undo merge",
  "mrg.undo.cancel": "Keep merge",
  "mrg.undo.pending": "Undoing…",
  "toast.mrg_undone":
    "Merge undone for \u201C{name}\u201D. The candidates are back in Review.",
  "banner.mrg_undo_stale":
    "This merge can no longer be undone because the device changed. Reload the device to see its current state.",
  "banner.mrg_undo_blocked":
    "Newer versions exist; roll back those first, then undo the merge.",

  "mrg.out.title": "Merge into \u201C{device}\u201D not applied",
  "mrg.out.title_noname": "Merge not applied",
  "mrg.out.scores": "Active {current}, refit {new}",
  "mrg.out.reason.gate_failed":
    "The refit did not pass the quality gate. The device was not changed.",
  "mrg.out.reason.ab_failed":
    "On the same held-out days the refit scored worse than the current version. The device was not changed.",
  "mrg.out.reason.retention_failed":
    "The refit would have stopped matching too many of the device's current runs. The device was not changed.",
  "mrg.out.reason.refit_error":
    "The refit failed with an error. The device was not changed. Try again later; the Home Assistant log has details.",
  "mrg.out.reason.discarded":
    "You discarded the proposed merge. The device was not changed.",
  "mrg.out.reason.target_gone":
    "The target device was retired, deleted or is no longer confirmed.",
  "mrg.out.reason.run_dismissed":
    "A run used by this merge was dismissed, so the proposal was withdrawn. Merge again to refit without it.",
  "mrg.out.reason.undone":
    "The merge into this device was undone. This candidate is back in Review.",
  "mrg.out.reason.insufficient_data":
    "There was not enough data before and during the held-out days to check the refit. The device was not changed. Try again when more days are recorded.",
  "mrg.out.reason.unknown":
    "Merge not applied ({code}). The device was not changed.",
} as const;

export type StringKey = keyof typeof en;
