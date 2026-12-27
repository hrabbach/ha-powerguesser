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
  "chip.resembles": "Resembles {device}",
  "chip.resembles_unknown": "Resembles a confirmed device",
  "chip.resembles_overlaps": "Resembles and overlaps {device}",
  "chip.resembles_overlaps_unknown": "Resembles and overlaps a confirmed device",
  "chip.similar_dismissed": "Similar to a dismissed candidate",
  "chip.merged": "{n} merged",
  "chip.plug_session": "Plug session active",

  "resembles.col_this": "This candidate",
  "resembles.col_device_unknown": "Confirmed device",
  "resembles.table_label":
    "Typical step and typical duration of this candidate and {device}",
  "resembles.device_generic": "a confirmed device",
  "resembles.compare": "Compare with {device}",
  "resembles.compare_unknown": "Compare with the confirmed device",
  "resembles.merge": "Merge into {device}…",
  "resembles.merge_unknown": "Merge into the confirmed device…",
  "resembles.note": "Nothing is merged unless you confirm it.",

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
  "tab.share": "Share",
  "tab.training": "Training",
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
  "cap.err.across_gap": "The window or the 2 minutes around it contain missing power data.",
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
    "No validation report yet. Start one from the Training tab, or run the run_validation action in Home Assistant.",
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
    "The previous version is kept. Restore it with \u201cRoll back\u2026\u201d in the device's parameter versions.",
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

  // --- Phase 22: device versions, roll back, rename (SET-08/09, S79/S80; D-17,
  // D-18, D-22, D-27) ------------------------------------------------------

  "dev.versions.heading": "Parameter versions",
  "dev.versions.lead":
    "Each accepted update or merge is stored as a version. Rolling back restores an earlier version; the device keeps its sensors, entity IDs and energy total.",
  "dev.versions.col.version": "Version",
  "dev.versions.col.source": "Source",
  "dev.versions.col.accepted": "Accepted",
  "dev.versions.col.state": "State",
  "dev.versions.source.confirm": "Confirmed",
  "dev.versions.source.proposal": "Update",
  "dev.versions.source.capture": "Capture",
  "dev.versions.source.merge": "Merge",
  "dev.versions.source.learning": "Learning run",
  "dev.versions.source.other": "Other",
  "dev.versions.state.active": "Active",
  "dev.versions.state.merge_undone": "Merge undone",
  "dev.versions.row": "Version {v}",
  "dev.versions.rollback": "Roll back\u2026",
  "dev.versions.rollback_aria": "Roll back to version {v}",
  "dev.versions.rollback_aria_active": "Version {v} is the active version",
  "dev.versions.rollback_aria_merge_undone":
    "Version {v} is an undone merge and cannot be restored",
  "dev.versions.only_one":
    "Only one version exists, so there is nothing to roll back to.",
  "dev.versions.stale":
    "The versions changed elsewhere, so nothing was rolled back. Reload the device, then try again.",
  "dev.rollback.title": "Roll back to version {v}?",
  "dev.rollback.body":
    "The device keeps its sensors, entity IDs and energy total. Only the detection parameters change to those of version {v}.",
  "dev.rollback.merge_note":
    "This also undoes an accepted merge and returns its candidates to Review.",
  "dev.rollback.keep": "Keep current version",
  "dev.rollback.cta": "Roll back",
  "dev.rollback.pending": "Rolling back\u2026",
  "dev.toast.rolled_back": "Rolled back to version {v}.",
  "dev.rename.open": "Rename\u2026",
  "dev.rename.title": "Rename device",
  "dev.rename.stale":
    "This device changed elsewhere, so it was not renamed. Reload the device, then try again.",
  "dev.toast.renamed": "Device renamed.",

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

  // --- Phase 15: history back-fill (BKF-01..05; D-08, D-10, D-11) ----------

  "bkf.open": "Back-fill history\u2026",

  "bkf.card.heading": "Back-filled history",
  "bkf.card.heading_job": "History back-fill",
  "bkf.card.range": "Range",
  "bkf.card.written": "Written",
  "bkf.card.total": "Energy added",
  "bkf.kwh": "{kwh} kWh",
  "bkf.chip.stale": "Stale",
  "bkf.chip.unverified": "Not verified",
  "bkf.card.stale_note":
    "The device's parameters changed after this back-fill. Run it again to replace the range with what the current version would have counted.",
  "bkf.card.unverified_note":
    "Writing this back-fill was interrupted. Remove it, then run it again.",
  "bkf.card.entity_missing":
    "The device's energy sensor is missing, so this back-fill cannot be changed now. It stays recorded until the sensor returns.",
  "bkf.card.rerun": "Run again\u2026",
  "bkf.card.remove": "Remove back-filled history\u2026",
  "bkf.card.ready": "A back-fill preview is ready: {kwh} kWh over {days} days.",
  "bkf.card.review": "Review back-fill\u2026",
  "bkf.card.failed":
    "The back-fill preview failed. Try again; if it keeps failing, check the Home Assistant log.",
  "bkf.card.cancelled": "The back-fill preview was cancelled.",
  "bkf.card.retry": "Try again",

  "bkf.progress.label": "Replaying detection over the buffer",
  "bkf.progress.day": "Day {i} of {n}",
  "bkf.progress.starting": "Starting\u2026",
  "bkf.job.cancel": "Cancel back-fill",
  "bkf.job.cancelling": "Cancelling\u2026",

  "bkf.dlg.title": "Back-fill history for \u201C{name}\u201D",
  "bkf.dlg.running_body":
    "PowerGuesser replays live detection over the buffered history, one day at a time. You can close this dialog; the preview keeps running and appears on the device.",
  "bkf.dlg.total": "Energy to add",
  "bkf.dlg.days": "Days covered",
  "bkf.dlg.skipped": "Hours skipped (gaps)",
  "bkf.dlg.range": "Range",
  "bkf.dlg.coverage":
    "An hour gets a value only when at least {pct} % of its samples are present; other hours get no value, never zero.",
  "bkf.dlg.validation": "Validation",
  "bkf.dlg.estimate":
    "This device is not validated by a plug measurement. The back-filled energy is an estimate.",
  "bkf.dlg.ack": "I understand that the back-filled energy is an estimate.",
  "bkf.dlg.plug":
    "A plug already meters this load ({plugs}). Its power is subtracted before detection, so the back-fill can count less than the device used.",
  "bkf.dlg.plug_parent":
    "The plug sits under a parent meter in the Energy dashboard. Check that the parent does not count this energy a second time.",
  "bkf.dlg.dismissals":
    "Dismissals do not change this; it reflects what live detection would have counted.",
  "bkf.dlg.replace":
    "Running back-fill again replaces this range. The live sensor and its energy counter do not change.",
  "bkf.dlg.replace_existing": "Writing replaces the back-fill written on {when}.",
  "bkf.dlg.days_show": "Show values per day ({n})",
  "bkf.dlg.days_hide": "Hide values per day",
  "bkf.dlg.col_date": "Day",
  "bkf.dlg.col_kwh": "Energy (kWh)",
  "bkf.dlg.col_coverage": "Coverage",
  "bkf.dlg.col_gaps": "Gaps",
  "bkf.dlg.no_data": "No data",
  "bkf.dlg.gap_hours": "{n} h skipped",
  "bkf.dlg.no_gaps": "None",
  "bkf.dlg.empty":
    "No hour in the buffer has enough samples, so there is nothing to write.",
  "bkf.dlg.close": "Close",
  "bkf.dlg.write": "Write back-filled history",
  "bkf.dlg.writing": "Writing\u2026",

  "bkf.rm.title": "Remove the back-filled history of \u201C{name}\u201D?",
  "bkf.rm.body":
    "This removes {kwh} kWh of back-filled history from {from} to {to}. Live history, the sensor and its energy counter stay as they are.",
  "bkf.rm.cancel": "Keep history",
  "bkf.rm.cta": "Remove history",
  "bkf.rm.pending": "Removing\u2026",

  "toast.bkf_written": "Back-filled history written for \u201C{name}\u201D.",
  "toast.bkf_removed": "Back-filled history removed for \u201C{name}\u201D.",
  "toast.bkf_cancelled": "Back-fill preview cancelled.",
  "banner.bkf_stale":
    "The back-fill preview no longer matches the device. Run the back-fill again.",
  "banner.bkf_remove_stale":
    "This back-fill changed. Reload the device to see its current state.",
  "banner.bkf_reload": "Reload device",

  "bkf.refused.busy":
    "Another PowerGuesser job is running. Try again when it has finished.",
  "bkf.refused.not_confirmed": "Only a confirmed device can be back-filled.",
  "bkf.refused.model_unavailable":
    "Live detection does not use this device's model right now (for example after a sample-interval change), so there is nothing to replay.",
  "bkf.refused.entity_missing": "The device's energy sensor is missing.",
  "bkf.refused.not_recorded":
    "The recorder does not record this device's energy sensor, so its history cannot be written.",
  "bkf.refused.no_live_history":
    "The device has no recorded live hour of energy statistics yet. Wait until its first live hour is recorded, then try again.",
  "bkf.refused.already_covered":
    "Live history already reaches back to the start of the buffered data, so there is nothing to back-fill.",
  "bkf.refused.acknowledge_required":
    "Confirm that the back-filled energy is an estimate.",
  "bkf.refused.preview_required":
    "Run the preview first; only a previewed result is written.",
  "bkf.refused.nothing_to_write":
    "There is nothing to write: no hour has enough samples.",
  "bkf.refused.unit_unsupported":
    "The energy sensor uses a unit PowerGuesser cannot convert.",
  "bkf.refused.verify_failed":
    "The recorder did not confirm the change. Nothing more was written; check the Home Assistant log.",
  "bkf.refused.worker_failed":
    "The replay failed. Try again; if it keeps failing, check the Home Assistant log.",
  "bkf.refused.invalid_request": "The request was not valid.",

  // Phase 16: Share tab (UI-SPEC Copywriting Contract, full string table).
  // No string here describes the file with the word the copy rule bans
  // (test/i18n.test.ts pins it).
  "share.heading": "Share a profile",
  "share.intro":
    "This page shows exactly what a shareable profile file contains. You can save it on this device or, if you choose, upload it to the PowerGuesser project. Nothing is sent unless you turn on uploading further down this page.",
  "share.included.heading": "What the file contains",
  "share.included.sig":
    "Signatures and fingerprints of devices and candidates, with one category each",
  "share.included.traces":
    "Power traces and captures, with times relative to the start of each run",
  "share.included.validation": "Validation results",
  "share.included.hour":
    "The local hour of day (0 to 23) at which each run started",
  "share.included.phase":
    "For each device and candidate, the electrical phase (L1, L2 or L3) its load mostly sits on and how each of its power states splits across the three phases, when per-phase power is configured",
  "share.included.window":
    "Only if you turn it on below: a window of whole-house and unexplained power",
  "share.excluded":
    "Never in the file: names, entity IDs, location, time zone, dates, and your solar, grid or battery series.",

  "share.consent.heading": "Power window",
  "share.consent.label":
    "Include a window of whole-house and unexplained power, as means of at least 5 minutes",
  "share.consent.body":
    "Off by default. When on, the file also contains one stretch of your whole-house power and the part PowerGuesser cannot explain, as means of at least 5 minutes with times relative to the start of the stretch. Daily patterns, such as when the house is empty or when the sun rises, can still be seen in the values. This setting is saved at once and makes the preview out of date.",
  "share.consent.saving": "Saving…",
  "toast.share_consent_on":
    "Power window turned on. Rebuild the preview to include it.",
  "toast.share_consent_off":
    "Power window turned off. Rebuild the preview to update it.",

  "share.cat.heading": "Categories",
  "share.cat.body":
    "Each device and candidate in the file carries one category and nothing else that identifies it. Names are shown on this page only and are never in the file.",
  "share.cat.summary": "{auto} suggested automatically, {user} set by you",
  "share.cat.unknown.one":
    "1 entry has no category yet. Choose one below, or leave it as Unknown.",
  "share.cat.unknown.other":
    "{n} entries have no category yet. Choose one below, or leave them as Unknown.",
  "share.kind.device": "Device",
  "share.kind.candidate": "Candidate",
  "share.catsrc.llm": "Suggested automatically",
  "share.catsrc.user": "Set by you",
  "share.cat.select_aria": "Category for {name}",
  "share.cat.confirm": "Confirm",
  "share.cat.confirm_aria": "Confirm category {category} for {name}",
  "share.cat.saving": "Saving…",
  "toast.share_category":
    "Category for “{name}” set to {category}. Rebuild the preview to include it.",

  // The 15 category codes, in the order of engine/learning/prompts.py CATEGORIES.
  "share.category.oven": "Oven",
  "share.category.hob": "Hob",
  "share.category.kettle": "Kettle",
  "share.category.dryer": "Dryer",
  "share.category.water_heater": "Water heater",
  "share.category.dishwasher": "Dishwasher",
  "share.category.washer": "Washing machine",
  "share.category.ev_charger": "EV charger",
  "share.category.heat_pump": "Heat pump",
  "share.category.aircon": "Air conditioner",
  "share.category.heater": "Heater",
  "share.category.other_resistive": "Other resistive load",
  "share.category.other_motor": "Other motor load",
  "share.category.other": "Other",
  "share.category.unknown": "Unknown",
  "share.category.unrecognised": "Unrecognised ({code})",

  "share.preview.heading": "File preview",
  "share.preview.body":
    "Build the preview to see what the file contains, how large each part is and its SHA-256. It is built in the background at low priority.",
  "share.build.cta": "Build preview",
  "share.build.rebuild": "Rebuild preview",
  "share.build.pending": "Building preview…",
  "share.build.status":
    "Building the preview. This can take a while on small hardware.",
  "share.build.done": "Preview ready.",
  "toast.share_built": "Preview ready: {size}.",

  "share.table.heading": "Contents",
  "share.col.section": "Section",
  "share.col.count": "Entries",
  "share.col.size": "Size",
  "share.sec.signatures": "Signatures and fingerprints",
  "share.sec.traces": "Traces and captures",
  "share.sec.validation": "Validation results",
  "share.sec.window": "Power window",
  "share.sec.unknown": "Other section ({id})",
  "share.count.devices.one": "1 device",
  "share.count.devices.other": "{n} devices",
  "share.count.candidates.one": "1 candidate",
  "share.count.candidates.other": "{n} candidates",
  "share.count.runs.one": "1 run",
  "share.count.runs.other": "{n} runs",
  "share.count.results.one": "1 result",
  "share.count.results.other": "{n} results",
  "share.count.values.one": "1 value",
  "share.count.values.other": "{n} values",
  "share.size_note": "Section sizes are before compression.",
  "share.hour_notice":
    "Each run in the file carries the local hour of day (0 to 23) at which it started, and each device and candidate carries how its runs spread over the 24 hours and the 7 weekdays. There are no dates, no weekday per run and no time zone. This time pattern helps the model learn when devices are used, and it makes the file easier to link to a household.",
  "share.window_note":
    "The power window uses times relative to its own start. Daily patterns can still be read from the values.",
  "share.total": "File size (compressed)",
  "share.total_value": "{size} (limit {limit})",
  "share.sha": "SHA-256",
  "share.sha.copy": "Copy SHA-256",
  "toast.share_sha_copied": "SHA-256 copied.",
  "toast.share_sha_copy_failed":
    "Could not copy. The SHA-256 is selected; copy it manually.",

  "share.stale.title": "Preview out of date",
  "share.stale.consent":
    "The power window setting changed since this preview was built. Rebuild to see the file it would produce.",
  "share.stale.category":
    "A category changed since this preview was built. Rebuild to see the file it would produce.",
  "share.stale.data":
    "The profile changed since this preview was built. Rebuild to see the current file.",
  "share.stale.expired":
    "This preview is no longer stored on this device. Rebuild to create it again.",
  "share.stale.unknown": "This preview is out of date ({code}). Rebuild it.",
  "share.stale.figures": "The figures above are from the last build.",

  "share.dl.cta": "Download file",
  "share.dl.pending": "Preparing download…",
  "share.dl.note": "Saves {file} on this device. Downloading sends nothing.",
  "share.dl.reason.none": "Build a preview first.",
  "share.dl.reason.building": "Wait until the preview is built.",
  "share.dl.reason.stale": "Rebuild the preview first.",
  "toast.share_downloaded": "Download started: {file}",

  "share.empty.heading": "Nothing to share yet",
  "share.empty.body":
    "A profile needs at least one learned candidate or confirmed device. Run learning or confirm a candidate, then come back.",
  "share.error.heading": "Could not load the share page",
  "share.error.body":
    "The page could not be read from Home Assistant. Check the connection and try again.",
  "share.forbidden.body": "Only administrators can share a profile.",

  "banner.share_already_running":
    "Another PowerGuesser job is running. Try again when it has finished.",
  "banner.share_too_large":
    "The profile is larger than the {limit} limit, so no file was built. Nothing was cut to make it fit.",
  "banner.share_empty": "There is nothing to share yet.",
  "banner.share_failed":
    "Building the preview failed ({code}). Try again; the Home Assistant log has details.",
  "banner.share_corrupt":
    "The file did not match the preview and was not saved. Rebuild the preview.",
  "banner.share_conflict":
    "A device or candidate changed while you were editing. Reload, then try again.",
  "banner.share_reload": "Reload",

  // Phase 17: consent-gated upload (UI-SPEC Copywriting Contract, both string
  // tables). The legal-facing wording (the share.priv.* values, the occupants
  // tick, the withdraw note, the consent toasts) is a research draft for the
  // owner's self-review; a change of substance bumps CONSENT_TEXT_VERSION in
  // lib/privacy-facts.ts and in const.py together (D-06). Placeholders: {host},
  // {name}, {address}, {mailbox}, {country}, {sha}, {size}, {when}, {code} are
  // text-bound values; no string calls the file anonymous.
  "share.priv.heading": "How your data is used",
  "share.priv.lead":
    "Read this before you upload anything. It summarises what happens to the file; the full privacy document is linked below.",
  "share.priv.controller.term": "Controller",
  "share.priv.controller": "{name}, {address}. Contact: {mailbox}",
  "share.priv.purpose.term": "Purpose",
  "share.priv.purpose":
    "Improving how PowerGuesser detects household devices, including training models. Nothing else.",
  "share.priv.data.term": "What is sent",
  "share.priv.data":
    "The file shown in the preview above: signatures, traces and validation results, the local hour of day of each run, and how runs spread over the 24 hours and the 7 weekdays. It contains no names, dates or time zone. The time pattern makes the file easier to link to a household. If the power window is on, the file also contains that window. Each upload also carries, outside the file, a random sharing ID, the file's SHA-256 and the file format version.",
  "share.priv.recipient.term": "Recipient",
  "share.priv.recipient":
    "The PowerGuesser collection server at {host}, run by the controller. Files are stored privately and are never published raw.",
  "share.priv.country.term": "Hosted in",
  "share.priv.country": "{country} (European Union)",
  "share.priv.conn.term": "Connection data",
  "share.priv.conn":
    "The collection server application logs no IP addresses. The reverse proxy in front of it keeps IP addresses for at most 5 days to prevent abuse, then deletes them automatically.",
  "share.priv.retention.term": "Retention",
  "share.priv.retention":
    "Each file is deleted automatically 24 months after it was received. Models already trained from it are not affected.",
  "share.priv.rights.term": "Your rights",
  "share.priv.rights":
    "You can withdraw consent at any time on this page. You may ask the controller for information, and you may complain to a data protection authority.",
  "share.priv.deletion.term": "Removal on request",
  "share.priv.deletion":
    "Files cannot be deleted from this panel. You can ask for their removal by email to {mailbox}, quoting the first 8 characters of your sharing ID. Once consent is withdrawn this device no longer shows the ID, so note it before you withdraw if you may want that. Without a request, files are kept until they expire.",
  "share.priv.basis.term": "Legal basis",
  "share.priv.basis": "Your consent (Art. 6(1)(a) GDPR).",
  "share.priv.link":
    "Read the full privacy document (opens in a new tab)",
  "share.upload.heading": "Upload to the PowerGuesser project",
  "share.upload.off.body":
    "Uploading is off. Nothing leaves this device unless you give consent below.",
  "share.upload.dest": "Files are sent to {host} over HTTPS and nowhere else.",
  "share.upload.scope.on":
    "The file includes the power window (turned on above).",
  "share.upload.scope.off":
    "The file does not include the power window (turned off above).",
  "share.upload.tick":
    "I am entitled to share this household's data, and other occupants are informed.",
  "share.upload.consent.cta": "Give consent",
  "share.upload.reconsent.cta": "Give consent again",
  "share.upload.consent.reason": "Tick the box above first.",
  "share.upload.saving": "Saving…",
  "share.upload.withdraw.cta": "Withdraw consent",
  "share.upload.withdraw.note":
    "Stops all uploads and removes your sharing ID from this device. Files already received are kept until they expire, unless you ask for their removal by email; note the first 8 characters of your sharing ID first if you may want that.",
  "share.upload.renew.title": "Uploads are paused",
  "share.upload.renew.body":
    "What you agreed to no longer matches what would be sent. Nothing is sent until you consent again.",
  "share.upload.renew.endpoint":
    "The collection server address changed. It is now {host}.",
  "share.upload.renew.schema": "The file format changed.",
  "share.upload.renew.text": "The data-use text changed. Read it above.",
  "share.upload.renew.scope_on":
    "The power window setting changed. Files would now include the power window.",
  "share.upload.renew.scope_off":
    "The power window setting changed. Files would no longer include the power window.",
  "share.upload.renew.unknown":
    "Something about the upload changed ({code}).",
  "share.consent.upload_note":
    "If uploading is on, changing this setting pauses uploads until you give consent again.",
  "toast.share_consent_on_paused":
    "Power window turned on. Uploads are paused until you give consent again.",
  "toast.share_consent_off_paused":
    "Power window turned off. Uploads are paused until you give consent again.",
  "toast.upload_consented":
    "Consent saved. Uploading is on. Nothing has been sent yet.",
  "toast.upload_withdrawn":
    "Consent withdrawn. No further uploads will be made. Files already received stay stored until they expire.",
  "banner.upload_consent_mismatch":
    "The consent text on this page is out of date, so no consent was saved. Reload the panel, read the text and give consent again.",
  "share.upload.now.cta": "Upload profile now",
  "share.upload.now.pending": "Uploading…",
  "share.upload.now.note":
    "Sends the file from the preview above to {host}. Its SHA-256 starts with {sha}.",
  "share.upload.now.status": "Sending the file to {host}.",
  "share.upload.reason.empty": "There is nothing to upload yet.",
  "share.upload.reason.same":
    "This exact file is already uploaded. Upload again after the profile changes.",
  "share.upload.schedule.label": "Upload automatically every week",
  "share.upload.schedule.body":
    "Off by default. When on, PowerGuesser builds the file in the background once a week, at a fixed time that was chosen at random when you gave consent, and uploads it only if it changed since the last upload. A failed upload is tried again after 24 hours. After three failed attempts in a row, Home Assistant shows a message under Repairs. You can turn this off at any time.",
  "toast.upload_schedule_on":
    "Weekly upload turned on. The next upload is planned for {when}.",
  "toast.upload_schedule_off":
    "Weekly upload turned off. No upload is planned.",
  "share.upload.status.heading": "Status",
  "share.upload.status.state.term": "Uploading",
  "share.upload.status.state.on": "On",
  "share.upload.status.state.paused": "Paused until you give consent again",
  "share.upload.status.attempt.term": "Last attempt",
  "share.upload.status.attempt": "{when}: {outcome}",
  "share.upload.status.never": "No upload yet",
  "share.upload.status.last.term": "Last upload",
  "share.upload.status.next.term": "Next upload",
  "share.upload.status.next.none": "Not scheduled",
  "share.upload.status.next.paused": "Paused",
  "share.upload.status.failures.term": "Failed attempts in a row",
  "share.upload.status.given.term": "Consent given",
  "share.upload.status.scope.term": "Scope",
  "share.upload.status.scope.on": "With the power window",
  "share.upload.status.scope.off": "Without the power window",
  "share.upload.status.host.term": "Collection server",
  "share.upload.status.id.term": "Sharing ID (first 8 characters)",
  "share.upload.status.id.hint":
    "Quote these 8 characters to ask for removal of your files by email.",
  "share.upload.outcome.ok": "Uploaded",
  "share.upload.outcome.skipped_unchanged":
    "Skipped, nothing changed since the last upload",
  "share.upload.outcome.failed": "Failed ({code})",
  "share.upload.outcome.deferred": "Collection server busy, will retry",
  "share.upload.outcome.deferred_manual":
    "Collection server busy, try again later",
  "share.upload.outcome.unknown": "Unknown result ({code})",
  "toast.upload_done": "Uploaded {size} to {host}.",
  "toast.upload_deferred":
    "The collection server is busy. Nothing was uploaded. Try again later.",
  "banner.upload_failed":
    "The upload failed ({code}). Nothing was changed on this device. Try again; the Home Assistant log has details.",
  "banner.upload_rejected":
    "The collection server did not accept the file ({code}). Nothing was stored. The Home Assistant log has details.",
  "banner.upload_stale":
    "The preview changed before it could be uploaded, so nothing was sent. Rebuild the preview and try again.",
  "banner.upload_not_allowed":
    "Nothing was sent: your upload consent changed. See the upload card for what to do.",
  "banner.upload_busy":
    "An upload is already running. Try again when it has finished.",

  // Phase 20: Training tab (UI-SPEC "Full string table", English column; D-13,
  // D-17, D-18, D-20..D-23, D-37). The last-wave validation keys ship in 20-08.
  "training.heading": "Training",
  "training.lead":
    "A run sends summaries of your power data to the LLM endpoint you set up and proposes devices for you to review. Starting here runs the same checks as the Learn devices button.",
  "training.row.status": "Status",
  "training.row.next": "Next scheduled run",
  "training.row.month_in": "Input tokens this month",
  "training.row.month_out": "Output tokens this month",
  "training.row.stage": "Stage",
  "training.row.elapsed": "Elapsed",
  "training.row.run_in": "Input tokens, this run",
  "training.row.run_out": "Output tokens, this run",
  "training.status.idle": "Idle",
  "training.status.busy": "Busy",
  "training.status.cancelling": "Cancelling…",
  "training.stage.prepare": "Preparing data",
  "training.stage.ask": "Asking the model, round {n}",
  "training.stage.check": "Checking results",
  "training.stage.save": "Saving candidates",
  "training.stage.final": "Final check",
  "training.val.of": "{used} of {cap}",
  "training.next.off": "Schedule is off",
  "training.start.cta": "Start training",
  "training.start.pending": "Starting…",
  "training.cancel.cta": "Cancel run",
  "training.cancel.pending": "Cancelling…",
  "training.reason.busy": "Wait until the other job has finished.",
  "training.refused.no_endpoint":
    "No LLM endpoint is set up, so nothing was started. Set one up in the LLM endpoint card below.",
  "training.refused.no_consent":
    "Sending data to the LLM endpoint has not been confirmed yet, so nothing was started. Grant consent in the LLM endpoint card below.",
  "training.refused.insufficient_data.one":
    "There is not enough history yet. About {n} more day of data is needed.",
  "training.refused.insufficient_data.other":
    "There is not enough history yet. About {n} more days of data are needed.",
  "training.refused.already_running":
    "Another job is running, so nothing was started. Try again when it has finished.",
  "training.refused.cap_reached":
    "The monthly token or cost limit is already reached, so nothing was started. The limits reset at the start of next month, or you can raise them in the limits card below.",
  "training.refused.interval_assumed":
    "The sample interval of your power meters has not been measured yet, so nothing was started. This normally takes a few minutes after setup; if it does not change, check the Effective sample interval sensor.",
  "training.refused.unknown":
    "The run could not be started ({code}). Nothing was changed.",
  "training.action.llm": "Open LLM settings",
  "training.action.consent": "Review and grant consent",
  "training.action.budget": "Open limits",
  "training.busy.backfill":
    "Back-fill is running. Start is available when it has finished.",
  "training.busy.bundle":
    "A share file is being built. Start is available when it has finished.",
  "training.busy.validation":
    "Validation is running. Start is available when it has finished.",
  "training.busy.refit":
    "Refit is running. Start is available when it has finished.",
  "training.busy.rescore":
    "Rescoring is running. Start is available when it has finished.",
  "training.busy.evidence":
    "Evidence is being updated. Start is available when it has finished.",
  "training.busy.unknown":
    "Another job is running. Start is available when it has finished.",
  "training.cancel.title": "Cancel this training run?",
  "training.cancel.body":
    "The run stops now and candidates that are not saved yet are discarded. Requests already sent still count against your token and cost limits, as an estimate. Nothing else is changed.",
  "training.cancel.keep": "Keep running",
  "training.cancel.error": "The run could not be cancelled. Try again. ({code})",
  "training.toast.cancelled": "Run cancelled.",
  "training.toast.cancel_requested":
    "Cancel requested. The run stops as soon as it starts.",
  "training.toast.nothing_to_cancel": "No run was going.",
  "training.toast.run_ended": "The run ended: {outcome}.",
  "training.last.heading": "Last run",
  "training.last.empty":
    "No run yet. Runs started here, with the Learn devices button or by the schedule appear here.",
  "training.last.candidates": "Candidates found",
  "training.last.note.failed": "The Home Assistant log has details.",
  "training.last.note.capped":
    "A token or cost limit stopped this run. Limits can be raised in the limits card below.",
  "training.last.note.cancelled":
    "You cancelled this run. Requests already sent are counted as an estimate.",
  "training.last.note.interrupted":
    "Home Assistant stopped or restarted during this run.",
  "training.history.heading": "Run history",
  "training.history.error": "The run history could not be loaded.",
  "training.history.note":
    "~ marks an estimate. Cost uses your own prices, in your own unit.",
  "training.col.started": "Started",
  "training.col.duration": "Duration",
  "training.col.trigger": "Trigger",
  "training.col.outcome": "Outcome",
  "training.col.candidates": "Candidates",
  "training.col.tokens": "Tokens",
  "training.col.cost": "Cost",
  "training.col.cost_aria": "Cost in your price unit",
  "training.when.title": "Started {start}, ended {end}",
  "training.when.title_open": "Started {start}",
  "training.tokens.title": "Input {in}, output {out}",
  "training.tokens.title_est": "Estimated. Input {in}, output {out}",
  "training.cost.title": "Cost in your price unit",
  "training.cost.title_est": "Estimated cost in your price unit",
  "training.cost.unset": "Set both prices to see the cost.",
  "training.trigger.schedule": "Scheduled",
  "training.trigger.button": "Button",
  "training.trigger.service": "Service",
  "training.trigger.panel": "Panel",
  "training.outcome.success": "Succeeded",
  "training.outcome.failed": "Failed",
  "training.outcome.capped": "Cap reached",
  "training.outcome.cancelled": "Cancelled",
  "training.outcome.interrupted": "Interrupted",
  "training.validation.heading": "Validation",
  "training.validation.lead":
    "Checks the learned devices against held-out days and your plug sessions. It sends nothing to the LLM.",
  "training.validation.none":
    "No validation report yet. Run validation to create one.",
  "training.validation.run": "Run validation",
  "training.validation.pending": "Starting…",
  "training.validation.open": "Open the full report",
  "training.validation.chip.failed": "Run failed",
  "training.validation.failed":
    "The last validation run failed ({code}). The report from {when} was kept.",
  "training.validation.failed_nokeep":
    "The last validation run failed ({code}). There is no earlier report.",
  "training.validation.read_error": "The validation report could not be loaded.",
  "training.toast.validation_done": "Validation finished.",
  "training.error.heading": "Training could not be loaded",
  "training.forbidden.body":
    "Only administrators can start or follow training runs.",

  // Phase 22 (Plan 22-04): the shared settings kit and the Learning options card
  // (SET-03, SET-06; D-08, D-11..D-14, D-16; UI-SPEC S70, S71, S76).
  "settings.heading": "Settings",
  "settings.error.heading": "Settings could not be loaded",
  "settings.discard": "Discard changes",
  "settings.save.pending": "Saving\u2026",
  "settings.stale":
    "Another session changed these settings, so nothing was saved. Your entries stay on screen until you reload this section.",
  "settings.stale.action": "Reload section",
  "settings.stale_key":
    "The API key field was cleared. Enter the key again after reloading.",
  "settings.refused.invalid_request":
    "These values could not be saved. Check the fields and try again.",
  "settings.refused.unknown":
    "Saving failed ({code}). Nothing was changed. Try again; if it keeps failing, check the Home Assistant log.",
  "settings.toast.options_saved": "Options saved.",
  "settings.options.heading": "Learning options",
  "settings.options.names": "Include device names in the prompt",
  "settings.options.names.desc":
    "Names and areas of metered plugs and your capture labels are sent to the endpoint to improve candidate labels.",
  "settings.options.guard": "Truncation guard",
  "settings.options.guard.desc":
    "Stops the run and notifies you if the endpoint reports implausibly few prompt tokens for the amount of data.",
  "settings.options.validate": "Validate after each learning run",
  "settings.options.validate.desc":
    "Runs the local validation on held-out days after every successful run. It sends nothing to the endpoint.",
  "settings.options.cta": "Save options",

  // Phase 22 (Plan 22-05): the Token and cost limits card and the shared field
  // rules (SET-03; D-10, D-13; UI-SPEC S71, S74).
  "settings.err.number": "Enter a number.",
  "settings.err.range": "Enter a value from {min} to {max}.",
  "settings.err.time": "Enter a valid time.",
  "settings.err.choice": "Choose one of the listed values.",
  "settings.range": "Allowed: {min} to {max}",
  "settings.refused.value_out_of_range": "Enter a value inside the allowed range.",
  "settings.refused.cost_limit_needs_prices":
    "A monthly cost limit needs both token prices. Set both prices or clear the limit.",
  "settings.refused.max_tokens_above_run_cap":
    "The per-call maximum cannot be higher than the output token cap per run. Lower the per-call maximum or raise the run cap.",
  "settings.toast.budget_saved": "Limits saved.",
  "settings.budget.heading": "Token and cost limits",
  "settings.budget.lead":
    "Limits apply to each learning run and to each calendar month. Reasoning models spend hidden tokens inside the per-call maximum; if a run fails with a cut-off answer, raise it.",
  "settings.budget.group.run": "Per call and per run",
  "settings.budget.group.month": "Per month",
  "settings.budget.group.price": "Prices and cost limit (optional)",
  "settings.budget.max_call": "Maximum completion tokens per call",
  "settings.budget.run_in": "Input token cap per run",
  "settings.budget.run_out": "Output token cap per run",
  "settings.budget.month_in": "Input token cap per month",
  "settings.budget.month_out": "Output token cap per month",
  "settings.budget.price_in": "Input token price per 1 million",
  "settings.budget.price_out": "Output token price per 1 million",
  "settings.budget.limit": "Monthly cost limit",
  "settings.budget.price.hint":
    "In your own price unit. Leave empty to leave the price unset.",
  "settings.budget.limit.hint":
    "Needs both prices. Leave empty for no cost limit.",
  "settings.budget.cta": "Save limits",

  // Phase 22 (Plan 22-05): the Schedule card (SET-03; D-10; UI-SPEC S75).
  "settings.schedule.heading": "Schedule",
  "settings.schedule.lead":
    "Starts a learning run by itself. The token and cost limits still apply.",
  "settings.schedule.mode": "Automatic learning",
  "settings.schedule.off": "Off",
  "settings.schedule.weekly": "Weekly",
  "settings.schedule.weekday": "Weekday",
  "settings.schedule.time": "Time",
  "settings.schedule.when_hint": "Used when the schedule is weekly.",
  "settings.schedule.tz_hint":
    "Used when the schedule is weekly, in the Home Assistant time zone ({tz}).",
  "settings.schedule.cta": "Save schedule",
  "settings.toast.schedule_saved": "Schedule saved.",

  // Phase 22 (Plan 22-06): the LLM endpoint card and its probe job (SET-01,
  // SET-02; D-09, D-10, D-15; UI-SPEC S72).
  "settings.llm.heading": "LLM endpoint",
  "settings.llm.lead":
    "Learning asks an endpoint that speaks the OpenAI API to propose devices. Day-to-day detection stays local. Saving runs a short test with a fixed prompt and sends no household data.",
  "settings.llm.row.endpoint": "Saved endpoint",
  "settings.llm.row.tested": "Last successful test",
  "settings.llm.none": "Not set up",
  "settings.llm.untested": "Not tested yet",
  "settings.llm.model_mismatch":
    "The endpoint answered as {model}, not as the model you set.",
  "settings.llm.base_url": "Base URL",
  "settings.llm.base_url.hint":
    "The address from your provider's documentation, without chat/completions at the end. If it names no version such as v1beta, /v1 is added. Leave empty to turn learning off.",
  "settings.llm.model": "Model",
  "settings.llm.model.hint": "The model id the endpoint expects.",
  "settings.llm.key": "API key",
  "settings.llm.key.set": "Key set",
  "settings.llm.key.not_set": "No key set",
  "settings.llm.key.hint":
    "Stored as a secret and never shown again. Leave the field empty to keep the stored key.",
  "settings.llm.clear_key": "Remove the stored API key",
  "settings.llm.clear_key.hint": "A key typed above is still used.",
  "settings.llm.cta": "Save and test",
  "settings.llm.pending": "Testing\u2026",
  "settings.llm.testing":
    "Testing the endpoint. This can take a few minutes.",
  "settings.toast.llm_saved": "Endpoint saved and tested.",

  // Phase 22 (Plan 22-06, Task 2): the remove-endpoint state and the typed
  // failures (D-15, D-25; UI-SPEC S72).
  "settings.llm.cta_remove": "Remove endpoint",
  "settings.llm.pending_remove": "Removing\u2026",
  "settings.llm.remove_notice":
    "Saving with an empty address removes the endpoint, the model and the stored API key, and with them the consent given for this endpoint.",
  "settings.llm.retype_key":
    "The API key field was cleared for safety. Enter the key again before testing again.",
  "settings.toast.llm_removed": "Endpoint removed.",
  "settings.refused.invalid_url":
    "Enter an http or https address without user name, password, query or fragment.",
  "settings.refused.model_required": "Enter the model id.",
  "settings.refused.invalid_auth":
    "The endpoint rejected the API key. Nothing was saved. Enter a valid key and test again.",
  "settings.refused.cannot_connect":
    "The endpoint could not be reached. Nothing was saved. Check the address and that the endpoint is running, then try again.",
  "settings.refused.model_unusable":
    "The model did not return valid structured output with any supported method. Nothing was saved. Check the model id or choose a model that supports structured output, then test again.",
  "settings.refused.already_running":
    "A test of these endpoint settings is already running. Wait for it to finish, then try again.",
  "settings.llm.job_conflict":
    "The endpoint settings were changed elsewhere while the test ran, so nothing was saved. Your entries stay on screen until you reload this section.",
  "settings.llm.consent_again_origin":
    "A different scheme, host or port asks for your consent again before the next learning run.",

  // Phase 22 (Plan 22-08): the consent block, the two consent-coupled notices
  // and the retargeted no_consent action (SET-06; D-01, D-16; UI-SPEC S73, S81).
  "settings.toast.consent_granted": "Consent granted.",
  "settings.options.consent_again":
    "Saving this asks for your consent again before the next learning run.",
  "settings.consent.heading": "Consent to send data",
  "settings.consent.none":
    "Set up and test an endpoint first. Consent is asked for the endpoint you save.",
  "settings.consent.chip.needed": "Not granted",
  "settings.consent.chip.granted": "Granted",
  "settings.consent.lead":
    "Learning sends summaries of your household power data to this endpoint:",
  "settings.consent.granted":
    "Consent is granted for this endpoint and this device-names setting.",
  "settings.consent.row.endpoint": "Endpoint",
  "settings.consent.row.location": "Location",
  "settings.consent.local": "Local network",
  "settings.consent.remote": "Remote",
  "settings.consent.row.transport": "Transport",
  "settings.consent.https": "https",
  "settings.consent.http": "http, unencrypted",
  "settings.consent.row.model": "Model",
  "settings.consent.row.names": "Device names",
  "settings.consent.names_in": "Included",
  "settings.consent.names_out": "Not included",
  "settings.consent.row.size": "First request",
  "settings.consent.size":
    "About {bytes} bytes, up to about {tokens} tokens (estimate)",
  "settings.consent.sent.1":
    "Statistics per group of similar power steps: step size, duration, hour-of-day and weekday counts, energy share.",
  "settings.consent.sent.2":
    "Reference sessions of devices that already have their own power meter.",
  "settings.consent.sent.3":
    "For each capture you made: step size, duration, energy, hour of day and weekday. Your capture label only when device names are included.",
  "settings.consent.sent.4":
    "In refinement rounds: how well each proposed device explained the training period.",
  "settings.consent.not_sent":
    "No raw readings, no timestamps, no entity ids.",
  "settings.consent.masked":
    "A learning run may include a masked validation pass: the same kind of summaries, used only to measure accuracy on this installation.",
  "settings.consent.provider":
    "The provider may keep requests according to its own terms.",
  "settings.consent.ask_again":
    "Changing the endpoint scheme, host or port, or the device-names setting, asks again.",
  "settings.consent.grant": "Grant consent",
  "settings.consent.pending": "Granting\u2026",
  "settings.consent.dirty_reason":
    "Save or discard your changes to the endpoint first, so the consent matches the saved endpoint.",
  "settings.consent.refused.endpoint_changed":
    "The endpoint or the device-names setting changed. The details above are updated; check them and grant again.",
  // `endpoint_changed` is a closed settings code (panel_api.SETTINGS_CODES and
  // lib/api.ts KNOWN_SETTINGS_CODES), so `settingsRefusalView` maps it to
  // `settings.refused.<code>`; the entry below closes that mapping (IN-01).
  "settings.refused.endpoint_changed":
    "The endpoint or the device-names setting changed. The details above are updated; check them and grant again.",

  // Phase 22 (Plan 22-09): the Phase power card and the shared choice list
  // (SET-04; D-10, D-24; UI-SPEC S77).
  "settings.choices.truncated":
    "The list is cut off; not every sensor is shown. To use another one, choose Other sensor and enter its entity ID.",
  "settings.choices.other": "Other sensor (enter its entity ID)",
  "settings.choices.entity_id": "Entity ID",
  "settings.choices.entity_id.hint":
    "The entity ID of a power sensor that is not in the list.",
  "settings.err.entity_id": "Enter an entity ID.",
  "settings.refused.not_power_sensor":
    "This is not a power sensor. Enter the entity ID of a sensor with the device class power, or choose one from the list.",
  "settings.refused.duplicate_phase":
    "The same sensor is mapped to more than one phase. Choose a different sensor for each phase, or set the extra ones to Not mapped.",
  "settings.refused.phase_self_reference":
    "PowerGuesser's own sensors cannot be used as phase power. Choose a sensor that measures a grid phase instead.",
  "settings.refused.phase_is_source":
    "This sensor is already an Energy dashboard source or metered device. Choose a sensor that measures a single grid phase instead.",
  "settings.phases.heading": "Phase power",
  "settings.phases.lead":
    "If your meter reports active power for single grid phases, map one to three of them to record per-phase data. Total power stays the basis for gross and remainder power either way.",
  "settings.phases.l1": "Phase L1 power",
  "settings.phases.l2": "Phase L2 power",
  "settings.phases.l3": "Phase L3 power",
  "settings.phases.none": "Not mapped",
  "settings.phases.not_in_list": "{id} (not in the list)",
  "settings.phases.list_hint": "Only power sensors are listed.",
  "settings.phases.grid_sensors":
    "Power sensors on your grid meter's device: {sensors}",
  "settings.phases.grid_sensors_none":
    "Power sensors on your grid meter's device: none found",
  "settings.phases.invert": "Invert phase sign",
  "settings.phases.invert.desc":
    "Turn on when the phase sensors report the opposite sign of grid power.",
  "settings.phases.check.title": "Phase check",
  "settings.phases.check.ok":
    "The mapped phases add up to {phase} W; grid power reads {grid} W.",
  "settings.phases.check.inverted":
    "The mapped phases add up to {phase} W while grid power reads {grid} W. This looks like the opposite sign; consider turning on Invert phase sign.",
  "settings.phases.check.mismatch":
    "The mapped phases add up to {phase} W while grid power reads {grid} W. A mismatch is expected right after a load change or when only some phases are mapped. You can save either way.",
  "settings.phases.check.skipped":
    "No comparison yet. It needs at least one mapped phase and a current grid reading.",
  "settings.phases.check.checking": "Checking\u2026",
  "settings.phases.check.error":
    "The check could not be run ({code}). You can still save.",
  "settings.phases.check.again": "Check again",
  "settings.phases.clear_notice":
    "Saving with no phase mapped removes the phase mapping and the invert setting.",
  "settings.phases.cta": "Save phases",
  "settings.toast.phases_saved": "Phase mapping saved.",

  // Phase 22 (Plan 22-10): the Plug sessions card (SET-05; D-10, D-23, D-24; UI-SPEC S78).
  "settings.sessions.heading": "Plug sessions",
  "settings.sessions.lead":
    "A plug session uses the power sensor of a smart plug as a reference measurement for one candidate or device.",
  "settings.sessions.active.heading": "Running sessions",
  "settings.sessions.active.empty": "No session is running.",
  "settings.sessions.started": "Started {when}",
  "settings.sessions.ends": "Planned end {when}",
  "settings.sessions.target_gone": "A target that no longer exists",
  "settings.sessions.start.heading": "Start a session",
  "settings.sessions.plug": "Plug power sensor",
  "settings.sessions.target": "Measured for",
  "settings.sessions.group.candidates": "Candidates",
  "settings.sessions.group.devices": "Confirmed devices",
  "settings.sessions.pick": "Choose\u2026",
  "settings.sessions.end_at": "Planned end (optional)",
  "settings.sessions.end.hint":
    "Date and time in the Home Assistant time zone ({tz}). Leave empty to end the session by hand.",
  "settings.sessions.cta": "Start session",
  "settings.sessions.cta.pending": "Starting\u2026",
  "settings.sessions.reason_pick": "Choose a plug sensor and a target first.",
  "settings.toast.session_started": "Session started.",
  "settings.refused.plug_self_reference":
    "PowerGuesser's own sensors cannot be used as a plug. Choose the power sensor of a smart plug instead.",
  "settings.refused.plug_is_source":
    "This sensor is already an Energy dashboard source or metered device, so it would be subtracted twice. Choose the power sensor of a different plug.",
  "settings.refused.plug_in_session":
    "This plug is already used by a running session. End that session first.",
  "settings.refused.target_gone": "That no longer targets anything. Choose again.",
  "settings.refused.end_date_past":
    "The planned end must be in the future. Choose a later date and time, or leave it empty.",
  "settings.sessions.end": "End session",
  "settings.sessions.end.pending": "Ending\u2026",
  "settings.sessions.end_aria": "End the session for {target}",
  "settings.sessions.history.heading": "Earlier sessions",
  "settings.sessions.history.empty": "No earlier sessions.",
  "settings.sessions.range": "{start} to {end}",
  "settings.sessions.truncated": "Only the most recent sessions are shown.",
  "settings.sessions.reason.user": "Ended by you",
  "settings.sessions.reason.end_date": "Planned end reached",
  "settings.sessions.reason.plug_metered": "Plug became a power source",
  "settings.sessions.reason.other": "Ended",
  "settings.sessions.end_gone":
    "This session had already ended, so the list was reloaded.",
  "settings.toast.session_ended": "Session ended.",
} as const;

export type StringKey = keyof typeof en;
