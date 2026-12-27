// The German panel string table (UI-SPEC Copywriting Contract, D-07).
//
// Typed `Record<StringKey, string>`: tsc fails if a key is missing or extra, so
// the two tables stay in step. Typographic quotes are U+201E/U+201C
// („…“); the ellipsis is U+2026; rhythm.tod_range uses an en dash U+2013.
// German reads naturally and avoids du/Sie (infinitives, impersonal phrasing).
import type { StringKey } from "./en.ts";

export const de: Record<StringKey, string> = {
  "app.title": "PowerGuesser",

  "nav.menu": "Seitenleiste öffnen",
  "nav.back": "Zurück zu den Kandidaten",
  "nav.refresh": "Kandidaten aktualisieren",

  "common.na": "n. v.",
  "common.loading": "Wird geladen",

  "list.heading_count": "Kandidaten ({n})",
  "list.note":
    "Sortiert nach dem Anteil der unerklärten Energie, den sie erklären. Die Werte sind lokale Konsistenzprüfungen, keine gemessene Genauigkeit.",
  "list.truncated": "{shown} von {total} Kandidaten angezeigt.",

  "candidate.unnamed": "Unbenannter Kandidat",
  "row.share": "{pct} % der Restenergie",
  "row.examples.one": "1 erfasstes Beispiel",
  "row.examples.other": "{n} erfasste Beispiele",
  "row.runs.one": "1 Lauf",
  "row.runs.other": "{n} Läufe",

  "chip.preview": "Vorschau",
  "chip.capture": "Aus Erfassungen",
  "chip.overlaps": "Überschneidet sich mit {device}",
  "chip.overlaps_unknown": "Überschneidet sich mit einem bestätigten Gerät",
  "chip.resembles": "Ähnelt {device}",
  "chip.resembles_unknown": "Ähnelt einem bestätigten Gerät",
  "chip.resembles_overlaps": "Ähnelt {device} und überschneidet sich damit",
  "chip.resembles_overlaps_unknown":
    "Ähnelt einem bestätigten Gerät und überschneidet sich damit",
  "chip.similar_dismissed": "Ähnlich zu einem verworfenen Kandidaten",
  "chip.merged": "{n} zusammengeführt",
  "chip.plug_session": "Steckdosen-Sitzung aktiv",

  "resembles.col_this": "Dieser Kandidat",
  "resembles.col_device_unknown": "Bestätigtes Gerät",
  "resembles.table_label":
    "Typischer Sprung und typische Dauer dieses Kandidaten und von {device}",
  "resembles.device_generic": "einem bestätigten Gerät",
  "resembles.compare": "Mit {device} vergleichen",
  "resembles.compare_unknown": "Mit dem bestätigten Gerät vergleichen",
  "resembles.merge": "In {device} zusammenführen…",
  "resembles.merge_unknown": "In das bestätigte Gerät zusammenführen…",
  "resembles.note": "Zusammengeführt wird nur nach ausdrücklicher Bestätigung.",

  "detail.empty": "Kandidaten auswählen, um die Belege zu sehen.",
  "detail.share_validated":
    "Erklärt {train} % der Restenergie (Training {train} %, Validierung {val} %)",
  "detail.share_preview": "Erklärt {train} % der Restenergie",
  "detail.examples.one": "Basiert auf 1 erfasstem Beispiel",
  "detail.examples.other": "Basiert auf {n} erfassten Beispielen",
  "detail.preview_note":
    "Vorschau, noch nicht validiert: basiert auf weniger als 21 Tagen Daten. Die Schätzungen sind vorläufig.",

  "action.confirm": "Als Gerät bestätigen",
  "action.rename": "Kandidat umbenennen",
  "action.merge": "Kandidaten zusammenführen…",
  "action.dismiss": "Kandidat verwerfen",

  "evidence.heading": "Belege",
  "evidence.caveat": "Heuristiken, keine Genauigkeit",
  "evidence.pending":
    "Die Belege werden im Hintergrund berechnet. In einigen Minuten erneut prüfen.",
  "evidence.pending_action": "Erneut prüfen",
  "evidence.failed":
    "Belege nicht verfügbar, neuer Versuch beim nächsten Lernlauf.",
  "evidence.recomputing":
    "Verworfene Läufe sind aus Läufen, Zählungen und Heatmap bereits ausgeschlossen. Die gespeicherten Werte werden nach einem Verwerfen oder Wiederherstellen im Hintergrund aktualisiert; einige Werte ändern sich erst danach.",

  "ov.runs": "Läufe",
  "ov.captured": "Erfasst",
  "ov.first": "Erster Lauf",
  "ov.last": "Letzter Lauf",
  "ov.observed": "Beobachtete Tage",
  "ov.observed_value": "{observed} von {days}",
  "ov.tz": "Zeitzone",

  "runs.heading": "Letzte Läufe, neueste zuerst",
  "runs.none": "Noch keine Läufe",
  "runs.col.when": "Zeitpunkt",
  "runs.col.duration": "Dauer",
  "runs.col.step": "Sprung",
  "runs.col.energy": "Energie",
  "runs.col.source": "Quelle",
  "runs.source.detected": "Erkannt",
  "runs.source.captured": "Erfasst",
  "runs.source.captured_unmatched": "Erfasst, von der Erkennung nicht gefunden",
  "runs.more": "…und {n} weitere",
  "runs.show_all": "Alle {n} anzeigen",
  "runs.show_less": "Weniger anzeigen",
  "runs.col.action": "Aktion",
  "runs.all_dismissed":
    "Alle Läufe sind verworfen. Unter „Verworfen“ wiederherstellen, um sie wieder zu verwenden.",

  "rhythm.heading": "Rhythmus",
  "rhythm.too_few": "Noch zu wenige Läufe ({n} von {min} nötig)",
  "rhythm.freq": "Häufigkeit",
  "rhythm.freq_value": "etwa {perDay} pro Tag ({perWeek} pro Woche)",
  "rhythm.tod": "Tageszeit",
  "rhythm.tod_range": "meist {from}–{to}",
  "rhythm.tod_none": "keine feste Tageszeit",
  "rhythm.weekdays": "Wochentage",
  "rhythm.weekdays_top": "meist {days}",
  "rhythm.weekdays_flat": "über die Woche verteilt",
  "rhythm.gap": "Typischer Abstand",
  "rhythm.basis": "Aus {n} Läufen über {d} beobachtete Tage",

  "profile.heading": "Profil",
  "profile.step": "Typischer Sprung",
  "profile.duration": "Typische Dauer",
  "profile.per_run": "Energie pro Lauf",
  "profile.per_day": "Energie pro Tag",
  "profile.phase": "Phase",

  "hints.heading": "Hinweise (Heuristik)",
  "hints.none": "Keine ausgelöst",
  "hint.few_runs": "Wenige Läufe ({n})",
  "hint.wide_step_spread": "Sprunghöhe schwankt stark",
  "hint.short_coverage": "Kurze Abdeckung ({d} beobachtete Tage)",
  "hint.unknown": "Weiterer Hinweis ({code})",

  "confirm.title": "Gerät bestätigen",
  "confirm.body":
    "Beim Bestätigen entsteht ein Gerät mit Leistungs- und Energiesensoren, die PowerGuesser lokal schätzt.",
  "confirm.field": "Gerätename",
  "confirm.warn_preview":
    "Nicht validiert: Dieser Kandidat basiert auf weniger als 21 Tagen Daten. Seine Schätzungen sind vorläufig.",
  "confirm.warn_gate":
    "Vorschau aus Erfassungen: {runs}; zum Bestätigen sind mindestens {required} nötig, oder „Trotzdem bestätigen\u201C ankreuzen.",
  "runs_captured.one": "1 erfasster Lauf",
  "runs_captured.other": "{n} erfasste Läufe",
  "confirm.anyway": "Trotzdem bestätigen",
  "confirm.cta": "Gerät bestätigen",
  "confirm.cancel": "Bestätigung abbrechen",
  "confirm.pending": "Wird bestätigt…",

  "rename.title": "Kandidat umbenennen",
  "rename.field": "Name",
  "rename.first_seen": "Zuerst erkannt als: {label}",
  "rename.cta": "Name speichern",
  "rename.cancel": "Umbenennen abbrechen",
  "rename.pending": "Name wird gespeichert…",
  "name.invalid":
    "Einen Namen mit 1 bis 64 Zeichen ohne Steuerzeichen eingeben.",

  "merge.title": "In {name} zusammenführen",
  "merge.body":
    "Die ausgewählten Kandidaten werden in diesen zusammengeführt. Sie erscheinen nicht mehr in der Liste, und spätere Lernläufe ordnen sie diesem Kandidaten zu. Die gezeigten Anteile und Werte aktualisieren sich beim nächsten Lernlauf.",
  "merge.field": "Kandidaten, die hier hinein zusammengeführt werden",
  "merge.none_selected": "Mindestens einen Kandidaten auswählen.",
  "merge.cta": "Kandidaten zusammenführen",
  "merge.cancel": "Zusammenführen abbrechen",
  "merge.pending": "Wird zusammengeführt…",

  "dismiss.title": "{name} verwerfen?",
  "dismiss.body":
    "Er verschwindet aus dieser Liste und kann hier nicht wiederhergestellt werden.",
  "dismiss.cta": "Kandidat verwerfen",
  "dismiss.cancel": "Kandidat behalten",
  "dismiss.pending": "Wird verworfen…",

  "occ.dismiss": "Lauf verwerfen",
  "occ.dismiss_aria": "Lauf vom {when} verwerfen",
  "occ.dismiss_pending": "Wird verworfen…",
  "occ.undo": "Rückgängig",
  "occ.restore": "Lauf wiederherstellen",
  "occ.restore_aria": "Lauf vom {when} wiederherstellen",
  "occ.restore_pending": "Wird wiederhergestellt…",
  "occ.section": "Verworfen ({n})",
  "occ.list_label": "Verworfene Läufe ({n})",
  "occ.global_note":
    "Verworfene Läufe werden für alle Kandidaten und Geräte von Lernen, Neuanpassungen und LLM-Beispielen ausgeschlossen, nicht nur für diesen. Sie bleiben im Puffer, und Validierungswerte ändern sich nicht.",
  "occ.from_here": "Hier verworfen",
  "occ.from_other": "Verworfen bei {name}",
  "occ.from_gone": "Verworfen bei einem Kandidaten oder Gerät, das es nicht mehr gibt",
  "occ.below_min.one":
    "Zu wenige Läufe bleiben nach diesem Verwerfen: 1, weniger als die {min} für verlässliche Ergebnisse. Läufe wiederherstellen oder auf weitere warten.",
  "occ.below_min.other":
    "Zu wenige Läufe bleiben nach diesem Verwerfen: {n}, weniger als die {min} für verlässliche Ergebnisse. Läufe wiederherstellen oder auf weitere warten.",

  "occcfm.title": "Die mit Steckdose beschriftete Erfassung vom {when} verwerfen?",
  "occcfm.body":
    "Dieser Lauf ist eine mit einer Steckdose beschriftete Erfassung und damit gemessene Referenz. Verwerfen schließt ihn für alle Kandidaten und Geräte von Lernen, Neuanpassungen und LLM-Beispielen aus. Er bleibt im Puffer, Validierungswerte ändern sich nicht, und unter „Verworfen“ lässt er sich wiederherstellen.",
  "occcfm.cta": "Lauf verwerfen",
  "occcfm.cancel": "Lauf behalten",

  "toast.confirmed": "„{name}\u201C als Gerät bestätigt.",
  "toast.renamed": "Umbenannt in „{name}\u201C.",
  "toast.merged": "Kandidaten in „{name}\u201C zusammengeführt.",
  "toast.dismissed": "„{name}\u201C verworfen.",

  "banner.reload_required":
    "PowerGuesser wurde aktualisiert. Die Seite neu laden, um die neue Version zu verwenden.",
  "banner.reload_action": "Seite neu laden",
  "banner.offline":
    "Verbindung zu Home Assistant unterbrochen. Aktionen sind bis zur Wiederherstellung nicht verfügbar.",
  "banner.conflict":
    "Dieser Kandidat hat sich geändert oder ist nicht mehr verfügbar, weil ein Lernlauf ihn ersetzt hat. Liste neu laden und erneut versuchen.",
  "banner.conflict_action": "Liste neu laden",

  "error.generic": "Die Aktion ist fehlgeschlagen. Erneut versuchen. ({code})",
  "error.not_loaded":
    "PowerGuesser läuft nicht. Die Integration neu laden und erneut versuchen.",
  "error.load_heading": "Kandidaten konnten nicht geladen werden",
  "error.load_body":
    "Prüfen, ob PowerGuesser geladen und die Verbindung zu Home Assistant aktiv ist, dann erneut versuchen.",
  "error.retry": "Erneut versuchen",

  "empty.heading": "Noch keine Kandidaten zur Prüfung",
  "empty.body":
    "Zuerst einen Lernlauf starten. Kandidaten erscheinen hier, sobald ein Lernlauf wiederkehrende Lasten gefunden hat.",

  "orphans.one":
    "1 erfasster Lauf hat kein Ziel mehr. Mit den PowerGuesser-Erfassungsaktionen neu zuordnen oder löschen.",
  "orphans.other":
    "{n} erfasste Läufe haben kein Ziel mehr. Mit den PowerGuesser-Erfassungsaktionen neu zuordnen oder löschen.",

  "forbidden.heading": "Administratorzugriff erforderlich",
  "forbidden.body":
    "Nur Administratoren können PowerGuesser-Kandidaten prüfen.",

  "chart.unit": "W",
  "chart.gap_legend": "Keine Daten",

  "traces.heading": "Leistungsverläufe",
  "traces.intro":
    "Rohe Leistung rund um jeden Lauf, beginnend beim Einschaltsprung, um zu beurteilen, ob die Läufe einander ähneln.",
  "traces.load": "Leistungsverläufe laden",
  "traces.hide": "Leistungsverläufe ausblenden",
  "traces.need_evidence": "Verfügbar, sobald die Belege bereit sind.",
  "traces.view_multiples": "Einzelverläufe",
  "traces.view_overlay": "Überlagerung",
  "traces.shown": "{shown} von {total} gespeicherten Läufen angezeigt, neueste zuerst.",
  "traces.all.one": "Der einzige gespeicherte Lauf wird angezeigt.",
  "traces.all.other": "Alle {n} gespeicherten Läufe werden angezeigt.",
  "traces.more.one": "1 weiteren laden",
  "traces.more.other": "{n} weitere laden",
  "traces.loading_more": "Wird geladen\u2026",
  "traces.scale":
    "Gleicher Maßstab in jedem Feld: 0 bis {x} seit dem Einschalten, 0 bis {y} W.",
  "traces.axis_x": "Zeit seit dem Einschalten",
  "traces.none":
    "Noch keine Läufe zum Anzeigen. Neue Läufe erscheinen hier, sobald PowerGuesser dieses Muster erneut erkennt.",
  "traces.aged_tile": "Leistungsdaten sind aus dem Puffer gealtert",
  "traces.aged_all":
    "Für keinen dieser Läufe sind noch Leistungsdaten im 90-Tage-Puffer vorhanden.",
  "traces.gaps": "Datenlücke",
  "traces.error": "Die Leistungsverläufe konnten nicht geladen werden.",
  "traces.tile_label": "Lauf {when}: {duration}, {step}, Spitze {peak}",
  "traces.overlay_label": "{n} Läufe überlagert, Spitze bis {peak}",
  "traces.overlay_dismiss_hint":
    "Zum Verwerfen eines Laufs „Einzelverläufe“ oder „Letzte Läufe“ verwenden.",
  "traces.dismissed_note.one":
    "1 verworfener Lauf ist hier ausgeblendet. Siehe „Verworfen“ unter „Letzte Läufe“.",
  "traces.dismissed_note.other":
    "{n} verworfene Läufe sind hier ausgeblendet. Siehe „Verworfen“ unter „Letzte Läufe“.",
  "traces.all_dismissed": "Alle gespeicherten Läufe sind verworfen.",
  "traces.no_loaded_runs":
    "Es sind keine geladenen Läufe mehr übrig; die übrigen sind verworfen. Erneut laden, um die aktuellen Läufe zu lesen.",

  "heat.heading": "Wochentag und Uhrzeit",
  "heat.caption.one":
    "1 erkannter Lauf nach Wochentag und Startstunde ({tz}). Erfasste Läufe, die die Erkennung verpasst hat, werden nicht mitgezählt.",
  "heat.caption.other":
    "{n} erkannte Läufe nach Wochentag und Startstunde ({tz}). Erfasste Läufe, die die Erkennung verpasst hat, werden nicht mitgezählt.",
  "heat.table_label": "Erkannte Läufe nach Wochentag und Startstunde",
  "heat.corner": "Wochentag und Uhrzeit",
  "heat.cell.one": "{day} {from}\u2013{to}: 1 Lauf",
  "heat.cell.other": "{day} {from}\u2013{to}: {n} Läufe",
  "heat.legend": "Läufe in dieser Stunde",
  "heat.none":
    "Noch keine erkannten Läufe, daher gibt es nichts darzustellen. Die Heatmap füllt sich, sobald PowerGuesser Läufe erkennt.",
  "heat.unavailable":
    "Die Heatmap ist erst verfügbar, wenn die Belege neu berechnet wurden.",

  "tab.label": "Bereiche",
  "tab.review": "Prüfung",
  "tab.capture": "Erfassung",
  "tab.devices": "Geräte",
  "tab.share": "Teilen",
  "tab.training": "Training",
  "nav.refresh_tab": "Ansicht aktualisieren",
  "nav.back_devices": "Zurück zu den Geräten",
  "nav.back_compare": "Zurück zu {name}",
  "group.candidates": "Kandidaten",
  "group.devices": "Geräte",
  "kind.switched": "Schaltend",
  "kind.program": "Programm",
  "compare.kind_candidate": "Kandidat",
  "compare.kind_device": "Gerät",

  "action.compare": "Vergleichen mit…",
  "compare.title": "{name} vergleichen mit…",
  "compare.body": "Einen Kandidaten oder ein bestätigtes Gerät auswählen.",
  "compare.cta": "Vergleich anzeigen",
  "compare.cancel": "Vergleich abbrechen",
  "compare.none_selected": "Ein Element zum Vergleichen auswählen.",
  "compare.empty":
    "Noch nichts zum Vergleichen vorhanden. Auf der Registerkarte Erfassung ein neues Gerät erfassen oder warten, bis PowerGuesser weitere Kandidaten findet.",
  "compare.heading": "Vergleich",
  "compare.change": "Vergleich ändern…",
  "compare.close": "Vergleich schließen",
  "compare.trace_heading": "Median-Leistungsverlauf",
  "compare.legend.one": "{side}: {name}, 1 Lauf",
  "compare.legend.other": "{side}: {name}, Median aus {n} Läufen",
  "compare.band_note":
    "Band: 10. bis 90. Perzentil der Läufe (flächig für A, schraffiert für B).",
  "compare.no_band": "Zu wenige Läufe für ein Band.",
  "compare.no_trace": "Kein Verlauf verfügbar.",
  "compare.aligned": "Am Einschaltsprung ausgerichtet.",
  "compare.chart_label":
    "Median-Verläufe von {a} und {b}, am Einschaltsprung ausgerichtet",
  "compare.diff_heading": "Unterschiede",
  "compare.diff_note": "Unterschied ist B minus A.",
  "compare.col_metric": "Messgröße",
  "compare.col_diff": "Unterschied",
  "compare.runs_per_day": "Läufe pro Tag",
  "compare.pattern_heading": "Muster",
  "compare.not_comparable": "nicht vergleichbar",
  "compare.step_note":
    "Der Sprung eines schaltenden Geräts ist sein Einschaltsprung, der eines Programms sein Plateau; beide sind nicht vergleichbar.",
  "compare.state_none": "Für {name} liegen noch keine Belege vor.",
  "compare.state_pending": "Die Belege für {name} werden noch berechnet.",
  "compare.state_failed": "Die Belege für {name} sind nicht verfügbar.",
  "compare.error": "Der Vergleich konnte nicht geladen werden.",

  "cap.heading": "Erfassung",
  "cap.target.heading": "Erfassungsziel",
  "cap.target.field": "Erfassen für",
  "cap.target.choose": "Ziel auswählen",
  "cap.target.new": "Neues Gerät…",
  "cap.target.hint":
    "Das Ziel vor Vorschau oder Start auswählen, damit es nicht als sein eigener Zwilling gemeldet wird.",
  "cap.live.heading": "Live-Erfassung",
  "cap.live.idle":
    "Das Gerät einschalten, „Erfassung starten“ betätigen und nach dem Ausschalten „Erfassung beenden“ betätigen.",
  "cap.start": "Erfassung starten",
  "cap.start_pending": "Wird gestartet…",
  "cap.stop": "Erfassung beenden",
  "cap.stop_pending": "Wird beendet…",
  "cap.cancel": "Erfassung abbrechen",
  "cap.live.recording":
    "Aufnahme seit {time}. Nach dem Ausschalten des Geräts „Erfassung beenden“ betätigen. Sie endet nach {min} Min. von selbst.",
  "cap.live.target_for": "Erfassung für {name}.",
  "cap.live.settling": "Beendet. Das Abwarten des Ergebnisses dauert 1 bis 3 Minuten.",
  "cap.live.state.recording": "Aufnahme läuft",
  "cap.live.state.resolving": "Wird abgewartet",
  "cap.live.state.done": "Abgeschlossen",
  "cap.live.state.failed": "Fehlgeschlagen",
  "cap.live.state.cancelled": "Abgebrochen",
  "cap.live.state.interrupted": "Unterbrochen",
  "cap.live.failed.no_off_edge":
    "Es wurde kein Ausschalten gefunden. Möglicherweise lief das Gerät noch, als die Erfassung endete.",
  "cap.live.failed.no_edge_pair":
    "Es wurde kein Paar aus Ein- und Ausschalten gefunden.",
  "cap.live.failed.timeout":
    "Die Erfassung ist abgelaufen und wurde automatisch beendet.",
  "cap.live.failed.restart": "Home Assistant wurde während der Erfassung neu gestartet.",
  "cap.live.failed.metered_or_flat":
    "Der Lauf ist bereits durch ein gemessenes Gerät abgedeckt und hinterlässt keinen Schritt in der unerklärten Leistung.",
  "cap.live.failed.generic": "Die Erfassung wurde nicht abgeschlossen ({code}).",
  "cap.live.busy_elsewhere":
    "Es ist bereits eine Erfassung offen. Vor einer neuen Erfassung beenden oder abbrechen.",
  "cap.live.none":
    "Noch keine Erfassung. Eine Live-Erfassung starten, dann erscheint hier das abgeschlossene Ergebnis.",
  "cap.err.invalid_window": "Das Ende muss nach dem Beginn liegen.",
  "cap.err.future_end": "Das Ende liegt in der Zukunft.",
  "cap.err.window_too_long": "Das Fenster ist länger als {max_hours} Stunden.",
  "cap.err.too_short_for_rate":
    "Das Fenster ist kürzer als {min_seconds} Sekunden und für diesen Zähler zu kurz.",
  "cap.err.interval_too_coarse":
    "Das Messintervall dieses Zählers ist zu grob, um Sprünge zu erkennen.",
  "cap.err.outside_buffer":
    "Das Fenster liegt außerhalb der gespeicherten Leistungsdaten.",
  "cap.err.across_gap": "Das Fenster oder die 2 Minuten davor und danach enthalten fehlende Leistungsdaten.",
  "cap.err.ambiguous_local_time":
    "Diese Ortszeit kommt wegen einer Zeitumstellung zweimal vor. Eine Zeit außerhalb der doppelten Stunde wählen.",
  "cap.err.nonexistent_local_time":
    "Diese Ortszeit gibt es wegen einer Zeitumstellung nicht.",
  "cap.err.name": "Einen Gerätenamen für das neue Gerät eingeben.",
  "cap.err.target": "Das Ziel existiert nicht mehr. Ein anderes auswählen.",
  "cap.err.store_full":
    "Der Erfassungsspeicher ist voll mit Lernerfassungen. Zuerst eine löschen.",

  "chart.empty":
    "Keine Leistungsdaten in diesem Zeitraum. Einen anderen Zeitraum wählen oder mit „Früher“ und „Später“ blättern.",
  "chart.residual_name": "Unerklärte Leistung",
  "chart.residual_summary": "Unerklärte Leistung, {from} bis {to}: {min} bis {max} W.",
  "chart.residual_gaps.one": "1 Datenlücke.",
  "chart.residual_gaps.other": "{n} Datenlücken.",
  "chart.error": "Die Leistungsdaten konnten nicht geladen werden.",
  "chart.loaded_at": "Geladen um {time}",
  "chart.stale_buffer":
    "Der neueste Messwert stammt von {when}. PowerGuesser erhält derzeit möglicherweise keine Leistungsdaten.",

  "win.heading": "Vergangenes Fenster auswählen",
  "win.intro":
    "Den Zeitraum markieren, in dem das Gerät lief. PowerGuesser rastet auf die echten Ein- und Ausschaltsprünge ein.",
  "win.range_label": "Zeitraum",
  "win.earlier": "Früher",
  "win.later": "Später",
  "win.buffer_start": "Die gespeicherten Leistungsdaten beginnen {when}.",
  "win.loading_range": "{range} wird geladen\u2026",
  "win.arm": "Fenster auswählen",
  "win.disarm": "Auswahl beenden",
  "win.armed_hint": "Über das Diagramm ziehen, um das Fenster zu markieren.",
  "win.zoom_hint":
    "Einen Punkt im Diagramm auswählen, um auf 6 Stunden zu zoomen, dann das Fenster markieren.",
  "win.start": "Fensterbeginn",
  "win.end": "Fensterende",
  "win.tz": "Zeiten in {tz}.",
  "win.span": "Ausgewählt: {duration}",
  "win.status_none": "Kein Fenster ausgewählt.",
  "win.status_set":
    "Fenster ausgewählt: {from} bis {to}, {duration}. Griffe oder Zeiten anpassen, dann die Vorschau ansehen.",
  "win.too_short_drag": "Die Auswahl war zu kurz. Einen längeren Bereich ziehen.",
  "win.handle_start": "Griff für den Fensterbeginn",
  "win.handle_end": "Griff für das Fensterende",
  "win.clear": "Auswahl löschen",
  "win.preview": "Eingerastetes Fenster ansehen",
  "win.preview_pending": "Vorschau wird erstellt\u2026",
  "win.stale":
    "Das Fenster hat sich seit der Vorschau geändert. Vor dem Erstellen die Vorschau erneut ansehen.",
  "win.legend_draft": "Ausgewähltes Fenster",

  "result.heading_preview": "Vorschau des eingerasteten Fensters",
  "result.heading_settled": "Letzte Erfassung",
  "result.nothing_saved": "Es wird nichts gespeichert, bevor die Erfassung erstellt wird.",
  "result.stale_chip": "Veraltet",
  "result.resnap_chip": "Einrastung geändert",
  "result.resnap":
    "Das eingerastete Fenster hat sich während der Prüfung geändert. Das neue Ergebnis prüfen, dann erneut erstellen.",
  "result.verdict.clean": "Sauber",
  "result.verdict.contaminated": "Verunreinigt",
  "result.verdict.ambiguous": "Mehrdeutig",
  "result.verdict.none": "Kein Paar gefunden",
  "result.verdict_text.clean":
    "Ein klares Paar aus Ein- und Ausschalten. Es kann PowerGuesser etwas beibringen.",
  "result.verdict_text.contaminated":
    "Es wird wegen der folgenden Punkte nicht zum Lernen verwendet.",
  "result.verdict_text.ambiguous":
    "Zwei Paare passen etwa gleich gut, daher wird es nicht zum Lernen verwendet. Ein engeres Fenster um den gemeinten Lauf zeichnen.",
  "result.flag.inside_edges": "Innerhalb des Laufs gibt es weitere Sprünge.",
  "result.flag.magnitude_mismatch": "Ein- und Ausschaltsprung unterscheiden sich in der Größe.",
  "result.flag.timing_pm_1_sample": "Der Zeitpunkt ist um etwa einen Messwert unsicher.",
  "result.on": "Eingeschaltet",
  "result.off": "Ausgeschaltet",
  "result.window_echo": "Gewähltes Fenster: {from} bis {to}",
  "result.similar_heading": "Am ähnlichsten",
  "result.similar_none": "Nichts Ähnliches gefunden.",
  "result.twin": "Fast identisch",
  "result.twin_text": "Das sieht genauso aus wie {name}. Es kann trotzdem erstellt werden.",
  "result.earlier.one": "1 früherer Lauf in den letzten {days} Tagen sieht so aus.",
  "result.earlier.other": "{n} frühere Läufe in den letzten {days} Tagen sehen so aus.",
  "result.earlier_unavailable": "Frühere Läufe konnten nicht gezählt werden.",
  "result.teaching_yes": "Wird zum Lernen verwendet.",
  "result.teaching_no": "Wird nicht zum Lernen verwendet.",
  "result.target_gone":
    "Das Ziel dieser Erfassung existiert nicht mehr. Neu zuordnen oder löschen.",
  "result.create": "Erfassung erstellen",
  "result.create_pending": "Wird erstellt…",
  "result.create_none_hint": "Nichts zu speichern: Es wurde kein Paar gefunden.",
  "result.created": "Gespeichert. Es erscheint jetzt unter Prüfung als „{name}“.",
  "result.open_review": "Prüfung öffnen",
  "result.delete": "Erfassung löschen",
  "result.reassign": "Erfassung neu zuordnen…",

  "capdel.title": "Diese Erfassung löschen?",
  "capdel.body":
    "Sie wird aus PowerGuesser entfernt und lernt nichts mehr. Die Leistungsdaten bleiben unverändert.",
  "capdel.cta": "Erfassung löschen",
  "capdel.cancel": "Erfassung behalten",
  "capdel.pending": "Wird gelöscht…",
  "capre.title": "Erfassung neu zuordnen",
  "capre.body": "Das Ziel auswählen, dem diese Erfassung beigebracht werden soll.",
  "capre.cta": "Erfassung neu zuordnen",
  "capre.cancel": "Zuordnung behalten",
  "capre.pending": "Wird neu zugeordnet…",
  "toast.capture_created": "Erfassung für „{name}“ gespeichert.",
  "toast.capture_deleted": "Erfassung gelöscht.",
  "toast.capture_reassigned": "Erfassung „{name}“ neu zugeordnet.",

  "dev.heading_count": "Geräte ({n})",
  "dev.note":
    "Bestätigte Geräte mit Validierungs- und Drift-Status. Ausstehende Aktualisierungen lassen sich hier annehmen oder verwerfen, und Kandidaten lassen sich in ein Gerät zusammenführen.",
  "dev.empty.heading": "Noch keine bestätigten Geräte",
  "dev.empty.body": "Einen Kandidaten unter Prüfung bestätigen, dann erscheint er hier.",
  "dev.error_heading": "Geräte konnten nicht geladen werden",
  "dev.detail_empty": "Ein Gerät auswählen, um Details zu sehen.",
  "dev.chip.unvalidated": "Nicht validiert",
  "dev.chip.validated_session": "Validiert (Steckdosen-Sitzung)",
  "dev.chip.validated_class": "Validiert (Vergleichssteckdosen)",
  "dev.chip.drift": "Drift erkannt",
  "dev.row.error": "Energiefehler {pct} %",
  "dev.row.no_figure": "Noch keine Validierungswerte",
  "dev.figure.validated":
    "Energiefehler {pct} % gegenüber echten Steckdosenmessungen",
  "dev.figure.unvalidated":
    "Nicht validiert: Es hat noch keine Validierung bestanden. Die Schätzungen sind vorläufig.",

  "dev.val.heading": "Validierung",
  "dev.val.error": "Energiefehler",
  "dev.val.basis.plug_session":
    "Gemessen in einer Steckdosen-Sitzung von {from} bis {to}.",
  "dev.val.basis.class_holdout":
    "Median von {peers} vergleichbaren Steckdosengeräten (Klasse {class}) im letzten 7-Tage-Prüfzeitraum.",
  "dev.val.nde": "Normierter Fehler (NDE)",
  "dev.val.mae": "Mittlerer absoluter Fehler",
  "dev.val.baseline": "Basis-NDE (Konstantleistungs-Schätzung)",
  "dev.val.events": "Gemessene Steckdosen-Ereignisse",
  "dev.val.holdout": "Prüfzeitraum (Holdout)",
  "dev.val.cutoff": "Trainiert bis",
  "dev.val.unvalidated_heading": "Nicht validiert",
  "dev.val.unvalidated_body":
    "Noch keine Steckdosenmessung hat dieses Gerät bestätigt, daher sind seine Schätzungen vorläufig.",
  "dev.val.split":
    "Konsistenzprüfung auf den Lerndaten: {pct} % Energieabweichung. Das ist keine gemessene Genauigkeit.",

  "val.excluded.one":
    "1 Lauf vom Lernen ausgeschlossen. Die Validierungswerte bleiben davon unberührt.",
  "val.excluded.other":
    "{n} Läufe vom Lernen ausgeschlossen. Die Validierungswerte bleiben davon unberührt.",

  "drift.heading": "Drift",
  "drift.none": "Kein Drift erkannt.",
  "drift.insufficient": "Nicht genug Belege, um Drift zu beurteilen.",
  "drift.since": "Seit {date}",
  "drift.reason.match_score_low":
    "Erkennungen passen schlechter zum gelernten Muster als zuvor.",
  "drift.reason.edges_refused": "Mehr Sprünge als zuvor werden abgelehnt.",
  "drift.reason.validation_error_rising":
    "Der Fehler gegenüber echten Steckdosenmessungen steigt.",
  "drift.reason.unknown": "Grund: {code}",

  "report.heading": "Letzter Validierungsbericht",
  "report.run_at": "Bericht vom {when}",
  "report.state.none": "Kein Bericht",
  "report.state.refused": "Abgelehnt",
  "report.state.not_passed": "Gemessen, nicht bestanden",
  "report.state.passed": "Bestanden",
  "report.none":
    "Noch kein Validierungsbericht. Einen im Tab „Training“ starten oder die Aktion run_validation in Home Assistant ausführen.",
  "report.refused": "Der letzte Validierungslauf wurde abgelehnt: {reason}",
  "report.reason.no_shadow_set":
    "es gibt noch keinen gelernten Datensatz zum Validieren. Zuerst einen Lernlauf starten.",
  "report.reason.grid_mismatch":
    "das Messintervall des Zählers hat sich seit dem Lernen geändert.",
  "report.reason.event_types_mismatch":
    "die aktivierten Ereignistypen haben sich seit dem Lernen geändert.",
  "report.reason.insufficient_data":
    "es sind zu wenig Daten vorhanden: mindestens {min_usable_days} nutzbare Tage und {min_covered_holdout_days} abgedeckte Prüftage nötig.",
  "report.reason.unknown": "Grundcode {code}.",
  "report.not_passed":
    "Gemessene Steckdosengeräte: {n}. Keines hat die Schwellen bestanden, daher bleiben alle Schätzungen nicht validiert.",
  "report.passed": "Gemessene Steckdosengeräte: {n}, bestanden: {p}.",
  "report.classes_passed": "Bestandene Klassen: {p} von {n}",
  "report.sessions_passed": "Bestandene Sitzungen: {p} von {n}",
  "report.show": "Berichtsdetails anzeigen",
  "report.hide": "Berichtsdetails ausblenden",
  "report.classes": "Klassen",
  "report.classes_none": "Für keine Klasse liegt ein Wert vor.",
  "report.col.class": "Klasse",
  "report.col.peers": "Vergleichsgeräte",
  "report.col.passing": "Bestanden",
  "report.col.median": "Medianfehler",
  "report.col.max": "Größter Fehler",
  "report.col.result": "Ergebnis",
  "report.col.device": "Gerät",
  "report.col.window": "Zeitraum",
  "report.col.error": "Energiefehler",
  "report.result.pass": "Bestanden",
  "report.result.fail": "Nicht bestanden",
  "report.session_reason.insufficient_data": "Zu wenig Daten",
  "report.session_reason.model_error": "Modellfehler",
  "report.session_reason.unknown": "Grundcode {code}.",
  "report.sessions": "Steckdosen-Sitzungen",
  "report.sessions_none": "Keine Steckdosen-Sitzungen.",
  "report.thresholds": "Schwellen",
  "report.th.max_device_error_pct": "Größter Energiefehler eines Geräts",
  "report.th.min_events_pass": "Steckdosen-Ereignisse zum Bestehen",
  "report.th.min_events_figure": "Steckdosen-Ereignisse für einen Wert",
  "report.th.min_usable_days": "Nötige nutzbare Tage",
  "report.th.min_covered_holdout_days": "Nötige abgedeckte Prüftage",
  "report.th.class_min_passing": "Nötige bestandene Vergleichsgeräte je Klasse",
  "report.th.class_max_median_pct": "Größter Medianfehler einer Klasse",
  "report.th.class_max_peer_pct": "Größter Einzelfehler eines Vergleichsgeräts",
  "report.holdout": "Prüfzeitraum (Holdout)",
  "report.cutoff": "Trainiert bis",

  "prop.heading": "Aktualisierung verfügbar",
  "prop.source.learning": "Aus einem Lernlauf",
  "prop.source.capture": "Aus Erfassungen",
  "prop.source.merge": "Aus einer Zusammenführung",
  "prop.source.unknown": "Aus einer anderen Quelle ({code})",
  "prop.intro":
    "PowerGuesser schlägt neue Erkennungsparameter für dieses Gerät vor. Bis zur Annahme ändert sich nichts. Das Gerät behält seine Sensoren, Entitäts-IDs und den Energiezähler.",
  "prop.score": "Score der Validierungstage",
  "prop.active": "Aktive Version",
  "prop.proposed": "Vorgeschlagene Version",
  "prop.change": "Änderung",
  "prop.score_note":
    "Beide Versionen wurden auf den Validierungstagen desselben Lernlaufs nachgespielt. Das ist eine Prüfung auf Verschlechterung, keine gemessene Genauigkeit.",
  "prop.score_basis_unknown":
    "Score-Grundlage: {code}. Das ist eine Konsistenzprüfung, keine gemessene Genauigkeit.",
  "prop.ev.heading": "Worauf diese Aktualisierung beruht",
  "prop.ev.proposed_at": "Vorgeschlagen",
  "prop.ev.captures": "Verwendete erfasste Läufe",
  "prop.ev.merged": "Zusammengeführt aus",
  "prop.ev.added": "Hinzugefügte Läufe",
  "prop.validation_note":
    "Die Validierung gegen echte Steckdosenmessungen gehört zur aktiven Version und wird durch diesen Vorschlag nicht verändert.",
  "prop.reversible":
    "Die bisherige Version bleibt erhalten. Wiederherstellen mit „Zurückrollen…“ bei den Parameterversionen des Geräts.",
  "prop.discard_hint":
    "Beim Verwerfen bleibt die aktive Version bestehen. Ein späterer Lernlauf oder eine Erfassung kann erneut etwas vorschlagen.",
  "prop.accept": "Aktualisierung annehmen",
  "prop.accept_pending": "Wird angenommen…",
  "prop.discard": "Aktualisierung verwerfen",
  "prop.discard_pending": "Wird verworfen…",

  "chip.update_available": "Aktualisierung verfügbar",
  "toast.prop_accepted": "Aktualisierung für „{name}“ angenommen.",
  "toast.prop_discarded": "Aktualisierung für „{name}“ verworfen.",
  "banner.prop_stale":
    "Diese Aktualisierung hat sich geändert oder ist nicht mehr verfügbar, weil eine neuere sie ersetzt hat. Gerät neu laden und erneut versuchen.",
  "banner.prop_stale_action": "Gerät neu laden",

  "toast.occ_dismissed": "Lauf vom {when} verworfen.",
  "toast.occ_dismissed_low":
    "Lauf vom {when} verworfen. Die Läufe liegen jetzt unter dem empfohlenen Minimum, siehe Hinweis unter „Letzte Läufe“.",
  "toast.occ_restored": "Lauf wiederhergestellt.",
  "banner.occ_stale":
    "Dieser Lauf ist nicht mehr aufgeführt, weil die Belege neu berechnet wurden. Neu laden, um die aktuellen Läufe zu sehen.",
  "banner.occ_stale_action": "Läufe neu laden",

  // --- Phase 14: merge into a confirmed device (MRG-04, MRG-05, MRG-07) -----

  "action.merge_device": "In Gerät zusammenführen…",
  "chip.merge_pending": "Zusammenführung ausstehend",
  "chip.merge_returned": "Zusammenführung nicht übernommen",

  "mrg.dev.open": "Kandidat hinzufügen…",
  "mrg.dev.title": "Kandidaten zu „{name}“ hinzufügen",
  "mrg.dev.body":
    "PowerGuesser passt dieses Gerät mit den Läufen der ausgewählten Kandidaten neu an und prüft das Ergebnis auf zurückgehaltenen Tagen. Jetzt ändert sich nichts: Besteht die Neuanpassung die Prüfung, erscheint sie auf dieser Seite als Aktualisierung, die sich annehmen oder verwerfen lässt. Die ausgewählten Kandidaten sind in der Prüfung ausgeblendet, solange die Zusammenführung aussteht.",
  "mrg.dev.field": "Kandidaten, die diesem Gerät hinzugefügt werden",
  "mrg.dev.none":
    "Zurzeit lässt sich kein Kandidat hinzufügen. Nur geschaltete Kandidaten, die in der Prüfung sichtbar sind und nicht bereits auf eine Zusammenführung warten, lassen sich hinzufügen.",
  "mrg.dev.replace_note":
    "Für dieses Gerät steht bereits eine Zusammenführung aus. Eine weitere passt das Gerät mit allen ausstehenden Kandidaten neu an und ersetzt den offenen Vorschlag.",
  "mrg.dev.cta": "Zusammenführung starten",
  "mrg.dev.cancel": "Zusammenführen abbrechen",
  "mrg.dev.pending": "Zusammenführung wird gestartet…",

  "mrg.cand.title": "„{name}“ in ein Gerät zusammenführen",
  "mrg.cand.body":
    "PowerGuesser passt das gewählte Gerät mit den Läufen dieses Kandidaten neu an und prüft das Ergebnis auf zurückgehaltenen Tagen. Jetzt ändert sich nichts: Besteht die Neuanpassung die Prüfung, erscheint sie am Gerät als Aktualisierung, die sich annehmen oder verwerfen lässt. Dieser Kandidat ist in der Prüfung ausgeblendet, solange die Zusammenführung aussteht. Um Kandidaten miteinander zu kombinieren, stattdessen „Kandidaten zusammenführen…“ verwenden.",
  "mrg.cand.field": "Gerät",
  "mrg.cand.none":
    "Es ist kein bestätigtes geschaltetes Gerät verfügbar. Zuerst einen Kandidaten als Gerät bestätigen.",
  "mrg.cand.none_selected": "Ein Gerät auswählen.",
  "mrg.cand.cta": "Zusammenführung starten",
  "mrg.cand.cancel": "Zusammenführen abbrechen",
  "mrg.cand.pending": "Zusammenführung wird gestartet…",

  "mrg.open_device": "Gerät öffnen",
  "toast.mrg_started":
    "Zusammenführung gestartet. „{name}“ ist in der Prüfung ausgeblendet, bis das Ergebnis vorliegt.",
  "toast.mrg_started_device":
    "Zusammenführung von „{name}“ in „{device}“ gestartet. Den Vorschlag auf der Geräteseite prüfen.",
  "banner.mrg_start_stale":
    "Ein Kandidat oder dieses Gerät hat sich geändert, während die Auswahl geöffnet war. Neu laden und erneut versuchen.",

  "mrg.review_note.one":
    "1 Kandidat ist ausgeblendet, solange seine Zusammenführung in ein Gerät aussteht. Er erscheint hier wieder, wenn sie nicht übernommen wird.",
  "mrg.review_note.other":
    "{n} Kandidaten sind ausgeblendet, solange ihre Zusammenführung in ein Gerät aussteht. Sie erscheinen hier wieder, wenn sie nicht übernommen wird.",

  "mrg.pend.heading": "Zusammenführung läuft",
  "mrg.pend.body":
    "PowerGuesser passt dieses Gerät mit den Läufen der unten genannten Kandidaten neu an. Das kann einige Minuten dauern. Am Gerät hat sich nichts geändert. Besteht das Ergebnis die Prüfungen, erscheint es hier als Aktualisierung zum Annehmen.",
  "mrg.pend.list_label": "Kandidaten dieser Zusammenführung",
  "mrg.pend.outcome_hint":
    "Besteht eine Prüfung nicht, kehren die Kandidaten mit der Begründung in die Prüfung zurück.",

  "prop.intro_merge":
    "Es wurde angefordert, Kandidaten in dieses Gerät zusammenzuführen. PowerGuesser hat es mit deren Läufen neu angepasst und schlägt das Ergebnis vor. Bis zur Annahme ändert sich nichts. Die Kandidaten bleiben bis dahin in der Prüfung ausgeblendet. Das Gerät behält seine Sensoren, Entitäts-IDs und den Energiezähler.",
  "prop.score_note.merge_holdout":
    "Beide Versionen wurden auf denselben {days} zurückgehaltenen Tagen nachgespielt, die die Neuanpassung nie gesehen hat. Das ist eine Prüfung auf Verschlechterung, keine gemessene Genauigkeit.",
  "prop.mrg.heading": "Was diese Zusammenführung ändert",
  "prop.mrg.runs.one": "1 Lauf",
  "prop.mrg.runs.other": "{n} Läufe",
  "prop.mrg.range": "{first} bis {last}",
  "prop.mrg.dup": "Bereits gezählt",
  "prop.mrg.kept": "Aktuelle Läufe weiterhin zugeordnet",
  "prop.mrg.kept_value": "{x} von {y}",
  "prop.mrg.cutoff": "Angepasst auf Daten vor",
  "prop.mrg.cutoff_note":
    "Die letzten {days} Tage wurden zurückgehalten und nie für die Anpassung verwendet.",
  "prop.mrg.checks":
    "Diese Aktualisierung wurde nur vorgeschlagen, weil sie die Qualitätsprüfung, den Vergleich mit der aktuellen Version auf denselben Tagen und die Prüfung bestanden hat, dass die aktuellen Läufe des Geräts weiterhin zugeordnet werden.",
  "prop.mrg.plug_notice":
    "Die Steckdosen-Verknüpfung kann durch diese Zusammenführung entfallen oder sich ändern. Mit dem Annehmen endet die laufende Steckdosen-Validierungssitzung, wie bei jeder neuen Version. Danach die Verknüpfung prüfen.",
  "prop.mrg.multimodal_notice":
    "Die hinzugefügten Läufe sehen nach zwei verschiedenen Betriebsarten aus. Das Zusammenführen kann das Modell dieses Geräts verwischen. Vor dem Annehmen die Score-Änderung prüfen.",
  "prop.mrg.undo_hint":
    "Nach dem Annehmen lässt sich diese Zusammenführung auf dieser Seite rückgängig machen, solange keine neuere Version aktiv ist. Die Kandidaten kehren dann in die Prüfung zurück.",
  "prop.mrg.discard_hint":
    "Beim Verwerfen kehren die Kandidaten mit der Begründung in die Prüfung zurück. Das Gerät bleibt unverändert.",

  "toast.mrg_accepted": "Zusammenführung für „{name}“ angenommen.",
  "toast.mrg_discarded":
    "Zusammenführung für „{name}“ verworfen. Die Kandidaten sind wieder in der Prüfung.",

  "mrg.undo.heading": "Letzte Zusammenführung",
  "mrg.undo.body": "Zusammengeführt am {when}:",
  "mrg.undo.body_nonames": "Zusammengeführt am {when}.",
  "mrg.undo.list_label": "Zusammengeführte Kandidaten",
  "mrg.undo.hint":
    "Das Rückgängigmachen stellt die Version vor der Zusammenführung wieder her, entfernt die zusammengeführten Namen von diesem Gerät und bringt die Kandidaten in die Prüfung zurück. Sensoren, Entitäts-IDs und der Energiezähler bleiben erhalten.",
  "mrg.undo.open": "Zusammenführung rückgängig machen…",
  "mrg.undo.blocked":
    "Es gibt neuere Versionen; diese zuerst zurücksetzen, dann die Zusammenführung rückgängig machen.",
  "mrg.undo.title": "Die Zusammenführung in „{name}“ rückgängig machen?",
  "mrg.undo.dialog_body":
    "Dadurch wird die Parameterversion vor der Zusammenführung wiederhergestellt und die zusammengeführten Namen werden von diesem Gerät entfernt. Die Kandidaten kehren in die Prüfung zurück. Nichts wird gelöscht: Versionen, Sensoren, Entitäts-IDs, der Energiezähler und die Läufe der Kandidaten bleiben erhalten. Eine spätere Zusammenführung braucht eine neue Neuanpassung und einen neuen Vorschlag.",
  "mrg.undo.cta": "Zusammenführung rückgängig machen",
  "mrg.undo.cancel": "Zusammenführung behalten",
  "mrg.undo.pending": "Wird rückgängig gemacht…",
  "toast.mrg_undone":
    "Zusammenführung für „{name}“ rückgängig gemacht. Die Kandidaten sind wieder in der Prüfung.",
  "banner.mrg_undo_stale":
    "Diese Zusammenführung lässt sich nicht mehr rückgängig machen, weil sich das Gerät geändert hat. Gerät neu laden, um den aktuellen Stand zu sehen.",
  "banner.mrg_undo_blocked":
    "Es gibt neuere Versionen; diese zuerst zurücksetzen, dann die Zusammenführung rückgängig machen.",

  // --- Phase 22: Parameterversionen, Zurückrollen, Umbenennen (SET-08/09,
  // S79/S80; D-17, D-18, D-22, D-27) ---------------------------------------

  "dev.versions.heading": "Parameterversionen",
  "dev.versions.lead":
    "Jede übernommene Aktualisierung und jede Zusammenführung wird als Version gespeichert. Beim Zurückrollen wird eine frühere Version wiederhergestellt; das Gerät behält Sensoren, Entitäts-IDs und Energiesumme.",
  "dev.versions.col.version": "Version",
  "dev.versions.col.source": "Quelle",
  "dev.versions.col.accepted": "Übernommen",
  "dev.versions.col.state": "Status",
  "dev.versions.source.confirm": "Bestätigt",
  "dev.versions.source.proposal": "Aktualisierung",
  "dev.versions.source.capture": "Aufnahme",
  "dev.versions.source.merge": "Zusammenführung",
  "dev.versions.source.learning": "Lernlauf",
  "dev.versions.source.other": "Sonstige",
  "dev.versions.state.active": "Aktiv",
  "dev.versions.state.merge_undone": "Zusammenführung rückgängig",
  "dev.versions.row": "Version {v}",
  "dev.versions.rollback": "Zurückrollen\u2026",
  "dev.versions.rollback_aria": "Auf Version {v} zurückrollen",
  "dev.versions.rollback_aria_active": "Version {v} ist die aktive Version",
  "dev.versions.rollback_aria_merge_undone":
    "Version {v} ist eine rückgängig gemachte Zusammenführung und kann nicht wiederhergestellt werden",
  "dev.versions.only_one":
    "Es gibt nur eine Version, daher gibt es nichts zum Zurückrollen.",
  "dev.versions.stale":
    "Die Versionen wurden anderswo geändert, daher wurde nichts zurückgerollt. Das Gerät neu laden, dann erneut versuchen.",
  "dev.rollback.title": "Auf Version {v} zurückrollen?",
  "dev.rollback.body":
    "Das Gerät behält Sensoren, Entitäts-IDs und Energiesumme. Nur die Erkennungsparameter wechseln auf die von Version {v}.",
  "dev.rollback.merge_note":
    "Dabei wird auch eine übernommene Zusammenführung rückgängig gemacht, und ihre Kandidaten kehren zur Prüfung zurück.",
  "dev.rollback.keep": "Aktuelle Version behalten",
  "dev.rollback.cta": "Zurückrollen",
  "dev.rollback.pending": "Wird zurückgerollt\u2026",
  "dev.toast.rolled_back": "Auf Version {v} zurückgerollt.",
  "dev.rename.open": "Umbenennen\u2026",
  "dev.rename.title": "Gerät umbenennen",
  "dev.rename.stale":
    "Dieses Gerät wurde anderswo geändert, daher wurde es nicht umbenannt. Das Gerät neu laden, dann erneut versuchen.",
  "dev.toast.renamed": "Gerät umbenannt.",

  "mrg.out.title": "Zusammenführung in „{device}“ nicht übernommen",
  "mrg.out.title_noname": "Zusammenführung nicht übernommen",
  "mrg.out.scores": "Aktiv {current}, Neuanpassung {new}",
  "mrg.out.reason.gate_failed":
    "Die Neuanpassung hat die Qualitätsprüfung nicht bestanden. Das Gerät wurde nicht verändert.",
  "mrg.out.reason.ab_failed":
    "Auf denselben zurückgehaltenen Tagen war die Neuanpassung schlechter als die aktuelle Version. Das Gerät wurde nicht verändert.",
  "mrg.out.reason.retention_failed":
    "Die Neuanpassung hätte zu viele der aktuellen Läufe des Geräts nicht mehr zugeordnet. Das Gerät wurde nicht verändert.",
  "mrg.out.reason.refit_error":
    "Die Neuanpassung ist mit einem Fehler fehlgeschlagen. Das Gerät wurde nicht verändert. Später erneut versuchen; Details stehen im Home-Assistant-Protokoll.",
  "mrg.out.reason.discarded":
    "Die vorgeschlagene Zusammenführung wurde verworfen. Das Gerät wurde nicht verändert.",
  "mrg.out.reason.target_gone":
    "Das Zielgerät wurde stillgelegt, gelöscht oder ist nicht mehr bestätigt.",
  "mrg.out.reason.run_dismissed":
    "Ein für diese Zusammenführung verwendeter Lauf wurde verworfen, daher wurde der Vorschlag zurückgezogen. Erneut zusammenführen, um ohne ihn neu anzupassen.",
  "mrg.out.reason.undone":
    "Die Zusammenführung in dieses Gerät wurde rückgängig gemacht. Dieser Kandidat ist wieder in der Prüfung.",
  "mrg.out.reason.insufficient_data":
    "Für die Prüfung der Neuanpassung lagen vor und während der zurückgehaltenen Tage nicht genug Daten vor. Das Gerät wurde nicht verändert. Erneut versuchen, wenn mehr Tage aufgezeichnet sind.",
  "mrg.out.reason.unknown":
    "Zusammenführung nicht übernommen ({code}). Das Gerät wurde nicht verändert.",

  // --- Phase 15: Verlauf nachtragen (BKF-01..05; D-08, D-10, D-11) ---------

  "bkf.open": "Verlauf nachtragen\u2026",

  "bkf.card.heading": "Nachgetragener Verlauf",
  "bkf.card.heading_job": "Verlauf nachtragen",
  "bkf.card.range": "Zeitraum",
  "bkf.card.written": "Geschrieben",
  "bkf.card.total": "Hinzugefügte Energie",
  "bkf.kwh": "{kwh} kWh",
  "bkf.chip.stale": "Veraltet",
  "bkf.chip.unverified": "Nicht bestätigt",
  "bkf.card.stale_note":
    "Die Parameter des Geräts haben sich nach diesem Nachtragen geändert. Erneut ausführen, um den Zeitraum durch das zu ersetzen, was die aktuelle Version gezählt hätte.",
  "bkf.card.unverified_note":
    "Das Schreiben dieses nachgetragenen Verlaufs wurde unterbrochen. Entfernen, dann erneut ausführen.",
  "bkf.card.entity_missing":
    "Der Energiesensor des Geräts fehlt, daher lässt sich dieser nachgetragene Verlauf derzeit nicht ändern. Er bleibt aufgezeichnet, bis der Sensor wieder da ist.",
  "bkf.card.rerun": "Erneut ausführen\u2026",
  "bkf.card.remove": "Nachgetragenen Verlauf entfernen\u2026",
  "bkf.card.ready": "Eine Vorschau ist bereit: {kwh} kWh über {days} Tage.",
  "bkf.card.review": "Vorschau prüfen\u2026",
  "bkf.card.failed":
    "Die Vorschau ist fehlgeschlagen. Erneut versuchen; bei wiederholtem Fehlschlag das Home-Assistant-Protokoll prüfen.",
  "bkf.card.cancelled": "Die Vorschau wurde abgebrochen.",
  "bkf.card.retry": "Erneut versuchen",

  "bkf.progress.label": "Erkennung wird über den Puffer erneut abgespielt",
  "bkf.progress.day": "Tag {i} von {n}",
  "bkf.progress.starting": "Starten\u2026",
  "bkf.job.cancel": "Nachtragen abbrechen",
  "bkf.job.cancelling": "Wird abgebrochen\u2026",

  "bkf.dlg.title": "Verlauf nachtragen für \u201E{name}\u201C",
  "bkf.dlg.running_body":
    "PowerGuesser spielt die Live-Erkennung Tag für Tag über den gepufferten Verlauf erneut ab. Dieser Dialog kann geschlossen werden; die Vorschau läuft weiter und erscheint am Gerät.",
  "bkf.dlg.total": "Hinzuzufügende Energie",
  "bkf.dlg.days": "Abgedeckte Tage",
  "bkf.dlg.skipped": "Übersprungene Stunden (Lücken)",
  "bkf.dlg.range": "Zeitraum",
  "bkf.dlg.coverage":
    "Eine Stunde erhält nur dann einen Wert, wenn mindestens {pct} % ihrer Messwerte vorhanden sind; andere Stunden erhalten keinen Wert, nie null.",
  "bkf.dlg.validation": "Validierung",
  "bkf.dlg.estimate":
    "Dieses Gerät ist nicht durch eine Steckdosenmessung validiert. Die nachgetragene Energie ist eine Schätzung.",
  "bkf.dlg.ack":
    "Mir ist bekannt, dass die nachgetragene Energie eine Schätzung ist.",
  "bkf.dlg.plug":
    "Eine Steckdose misst diese Last bereits ({plugs}). Ihre Leistung wird vor der Erkennung abgezogen, daher kann das Nachtragen weniger zählen als das Gerät verbraucht hat.",
  "bkf.dlg.plug_parent":
    "Die Steckdose hängt im Energie-Dashboard unter einem übergeordneten Zähler. Prüfen, dass der übergeordnete Zähler diese Energie nicht ein zweites Mal zählt.",
  "bkf.dlg.dismissals":
    "Verworfene Läufe ändern dies nicht; es spiegelt wider, was die Live-Erkennung gezählt hätte.",
  "bkf.dlg.replace":
    "Ein erneutes Nachtragen ersetzt diesen Zeitraum. Der Live-Sensor und sein Energiezähler ändern sich nicht.",
  "bkf.dlg.replace_existing":
    "Das Schreiben ersetzt den am {when} nachgetragenen Verlauf.",
  "bkf.dlg.days_show": "Werte pro Tag anzeigen ({n})",
  "bkf.dlg.days_hide": "Werte pro Tag ausblenden",
  "bkf.dlg.col_date": "Tag",
  "bkf.dlg.col_kwh": "Energie (kWh)",
  "bkf.dlg.col_coverage": "Abdeckung",
  "bkf.dlg.col_gaps": "Lücken",
  "bkf.dlg.no_data": "Keine Daten",
  "bkf.dlg.gap_hours": "{n} h übersprungen",
  "bkf.dlg.no_gaps": "Keine",
  "bkf.dlg.empty":
    "Keine Stunde im Puffer hat genug Messwerte, es gibt also nichts zu schreiben.",
  "bkf.dlg.close": "Schließen",
  "bkf.dlg.write": "Nachgetragenen Verlauf schreiben",
  "bkf.dlg.writing": "Wird geschrieben\u2026",

  "bkf.rm.title":
    "Den nachgetragenen Verlauf von \u201E{name}\u201C entfernen?",
  "bkf.rm.body":
    "Dies entfernt {kwh} kWh nachgetragenen Verlauf von {from} bis {to}. Live-Verlauf, Sensor und Energiezähler bleiben unverändert.",
  "bkf.rm.cancel": "Verlauf behalten",
  "bkf.rm.cta": "Verlauf entfernen",
  "bkf.rm.pending": "Wird entfernt\u2026",

  "toast.bkf_written":
    "Nachgetragener Verlauf für \u201E{name}\u201C geschrieben.",
  "toast.bkf_removed":
    "Nachgetragener Verlauf für \u201E{name}\u201C entfernt.",
  "toast.bkf_cancelled": "Vorschau abgebrochen.",
  "banner.bkf_stale":
    "Die Vorschau passt nicht mehr zum Gerät. Das Nachtragen erneut ausführen.",
  "banner.bkf_remove_stale":
    "Dieser nachgetragene Verlauf hat sich geändert. Gerät neu laden, um den aktuellen Stand zu sehen.",
  "banner.bkf_reload": "Gerät neu laden",

  "bkf.refused.busy":
    "Ein anderer PowerGuesser-Job läuft. Erneut versuchen, wenn er fertig ist.",
  "bkf.refused.not_confirmed": "Nur ein bestätigtes Gerät kann nachgetragen werden.",
  "bkf.refused.model_unavailable":
    "Die Live-Erkennung nutzt das Modell dieses Geräts derzeit nicht (zum Beispiel nach einer Änderung des Abtastintervalls), es gibt also nichts erneut abzuspielen.",
  "bkf.refused.entity_missing": "Der Energiesensor des Geräts fehlt.",
  "bkf.refused.not_recorded":
    "Der Recorder zeichnet den Energiesensor dieses Geräts nicht auf, sein Verlauf kann also nicht geschrieben werden.",
  "bkf.refused.no_live_history":
    "Für dieses Gerät ist noch keine Live-Stunde an Energiestatistik aufgezeichnet. Warten, bis die erste Live-Stunde aufgezeichnet ist, dann erneut versuchen.",
  "bkf.refused.already_covered":
    "Der Live-Verlauf reicht bereits bis zum Beginn der gepufferten Daten zurück, es gibt also nichts nachzutragen.",
  "bkf.refused.acknowledge_required":
    "Bestätigen, dass die nachgetragene Energie eine Schätzung ist.",
  "bkf.refused.preview_required":
    "Zuerst die Vorschau ausführen; nur ein Vorschauergebnis wird geschrieben.",
  "bkf.refused.nothing_to_write":
    "Es gibt nichts zu schreiben: keine Stunde hat genug Messwerte.",
  "bkf.refused.unit_unsupported":
    "Der Energiesensor verwendet eine Einheit, die PowerGuesser nicht umrechnen kann.",
  "bkf.refused.verify_failed":
    "Der Recorder hat die Änderung nicht bestätigt. Es wurde nichts weiter geschrieben; das Home-Assistant-Protokoll prüfen.",
  "bkf.refused.worker_failed":
    "Das erneute Abspielen ist fehlgeschlagen. Erneut versuchen; bei wiederholtem Fehlschlag das Home-Assistant-Protokoll prüfen.",
  "bkf.refused.invalid_request": "Die Anfrage war nicht gültig.",

  // Phase 16: Share tab (UI-SPEC Copywriting Contract, German column). The
  // owner accepted the draft German column and the two time-content notices
  // (Q7); the German of share.included.phase is a draft awaiting that review.
  "share.heading": "Profil teilen",
  "share.intro":
    "Diese Seite zeigt genau, was eine teilbare Profildatei enthält. Sie lässt sich auf diesem Gerät speichern oder, falls gewünscht, zum PowerGuesser-Projekt hochladen. Es wird nichts gesendet, solange das Hochladen weiter unten nicht aktiviert wird.",
  "share.included.heading": "Was die Datei enthält",
  "share.included.sig":
    "Signaturen und Fingerabdrücke von Geräten und Kandidaten, jeweils mit einer Kategorie",
  "share.included.traces":
    "Leistungsverläufe und Aufnahmen, mit Zeiten relativ zum Beginn jedes Laufs",
  "share.included.validation": "Validierungsergebnisse",
  "share.included.hour":
    "Die lokale Tagesstunde (0 bis 23), zu der jeder Lauf begann",
  "share.included.phase":
    "Für jedes Gerät und jeden Kandidaten die Phase (L1, L2 oder L3), auf der seine Last überwiegend liegt, und wie sich jeder seiner Leistungszustände auf die drei Phasen verteilt, sofern Leistung pro Phase eingerichtet ist",
  "share.included.window":
    "Nur wenn unten aktiviert: ein Fenster mit Gesamtleistung und unerklärter Leistung",
  "share.excluded":
    "Nie in der Datei: Namen, Entitäts-IDs, Standort, Zeitzone, Datumsangaben sowie die Solar-, Netz- und Batterieverläufe.",

  "share.consent.heading": "Leistungsfenster",
  "share.consent.label":
    "Ein Fenster mit Gesamtleistung und unerklärter Leistung einschließen, als Mittelwerte von mindestens 5 Minuten",
  "share.consent.body":
    "Standardmäßig aus. Wenn aktiviert, enthält die Datei zusätzlich einen Abschnitt der Gesamtleistung des Hauses und des Anteils, den PowerGuesser nicht erklären kann, als Mittelwerte von mindestens 5 Minuten mit Zeiten relativ zum Beginn des Abschnitts. Tagesmuster, etwa wann das Haus leer ist oder wann die Sonne aufgeht, sind in den Werten weiterhin erkennbar. Diese Einstellung wird sofort gespeichert und macht die Vorschau veraltet.",
  "share.consent.saving": "Wird gespeichert…",
  "toast.share_consent_on":
    "Leistungsfenster aktiviert. Die Vorschau neu erstellen, um es einzubeziehen.",
  "toast.share_consent_off":
    "Leistungsfenster deaktiviert. Die Vorschau neu erstellen, um sie zu aktualisieren.",

  "share.cat.heading": "Kategorien",
  "share.cat.body":
    "Jedes Gerät und jeder Kandidat in der Datei trägt eine Kategorie und sonst nichts, was ihn kennzeichnet. Namen erscheinen nur auf dieser Seite und nie in der Datei.",
  "share.cat.summary": "{auto} automatisch vorgeschlagen, {user} manuell gesetzt",
  "share.cat.unknown.one":
    "1 Eintrag hat noch keine Kategorie. Unten eine wählen oder auf „Unbekannt“ belassen.",
  "share.cat.unknown.other":
    "{n} Einträge haben noch keine Kategorie. Unten eine wählen oder auf „Unbekannt“ belassen.",
  "share.kind.device": "Gerät",
  "share.kind.candidate": "Kandidat",
  "share.catsrc.llm": "Automatisch vorgeschlagen",
  "share.catsrc.user": "Manuell gesetzt",
  "share.cat.select_aria": "Kategorie für „{name}“",
  "share.cat.confirm": "Bestätigen",
  "share.cat.confirm_aria":
    "Kategorie „{category}“ für „{name}“ bestätigen",
  "share.cat.saving": "Wird gespeichert…",
  "toast.share_category":
    "Kategorie für „{name}“ auf {category} gesetzt. Die Vorschau neu erstellen, um sie einzubeziehen.",

  "share.category.oven": "Backofen",
  "share.category.hob": "Kochfeld",
  "share.category.kettle": "Wasserkocher",
  "share.category.dryer": "Wäschetrockner",
  "share.category.water_heater": "Warmwasserbereiter",
  "share.category.dishwasher": "Geschirrspüler",
  "share.category.washer": "Waschmaschine",
  "share.category.ev_charger": "E-Auto-Ladegerät",
  "share.category.heat_pump": "Wärmepumpe",
  "share.category.aircon": "Klimaanlage",
  "share.category.heater": "Heizgerät",
  "share.category.other_resistive": "Sonstige ohmsche Last",
  "share.category.other_motor": "Sonstige Motorlast",
  "share.category.other": "Sonstiges",
  "share.category.unknown": "Unbekannt",
  "share.category.unrecognised": "Nicht erkannt ({code})",

  "share.preview.heading": "Dateivorschau",
  "share.preview.body":
    "Die Vorschau erstellen, um zu sehen, was die Datei enthält, wie groß jeder Teil ist und wie ihr SHA-256 lautet. Sie wird im Hintergrund mit niedriger Priorität erstellt.",
  "share.build.cta": "Vorschau erstellen",
  "share.build.rebuild": "Vorschau neu erstellen",
  "share.build.pending": "Vorschau wird erstellt…",
  "share.build.status":
    "Die Vorschau wird erstellt. Auf kleiner Hardware kann das dauern.",
  "share.build.done": "Vorschau fertig.",
  "toast.share_built": "Vorschau fertig: {size}.",

  "share.table.heading": "Inhalt",
  "share.col.section": "Abschnitt",
  "share.col.count": "Einträge",
  "share.col.size": "Größe",
  "share.sec.signatures": "Signaturen und Fingerabdrücke",
  "share.sec.traces": "Verläufe und Aufnahmen",
  "share.sec.validation": "Validierungsergebnisse",
  "share.sec.window": "Leistungsfenster",
  "share.sec.unknown": "Anderer Abschnitt ({id})",
  "share.count.devices.one": "1 Gerät",
  "share.count.devices.other": "{n} Geräte",
  "share.count.candidates.one": "1 Kandidat",
  "share.count.candidates.other": "{n} Kandidaten",
  "share.count.runs.one": "1 Lauf",
  "share.count.runs.other": "{n} Läufe",
  "share.count.results.one": "1 Ergebnis",
  "share.count.results.other": "{n} Ergebnisse",
  "share.count.values.one": "1 Wert",
  "share.count.values.other": "{n} Werte",
  "share.size_note": "Die Größen der Abschnitte gelten vor der Komprimierung.",
  "share.hour_notice":
    "Jeder Lauf in der Datei trägt die lokale Tagesstunde (0 bis 23), zu der er begann, und jedes Gerät und jeder Kandidat trägt die Verteilung seiner Läufe auf die 24 Stunden und die 7 Wochentage. Es gibt keine Datumsangaben, keinen Wochentag pro Lauf und keine Zeitzone. Dieses Zeitmuster hilft dem Modell zu lernen, wann Geräte benutzt werden, und macht die Datei leichter einem Haushalt zuordenbar.",
  "share.window_note":
    "Das Leistungsfenster verwendet Zeiten relativ zu seinem eigenen Beginn. Tagesmuster lassen sich aus den Werten weiterhin ablesen.",
  "share.total": "Dateigröße (komprimiert)",
  "share.total_value": "{size} (Grenze {limit})",
  "share.sha": "SHA-256",
  "share.sha.copy": "SHA-256 kopieren",
  "toast.share_sha_copied": "SHA-256 kopiert.",
  "toast.share_sha_copy_failed":
    "Kopieren nicht möglich. Der SHA-256 ist markiert; manuell kopieren.",

  "share.stale.title": "Vorschau veraltet",
  "share.stale.consent":
    "Die Einstellung für das Leistungsfenster hat sich seit dem Erstellen dieser Vorschau geändert. Neu erstellen, um die resultierende Datei zu sehen.",
  "share.stale.category":
    "Eine Kategorie hat sich seit dem Erstellen dieser Vorschau geändert. Neu erstellen, um die resultierende Datei zu sehen.",
  "share.stale.data":
    "Das Profil hat sich seit dem Erstellen dieser Vorschau geändert. Neu erstellen, um die aktuelle Datei zu sehen.",
  "share.stale.expired":
    "Diese Vorschau ist nicht mehr auf diesem Gerät gespeichert. Neu erstellen, um sie erneut zu erzeugen.",
  "share.stale.unknown": "Diese Vorschau ist veraltet ({code}). Neu erstellen.",
  "share.stale.figures": "Die Angaben oben stammen vom letzten Erstellen.",

  "share.dl.cta": "Datei herunterladen",
  "share.dl.pending": "Download wird vorbereitet…",
  "share.dl.note": "Speichert {file} auf diesem Gerät. Das Herunterladen sendet nichts.",
  "share.dl.reason.none": "Zuerst eine Vorschau erstellen.",
  "share.dl.reason.building": "Warten, bis die Vorschau erstellt ist.",
  "share.dl.reason.stale": "Zuerst die Vorschau neu erstellen.",
  "toast.share_downloaded": "Download gestartet: {file}",

  "share.empty.heading": "Noch nichts zu teilen",
  "share.empty.body":
    "Ein Profil braucht mindestens einen gelernten Kandidaten oder ein bestätigtes Gerät. Lernen ausführen oder einen Kandidaten bestätigen und dann zurückkehren.",
  "share.error.heading": "Die Teilen-Seite konnte nicht geladen werden",
  "share.error.body":
    "Die Seite konnte nicht aus Home Assistant gelesen werden. Die Verbindung prüfen und erneut versuchen.",
  "share.forbidden.body": "Nur Administratoren können ein Profil teilen.",

  "banner.share_already_running":
    "Ein anderer PowerGuesser-Auftrag läuft. Erneut versuchen, wenn er beendet ist.",
  "banner.share_too_large":
    "Das Profil ist größer als die Grenze von {limit}, daher wurde keine Datei erstellt. Es wurde nichts gekürzt, damit es passt.",
  "banner.share_empty": "Es gibt noch nichts zu teilen.",
  "banner.share_failed":
    "Das Erstellen der Vorschau ist fehlgeschlagen ({code}). Erneut versuchen; Details stehen im Home-Assistant-Protokoll.",
  "banner.share_corrupt":
    "Die Datei stimmte nicht mit der Vorschau überein und wurde nicht gespeichert. Die Vorschau neu erstellen.",
  "banner.share_conflict":
    "Ein Gerät oder Kandidat hat sich während der Bearbeitung geändert. Neu laden und erneut versuchen.",
  "banner.share_reload": "Neu laden",

  // Phase 17: Hochladen mit Einwilligung (UI-SPEC Copywriting Contract, beide
  // String-Tabellen). Die rechtsrelevanten Formulierungen (share.priv.*, die
  // Bewohner-Erklärung, der Widerrufshinweis, die Einwilligungs-Toasts) sind ein
  // Entwurf zur Selbstprüfung durch den Eigentümer; eine inhaltliche Änderung
  // erhöht CONSENT_TEXT_VERSION in lib/privacy-facts.ts und const.py gemeinsam
  // (D-06). Kein Text nennt die Datei anonym.
  "share.priv.heading": "Wie die Daten verwendet werden",
  "share.priv.lead":
    "Dies vor dem Hochladen lesen. Es fasst zusammen, was mit der Datei geschieht; das vollständige Datenschutzdokument ist unten verlinkt.",
  "share.priv.controller.term": "Verantwortlicher",
  "share.priv.controller": "{name}, {address}. Kontakt: {mailbox}",
  "share.priv.purpose.term": "Zweck",
  "share.priv.purpose":
    "Verbesserung der Geräteerkennung von PowerGuesser, einschließlich des Trainings von Modellen. Sonst nichts.",
  "share.priv.data.term": "Was gesendet wird",
  "share.priv.data":
    "Die Datei aus der Vorschau oben: Signaturen, Verläufe und Validierungsergebnisse, die lokale Tagesstunde jedes Laufs und die Verteilung der Läufe auf die 24 Stunden und die 7 Wochentage. Sie enthält keine Namen, Datumsangaben oder Zeitzone. Das Zeitmuster macht die Datei leichter einem Haushalt zuordenbar. Ist das Leistungsfenster aktiviert, enthält die Datei auch dieses Fenster. Beim Hochladen werden außerdem, getrennt von der Datei, eine zufällige Freigabe-ID, der SHA-256 der Datei und die Version des Dateiformats gesendet.",
  "share.priv.recipient.term": "Empfänger",
  "share.priv.recipient":
    "Der PowerGuesser-Sammelserver unter {host}, betrieben vom Verantwortlichen. Dateien werden privat gespeichert und nie roh veröffentlicht.",
  "share.priv.country.term": "Gehostet in",
  "share.priv.country": "{country} (Europäische Union)",
  "share.priv.conn.term": "Verbindungsdaten",
  "share.priv.conn":
    "Die Anwendung des Sammelservers protokolliert keine IP-Adressen. Der vorgeschaltete Reverse-Proxy speichert IP-Adressen höchstens 5 Tage zur Missbrauchsabwehr und löscht sie dann automatisch.",
  "share.priv.retention.term": "Speicherdauer",
  "share.priv.retention":
    "Jede Datei wird 24 Monate nach Eingang automatisch gelöscht. Bereits damit trainierte Modelle bleiben davon unberührt.",
  "share.priv.rights.term": "Rechte",
  "share.priv.rights":
    "Die Einwilligung kann jederzeit auf dieser Seite widerrufen werden. Beim Verantwortlichen kann Auskunft verlangt werden, und eine Beschwerde bei einer Datenschutzaufsichtsbehörde ist möglich.",
  "share.priv.deletion.term": "Entfernung auf Anfrage",
  "share.priv.deletion":
    "Dateien lassen sich nicht über dieses Panel löschen. Die Entfernung kann per E-Mail an {mailbox} beantragt werden, unter Angabe der ersten 8 Zeichen der Freigabe-ID. Nach dem Widerruf der Einwilligung zeigt dieses Gerät die ID nicht mehr an; sie daher vorher notieren, falls eine Entfernung gewünscht sein könnte. Ohne Antrag bleiben die Dateien bis zum Ablauf gespeichert.",
  "share.priv.basis.term": "Rechtsgrundlage",
  "share.priv.basis": "Die Einwilligung (Art. 6 Abs. 1 lit. a DSGVO).",
  "share.priv.link":
    "Das vollständige Datenschutzdokument lesen (öffnet in neuem Tab)",
  "share.upload.heading": "Zum PowerGuesser-Projekt hochladen",
  "share.upload.off.body":
    "Das Hochladen ist aus. Ohne Einwilligung unten verlässt nichts dieses Gerät.",
  "share.upload.dest":
    "Dateien werden über HTTPS an {host} gesendet und an keine andere Stelle.",
  "share.upload.scope.on":
    "Die Datei enthält das Leistungsfenster (oben aktiviert).",
  "share.upload.scope.off":
    "Die Datei enthält das Leistungsfenster nicht (oben deaktiviert).",
  "share.upload.tick":
    "Ich bin berechtigt, die Daten dieses Haushalts zu teilen, und andere Bewohner sind informiert.",
  "share.upload.consent.cta": "Einwilligung erteilen",
  "share.upload.reconsent.cta": "Erneut einwilligen",
  "share.upload.consent.reason": "Zuerst das Kästchen oben ankreuzen.",
  "share.upload.saving": "Wird gespeichert…",
  "share.upload.withdraw.cta": "Einwilligung widerrufen",
  "share.upload.withdraw.note":
    "Beendet jedes Hochladen und entfernt die Freigabe-ID von diesem Gerät. Bereits empfangene Dateien bleiben bis zum Ablauf gespeichert, es sei denn, ihre Entfernung wird per E-Mail beantragt; dafür vorher die ersten 8 Zeichen der Freigabe-ID notieren.",
  "share.upload.renew.title": "Hochladen pausiert",
  "share.upload.renew.body":
    "Die Einwilligung passt nicht mehr zu dem, was gesendet würde. Es wird nichts gesendet, bis erneut eingewilligt wird.",
  "share.upload.renew.endpoint":
    "Die Adresse des Sammelservers hat sich geändert. Sie lautet jetzt {host}.",
  "share.upload.renew.schema": "Das Dateiformat hat sich geändert.",
  "share.upload.renew.text":
    "Der Text zur Datennutzung hat sich geändert. Er steht oben.",
  "share.upload.renew.scope_on":
    "Die Einstellung für das Leistungsfenster hat sich geändert. Dateien würden jetzt das Leistungsfenster enthalten.",
  "share.upload.renew.scope_off":
    "Die Einstellung für das Leistungsfenster hat sich geändert. Dateien würden das Leistungsfenster nicht mehr enthalten.",
  "share.upload.renew.unknown":
    "Beim Hochladen hat sich etwas geändert ({code}).",
  "share.consent.upload_note":
    "Ist das Hochladen aktiv, pausiert eine Änderung dieser Einstellung es, bis erneut eingewilligt wird.",
  "toast.share_consent_on_paused":
    "Leistungsfenster aktiviert. Das Hochladen ist pausiert, bis erneut eingewilligt wird.",
  "toast.share_consent_off_paused":
    "Leistungsfenster deaktiviert. Das Hochladen ist pausiert, bis erneut eingewilligt wird.",
  "toast.upload_consented":
    "Einwilligung gespeichert. Das Hochladen ist aktiv. Bisher wurde nichts gesendet.",
  "toast.upload_withdrawn":
    "Einwilligung widerrufen. Es wird nichts mehr hochgeladen. Bereits empfangene Dateien bleiben bis zum Ablauf gespeichert.",
  "banner.upload_consent_mismatch":
    "Der Einwilligungstext auf dieser Seite ist veraltet, daher wurde keine Einwilligung gespeichert. Das Panel neu laden, den Text lesen und erneut einwilligen.",
  "share.upload.now.cta": "Profil jetzt hochladen",
  "share.upload.now.pending": "Wird hochgeladen…",
  "share.upload.now.note":
    "Sendet die Datei aus der Vorschau oben an {host}. Ihr SHA-256 beginnt mit {sha}.",
  "share.upload.now.status": "Die Datei wird an {host} gesendet.",
  "share.upload.reason.empty": "Es gibt noch nichts hochzuladen.",
  "share.upload.reason.same":
    "Genau diese Datei ist bereits hochgeladen. Nach einer Änderung des Profils erneut hochladen.",
  "share.upload.schedule.label": "Jede Woche automatisch hochladen",
  "share.upload.schedule.body":
    "Standardmäßig aus. Wenn aktiviert, erstellt PowerGuesser die Datei einmal pro Woche im Hintergrund, zu einer festen Zeit, die bei der Einwilligung zufällig gewählt wurde, und lädt sie nur hoch, wenn sie sich seit dem letzten Hochladen geändert hat. Ein fehlgeschlagenes Hochladen wird nach 24 Stunden erneut versucht. Nach drei fehlgeschlagenen Versuchen in Folge zeigt Home Assistant unter Reparaturen eine Meldung. Das lässt sich jederzeit deaktivieren.",
  "toast.upload_schedule_on":
    "Wöchentliches Hochladen aktiviert. Das nächste Hochladen ist für {when} geplant.",
  "toast.upload_schedule_off":
    "Wöchentliches Hochladen deaktiviert. Es ist kein Hochladen geplant.",
  "share.upload.status.heading": "Status",
  "share.upload.status.state.term": "Hochladen",
  "share.upload.status.state.on": "Aktiv",
  "share.upload.status.state.paused": "Pausiert, bis erneut eingewilligt wird",
  "share.upload.status.attempt.term": "Letzter Versuch",
  "share.upload.status.attempt": "{when}: {outcome}",
  "share.upload.status.never": "Noch nichts hochgeladen",
  "share.upload.status.last.term": "Letztes Hochladen",
  "share.upload.status.next.term": "Nächstes Hochladen",
  "share.upload.status.next.none": "Nicht geplant",
  "share.upload.status.next.paused": "Pausiert",
  "share.upload.status.failures.term": "Fehlgeschlagene Versuche in Folge",
  "share.upload.status.given.term": "Einwilligung erteilt",
  "share.upload.status.scope.term": "Umfang",
  "share.upload.status.scope.on": "Mit Leistungsfenster",
  "share.upload.status.scope.off": "Ohne Leistungsfenster",
  "share.upload.status.host.term": "Sammelserver",
  "share.upload.status.id.term": "Freigabe-ID (erste 8 Zeichen)",
  "share.upload.status.id.hint":
    "Diese 8 Zeichen angeben, um die Entfernung der Dateien per E-Mail zu beantragen.",
  "share.upload.outcome.ok": "Hochgeladen",
  "share.upload.outcome.skipped_unchanged":
    "Übersprungen, seit dem letzten Hochladen hat sich nichts geändert",
  "share.upload.outcome.failed": "Fehlgeschlagen ({code})",
  "share.upload.outcome.deferred": "Sammelserver ausgelastet, neuer Versuch folgt",
  "share.upload.outcome.deferred_manual":
    "Sammelserver ausgelastet, später erneut versuchen",
  "share.upload.outcome.unknown": "Unbekanntes Ergebnis ({code})",
  "toast.upload_done": "{size} an {host} hochgeladen.",
  "toast.upload_deferred":
    "Der Sammelserver ist ausgelastet. Es wurde nichts hochgeladen. Später erneut versuchen.",
  "banner.upload_failed":
    "Das Hochladen ist fehlgeschlagen ({code}). Auf diesem Gerät wurde nichts geändert. Erneut versuchen; Details stehen im Home-Assistant-Protokoll.",
  "banner.upload_rejected":
    "Der Sammelserver hat die Datei nicht angenommen ({code}). Es wurde nichts gespeichert. Details stehen im Home-Assistant-Protokoll.",
  "banner.upload_stale":
    "Die Vorschau hat sich geändert, bevor sie hochgeladen werden konnte, daher wurde nichts gesendet. Die Vorschau neu erstellen und erneut versuchen.",
  "banner.upload_not_allowed":
    "Es wurde nichts gesendet: Die Einwilligung zum Hochladen hat sich geändert. Auf der Karte zum Hochladen steht, was zu tun ist.",
  "banner.upload_busy":
    "Ein Hochladen läuft bereits. Erneut versuchen, wenn es beendet ist.",

  // Phase 20: Training tab (UI-SPEC "Full string table", German column; D-13,
  // D-17, D-18, D-20..D-23, D-37). Impersonal phrasing (no du/Sie); „…" quotes.
  // The last-wave validation keys ship in 20-08.
  "training.heading": "Training",
  "training.lead":
    "Ein Lauf sendet Zusammenfassungen der Leistungsdaten an den eingerichteten LLM-Endpunkt und schlägt Geräte zur Prüfung vor. Der Start hier durchläuft dieselben Prüfungen wie die Taste „Learn devices“.",
  "training.row.status": "Status",
  "training.row.next": "Nächster geplanter Lauf",
  "training.row.month_in": "Eingabe-Tokens in diesem Monat",
  "training.row.month_out": "Ausgabe-Tokens in diesem Monat",
  "training.row.stage": "Schritt",
  "training.row.elapsed": "Laufzeit",
  "training.row.run_in": "Eingabe-Tokens, dieser Lauf",
  "training.row.run_out": "Ausgabe-Tokens, dieser Lauf",
  "training.status.idle": "Bereit",
  "training.status.busy": "Belegt",
  "training.status.cancelling": "Wird abgebrochen…",
  "training.stage.prepare": "Daten werden vorbereitet",
  "training.stage.ask": "Das Modell wird befragt, Runde {n}",
  "training.stage.check": "Ergebnisse werden geprüft",
  "training.stage.save": "Kandidaten werden gespeichert",
  "training.stage.final": "Abschlussprüfung",
  "training.val.of": "{used} von {cap}",
  "training.next.off": "Zeitplan ist aus",
  "training.start.cta": "Training starten",
  "training.start.pending": "Wird gestartet…",
  "training.cancel.cta": "Lauf abbrechen",
  "training.cancel.pending": "Wird abgebrochen…",
  "training.reason.busy": "Warten, bis der andere Auftrag beendet ist.",
  "training.refused.no_endpoint":
    "Es ist kein LLM-Endpunkt eingerichtet, daher wurde nichts gestartet. Einen in der Karte „LLM-Endpunkt“ weiter unten einrichten.",
  "training.refused.no_consent":
    "Die Weitergabe von Daten an den LLM-Endpunkt wurde noch nicht bestätigt, daher wurde nichts gestartet. Die Zustimmung in der Karte „LLM-Endpunkt“ weiter unten erteilen.",
  "training.refused.insufficient_data.one":
    "Es liegt noch nicht genug Verlauf vor. Etwa {n} weiterer Tag an Daten wird benötigt.",
  "training.refused.insufficient_data.other":
    "Es liegt noch nicht genug Verlauf vor. Etwa {n} weitere Tage an Daten werden benötigt.",
  "training.refused.already_running":
    "Ein anderer Auftrag läuft, daher wurde nichts gestartet. Erneut versuchen, wenn er beendet ist.",
  "training.refused.cap_reached":
    "Das monatliche Token- oder Kostenlimit ist bereits erreicht, daher wurde nichts gestartet. Die Limits werden zum Monatsbeginn zurückgesetzt oder lassen sich in der Karte „Token- und Kostenlimits“ weiter unten erhöhen.",
  "training.refused.interval_assumed":
    "Das Messintervall der Zähler ist noch nicht bestimmt, daher wurde nichts gestartet. Das dauert nach der Einrichtung normalerweise einige Minuten; ändert es sich nicht, den Sensor „Effective sample interval“ prüfen.",
  "training.refused.unknown":
    "Der Lauf konnte nicht gestartet werden ({code}). Es wurde nichts geändert.",
  "training.action.llm": "LLM-Einstellungen öffnen",
  "training.action.consent": "Zustimmung prüfen und erteilen",
  "training.action.budget": "Limits öffnen",
  "training.busy.backfill":
    "Das Nachtragen des Verlaufs läuft. Der Start ist möglich, sobald es beendet ist.",
  "training.busy.bundle":
    "Eine Profildatei wird erstellt. Der Start ist möglich, sobald sie fertig ist.",
  "training.busy.validation":
    "Die Validierung läuft. Der Start ist möglich, sobald sie beendet ist.",
  "training.busy.refit":
    "Eine Neuanpassung läuft. Der Start ist möglich, sobald sie beendet ist.",
  "training.busy.rescore":
    "Eine Neubewertung läuft. Der Start ist möglich, sobald sie beendet ist.",
  "training.busy.evidence":
    "Belege werden aktualisiert. Der Start ist möglich, sobald dies beendet ist.",
  "training.busy.unknown":
    "Ein anderer Auftrag läuft. Der Start ist möglich, sobald er beendet ist.",
  "training.cancel.title": "Diesen Trainingslauf abbrechen?",
  "training.cancel.body":
    "Der Lauf wird jetzt beendet, noch nicht gespeicherte Kandidaten werden verworfen. Bereits gesendete Anfragen zählen weiterhin gegen die Token- und Kostenlimits, als Schätzung. Sonst wird nichts geändert.",
  "training.cancel.keep": "Weiterlaufen lassen",
  "training.cancel.error":
    "Der Lauf konnte nicht abgebrochen werden. Erneut versuchen. ({code})",
  "training.toast.cancelled": "Lauf abgebrochen.",
  "training.toast.cancel_requested":
    "Abbruch angefordert. Der Lauf stoppt, sobald er startet.",
  "training.toast.nothing_to_cancel": "Es lief kein Lauf.",
  "training.toast.run_ended": "Der Lauf ist beendet: {outcome}.",
  "training.last.heading": "Letzter Lauf",
  "training.last.empty":
    "Noch kein Lauf. Hier erscheinen Läufe, die hier, mit der Taste „Learn devices“ oder nach Zeitplan gestartet wurden.",
  "training.last.candidates": "Gefundene Kandidaten",
  "training.last.note.failed": "Details stehen im Home-Assistant-Protokoll.",
  "training.last.note.capped":
    "Ein Token- oder Kostenlimit hat diesen Lauf gestoppt. Die Limits lassen sich in der Karte „Token- und Kostenlimits“ weiter unten erhöhen.",
  "training.last.note.cancelled":
    "Dieser Lauf wurde abgebrochen. Bereits gesendete Anfragen sind als Schätzung eingerechnet.",
  "training.last.note.interrupted":
    "Home Assistant wurde während dieses Laufs beendet oder neu gestartet.",
  "training.history.heading": "Frühere Läufe",
  "training.history.error": "Der Verlauf der Läufe konnte nicht geladen werden.",
  "training.history.note":
    "~ kennzeichnet eine Schätzung. Die Kosten verwenden die eigenen Preise in der eigenen Einheit.",
  "training.col.started": "Gestartet",
  "training.col.duration": "Dauer",
  "training.col.trigger": "Auslöser",
  "training.col.outcome": "Ergebnis",
  "training.col.candidates": "Kandidaten",
  "training.col.tokens": "Tokens",
  "training.col.cost": "Kosten",
  "training.col.cost_aria": "Kosten in der eigenen Preiseinheit",
  "training.when.title": "Gestartet {start}, beendet {end}",
  "training.when.title_open": "Gestartet {start}",
  "training.tokens.title": "Eingabe {in}, Ausgabe {out}",
  "training.tokens.title_est": "Geschätzt. Eingabe {in}, Ausgabe {out}",
  "training.cost.title": "Kosten in der eigenen Preiseinheit",
  "training.cost.title_est": "Geschätzte Kosten in der eigenen Preiseinheit",
  "training.cost.unset": "Beide Preise festlegen, um die Kosten zu sehen.",
  "training.trigger.schedule": "Zeitplan",
  "training.trigger.button": "Taste",
  "training.trigger.service": "Dienst",
  "training.trigger.panel": "Panel",
  "training.outcome.success": "Erfolgreich",
  "training.outcome.failed": "Fehlgeschlagen",
  "training.outcome.capped": "Limit erreicht",
  "training.outcome.cancelled": "Abgebrochen",
  "training.outcome.interrupted": "Unterbrochen",
  "training.validation.heading": "Validierung",
  "training.validation.lead":
    "Prüft die gelernten Geräte anhand zurückgehaltener Tage und der Steckdosen-Sitzungen. Es wird nichts an das LLM gesendet.",
  "training.validation.none":
    "Noch kein Validierungsbericht. Die Validierung ausführen, um einen zu erstellen.",
  "training.validation.run": "Validierung ausführen",
  "training.validation.pending": "Wird gestartet…",
  "training.validation.open": "Den vollständigen Bericht öffnen",
  "training.validation.chip.failed": "Lauf fehlgeschlagen",
  "training.validation.failed":
    "Die letzte Validierung ist fehlgeschlagen ({code}). Der Bericht vom {when} blieb erhalten.",
  "training.validation.failed_nokeep":
    "Die letzte Validierung ist fehlgeschlagen ({code}). Es gibt keinen früheren Bericht.",
  "training.validation.read_error":
    "Der Validierungsbericht konnte nicht geladen werden.",
  "training.toast.validation_done": "Validierung abgeschlossen.",
  "training.error.heading": "Training konnte nicht geladen werden",
  "training.forbidden.body":
    "Nur Administratoren können Trainingsläufe starten oder verfolgen.",

  // Phase 22 (Plan 22-04): the shared settings kit and the Learning options card
  // (SET-03, SET-06; D-08, D-11..D-14, D-16; UI-SPEC S70, S71, S76).
  "settings.heading": "Einstellungen",
  "settings.error.heading": "Einstellungen konnten nicht geladen werden",
  "settings.discard": "Änderungen verwerfen",
  "settings.save.pending": "Wird gespeichert\u2026",
  "settings.stale":
    "Eine andere Sitzung hat diese Einstellungen geändert, daher wurde nichts gespeichert. Die Eingaben bleiben stehen, bis dieser Bereich neu geladen wird.",
  "settings.stale.action": "Bereich neu laden",
  "settings.stale_key":
    "Das Feld für den API-Schlüssel wurde geleert. Den Schlüssel nach dem Neuladen erneut eingeben.",
  "settings.refused.invalid_request":
    "Diese Werte konnten nicht gespeichert werden. Die Felder prüfen und erneut versuchen.",
  "settings.refused.unknown":
    "Speichern fehlgeschlagen ({code}). Es wurde nichts geändert. Erneut versuchen; schlägt es weiter fehl, das Protokoll von Home Assistant prüfen.",
  "settings.toast.options_saved": "Optionen gespeichert.",
  "settings.options.heading": "Lernoptionen",
  "settings.options.names": "Gerätenamen im Prompt mitsenden",
  "settings.options.names.desc":
    "Namen und Bereiche gemessener Steckdosen sowie die Bezeichnungen der Aufnahmen werden an den Endpunkt gesendet, um Kandidatenbezeichnungen zu verbessern.",
  "settings.options.guard": "Schutz vor stillem Abschneiden",
  "settings.options.guard.desc":
    "Bricht den Lauf ab und benachrichtigt, wenn der Endpunkt unplausibel wenige Prompt-Tokens für die Datenmenge meldet.",
  "settings.options.validate": "Nach jedem Lernlauf validieren",
  "settings.options.validate.desc":
    "Führt nach jedem erfolgreichen Lauf die lokale Validierung mit zurückgehaltenen Tagen aus. Es wird nichts an den Endpunkt gesendet.",
  "settings.options.cta": "Optionen speichern",

  // Phase 22 (Plan 22-05): the Token and cost limits card and the shared field
  // rules (SET-03; D-10, D-13; UI-SPEC S71, S74).
  "settings.err.number": "Eine Zahl eingeben.",
  "settings.err.range": "Einen Wert von {min} bis {max} eingeben.",
  "settings.err.time": "Eine gültige Uhrzeit eingeben.",
  "settings.err.choice": "Einen der aufgeführten Werte wählen.",
  "settings.range": "Erlaubt: {min} bis {max}",
  "settings.refused.value_out_of_range":
    "Einen Wert innerhalb des erlaubten Bereichs eingeben.",
  "settings.refused.cost_limit_needs_prices":
    "Ein monatliches Kostenlimit benötigt beide Token-Preise. Beide Preise festlegen oder das Limit leeren.",
  "settings.refused.max_tokens_above_run_cap":
    "Das Maximum pro Aufruf darf nicht höher sein als das Limit für Ausgabe-Tokens pro Lauf. Das Maximum pro Aufruf senken oder das Lauf-Limit erhöhen.",
  "settings.toast.budget_saved": "Limits gespeichert.",
  "settings.budget.heading": "Token- und Kostenlimits",
  "settings.budget.lead":
    "Die Limits gelten je Lernlauf und je Kalendermonat. Reasoning-Modelle verbrauchen verborgene Tokens innerhalb des Maximums pro Aufruf; schlägt ein Lauf mit abgeschnittener Antwort fehl, den Wert erhöhen.",
  "settings.budget.group.run": "Pro Aufruf und pro Lauf",
  "settings.budget.group.month": "Pro Monat",
  "settings.budget.group.price": "Preise und Kostenlimit (optional)",
  "settings.budget.max_call": "Maximale Antwort-Tokens pro Aufruf",
  "settings.budget.run_in": "Limit für Eingabe-Tokens pro Lauf",
  "settings.budget.run_out": "Limit für Ausgabe-Tokens pro Lauf",
  "settings.budget.month_in": "Limit für Eingabe-Tokens pro Monat",
  "settings.budget.month_out": "Limit für Ausgabe-Tokens pro Monat",
  "settings.budget.price_in": "Preis je 1 Million Eingabe-Tokens",
  "settings.budget.price_out": "Preis je 1 Million Ausgabe-Tokens",
  "settings.budget.limit": "Monatliches Kostenlimit",
  "settings.budget.price.hint":
    "In der eigenen Preiseinheit. Leer lassen, um den Preis nicht festzulegen.",
  "settings.budget.limit.hint":
    "Benötigt beide Preise. Leer lassen für kein Kostenlimit.",
  "settings.budget.cta": "Limits speichern",

  // Phase 22 (Plan 22-05): the Schedule card (SET-03; D-10; UI-SPEC S75).
  "settings.schedule.heading": "Zeitplan",
  "settings.schedule.lead":
    "Startet einen Lernlauf automatisch. Die Token- und Kostenlimits gelten weiterhin.",
  "settings.schedule.mode": "Automatisches Lernen",
  "settings.schedule.off": "Aus",
  "settings.schedule.weekly": "Wöchentlich",
  "settings.schedule.weekday": "Wochentag",
  "settings.schedule.time": "Uhrzeit",
  "settings.schedule.when_hint": "Wird bei wöchentlichem Zeitplan verwendet.",
  "settings.schedule.tz_hint":
    "Wird bei wöchentlichem Zeitplan verwendet, in der Zeitzone von Home Assistant ({tz}).",
  "settings.schedule.cta": "Zeitplan speichern",
  "settings.toast.schedule_saved": "Zeitplan gespeichert.",

  // Phase 22 (Plan 22-06): the LLM endpoint card and its probe job (SET-01,
  // SET-02; D-09, D-10, D-15; UI-SPEC S72).
  "settings.llm.heading": "LLM-Endpunkt",
  "settings.llm.lead":
    "Beim Lernen schlägt ein Endpunkt mit OpenAI-kompatibler Schnittstelle Geräte vor. Die alltägliche Erkennung bleibt lokal. Beim Speichern läuft ein kurzer Test mit einem festen Prompt, es werden keine Haushaltsdaten gesendet.",
  "settings.llm.row.endpoint": "Gespeicherter Endpunkt",
  "settings.llm.row.tested": "Letzter erfolgreicher Test",
  "settings.llm.none": "Nicht eingerichtet",
  "settings.llm.untested": "Noch nicht getestet",
  "settings.llm.model_mismatch":
    "Der Endpunkt hat als {model} geantwortet, nicht als das eingestellte Modell.",
  "settings.llm.base_url": "Basis-URL",
  "settings.llm.base_url.hint":
    "Die Adresse aus der Dokumentation des Anbieters, ohne chat/completions am Ende. Nennt sie keine Version wie v1beta, wird /v1 ergänzt. Leer lassen, um das Lernen auszuschalten.",
  "settings.llm.model": "Modell",
  "settings.llm.model.hint": "Die Modell-ID, die der Endpunkt erwartet.",
  "settings.llm.key": "API-Schlüssel",
  "settings.llm.key.set": "Schlüssel gesetzt",
  "settings.llm.key.not_set": "Kein Schlüssel gesetzt",
  "settings.llm.key.hint":
    "Wird geheim gespeichert und nie wieder angezeigt. Feld leer lassen, um den gespeicherten Schlüssel zu behalten.",
  "settings.llm.clear_key": "Gespeicherten API-Schlüssel entfernen",
  "settings.llm.clear_key.hint": "Ein oben eingegebener Schlüssel wird trotzdem verwendet.",
  "settings.llm.cta": "Speichern und testen",
  "settings.llm.pending": "Wird getestet\u2026",
  "settings.llm.testing":
    "Der Endpunkt wird getestet. Das kann einige Minuten dauern.",
  "settings.toast.llm_saved": "Endpunkt gespeichert und getestet.",

  // Phase 22 (Plan 22-06, Task 2): the remove-endpoint state and the typed
  // failures (D-15, D-25; UI-SPEC S72).
  "settings.llm.cta_remove": "Endpunkt entfernen",
  "settings.llm.pending_remove": "Wird entfernt\u2026",
  "settings.llm.remove_notice":
    "Speichern mit leerer Adresse entfernt Endpunkt, Modell und gespeicherten API-Schlüssel und damit die für diesen Endpunkt erteilte Zustimmung.",
  "settings.llm.retype_key":
    "Das Feld für den API-Schlüssel wurde aus Sicherheitsgründen geleert. Den Schlüssel vor dem nächsten Test erneut eingeben.",
  "settings.toast.llm_removed": "Endpunkt entfernt.",
  "settings.refused.invalid_url":
    "Eine http- oder https-Adresse ohne Benutzername, Passwort, Abfrage oder Fragment eingeben.",
  "settings.refused.model_required": "Die Modell-ID eingeben.",
  "settings.refused.invalid_auth":
    "Der Endpunkt hat den API-Schlüssel abgelehnt. Es wurde nichts gespeichert. Einen gültigen Schlüssel eingeben und erneut testen.",
  "settings.refused.cannot_connect":
    "Der Endpunkt war nicht erreichbar. Es wurde nichts gespeichert. Die Adresse prüfen und sicherstellen, dass der Endpunkt läuft, dann erneut versuchen.",
  "settings.refused.model_unusable":
    "Das Modell hat mit keiner unterstützten Methode gültige strukturierte Ausgabe geliefert. Es wurde nichts gespeichert. Die Modell-ID prüfen oder ein Modell mit Unterstützung für strukturierte Ausgabe wählen, dann erneut testen.",
  "settings.refused.already_running":
    "Ein Test dieser Endpunkt-Einstellungen läuft bereits. Abwarten und dann erneut versuchen.",
  "settings.llm.job_conflict":
    "Die Endpunkt-Einstellungen wurden während des Tests an anderer Stelle geändert, daher wurde nichts gespeichert. Die Eingaben bleiben stehen, bis dieser Bereich neu geladen wird.",
  "settings.llm.consent_again_origin":
    "Ein anderes Schema, ein anderer Host oder Port fragt vor dem nächsten Lernlauf erneut nach der Zustimmung.",

  // Phase 22 (Plan 22-08): der Zustimmungsblock, die beiden Hinweise zu
  // zustimmungsrelevanten Änderungen und die umgelenkte no_consent-Aktion.
  "settings.toast.consent_granted": "Zustimmung erteilt.",
  "settings.options.consent_again":
    "Speichern führt dazu, dass vor dem nächsten Lernlauf erneut nach der Zustimmung gefragt wird.",
  "settings.consent.heading": "Zustimmung zum Senden von Daten",
  "settings.consent.none":
    "Zuerst einen Endpunkt einrichten und testen. Die Zustimmung bezieht sich auf den gespeicherten Endpunkt.",
  "settings.consent.chip.needed": "Nicht erteilt",
  "settings.consent.chip.granted": "Erteilt",
  "settings.consent.lead":
    "Beim Lernen werden Zusammenfassungen der Leistungsdaten des Haushalts an diesen Endpunkt gesendet:",
  "settings.consent.granted":
    "Die Zustimmung für diesen Endpunkt und diese Einstellung zu Gerätenamen liegt vor.",
  "settings.consent.row.endpoint": "Endpunkt",
  "settings.consent.row.location": "Standort",
  "settings.consent.local": "Lokales Netzwerk",
  "settings.consent.remote": "Extern",
  "settings.consent.row.transport": "Übertragung",
  "settings.consent.https": "https",
  "settings.consent.http": "http, unverschlüsselt",
  "settings.consent.row.model": "Modell",
  "settings.consent.row.names": "Gerätenamen",
  "settings.consent.names_in": "Enthalten",
  "settings.consent.names_out": "Nicht enthalten",
  "settings.consent.row.size": "Erste Anfrage",
  "settings.consent.size":
    "Etwa {bytes} Byte, bis zu etwa {tokens} Tokens (Schätzung)",
  "settings.consent.sent.1":
    "Statistiken je Gruppe ähnlicher Leistungssprünge: Sprunghöhe, Dauer, Zählungen nach Tageszeit und Wochentag, Energieanteil.",
  "settings.consent.sent.2":
    "Referenzsitzungen von Geräten, die bereits einen eigenen Leistungsmesser haben.",
  "settings.consent.sent.3":
    "Zu jeder Aufnahme: Sprunghöhe, Dauer, Energie, Tageszeit und Wochentag. Die Bezeichnung der Aufnahme nur, wenn Gerätenamen enthalten sind.",
  "settings.consent.sent.4":
    "In Verfeinerungsrunden: wie gut jedes vorgeschlagene Gerät den Trainingszeitraum erklärt hat.",
  "settings.consent.not_sent":
    "Keine Rohwerte, keine Zeitstempel, keine Entitäts-IDs.",
  "settings.consent.masked":
    "Ein Lernlauf kann einen maskierten Validierungsdurchlauf enthalten: dieselbe Art von Zusammenfassungen, nur zur Messung der Genauigkeit auf dieser Installation.",
  "settings.consent.provider":
    "Der Anbieter darf Anfragen gemäß den eigenen Bedingungen speichern.",
  "settings.consent.ask_again":
    "Eine Änderung von Schema, Host oder Port des Endpunkts oder der Einstellung zu Gerätenamen führt zu einer erneuten Nachfrage.",
  "settings.consent.grant": "Zustimmung erteilen",
  "settings.consent.pending": "Wird erteilt\u2026",
  "settings.consent.dirty_reason":
    "Zuerst die Änderungen am Endpunkt speichern oder verwerfen, damit die Zustimmung zum gespeicherten Endpunkt passt.",
  "settings.consent.refused.endpoint_changed":
    "Der Endpunkt oder die Einstellung zu Gerätenamen hat sich geändert. Die Angaben oben sind aktualisiert; prüfen und erneut erteilen.",
  // Siehe en.ts: der geschlossene Code `endpoint_changed` braucht auch den
  // gemeinsamen `settings.refused.*`-Schlüssel (IN-01).
  "settings.refused.endpoint_changed":
    "Der Endpunkt oder die Einstellung zu Gerätenamen hat sich geändert. Die Angaben oben sind aktualisiert; prüfen und erneut erteilen.",

  // Phase 22 (Plan 22-09): die Karte „Leistung je Phase“ und die gemeinsame
  // Auswahlliste (SET-04; D-10, D-24; UI-SPEC S77).
  "settings.choices.truncated":
    "Die Liste ist gekürzt; nicht jeder Sensor wird angezeigt. Für einen anderen „Anderer Sensor“ wählen und seine Entitäts-ID eingeben.",
  "settings.choices.other": "Anderer Sensor (Entitäts-ID eingeben)",
  "settings.choices.entity_id": "Entitäts-ID",
  "settings.choices.entity_id.hint":
    "Die Entitäts-ID eines Leistungssensors, der nicht in der Liste steht.",
  "settings.err.entity_id": "Eine Entitäts-ID eingeben.",
  "settings.refused.not_power_sensor":
    "Das ist kein Leistungssensor. Die Entitäts-ID eines Sensors mit der Geräteklasse Leistung eingeben oder einen aus der Liste wählen.",
  "settings.refused.duplicate_phase":
    "Derselbe Sensor ist mehreren Phasen zugeordnet. Für jede Phase einen anderen Sensor wählen oder die überzähligen auf „Nicht zugeordnet“ setzen.",
  "settings.refused.phase_self_reference":
    "Eigene Sensoren von PowerGuesser lassen sich nicht als Phasenleistung verwenden. Stattdessen einen Sensor wählen, der eine Netzphase misst.",
  "settings.refused.phase_is_source":
    "Dieser Sensor ist bereits eine Quelle oder ein gemessenes Gerät im Energie-Dashboard. Stattdessen einen Sensor wählen, der eine einzelne Netzphase misst.",
  "settings.phases.heading": "Leistung je Phase",
  "settings.phases.lead":
    "Meldet der Zähler die Wirkleistung einzelner Netzphasen, lassen sich eine bis drei davon zuordnen, um Daten je Phase aufzuzeichnen. Brutto- und Restleistung basieren in jedem Fall auf der Gesamtleistung.",
  "settings.phases.l1": "Leistung Phase L1",
  "settings.phases.l2": "Leistung Phase L2",
  "settings.phases.l3": "Leistung Phase L3",
  "settings.phases.none": "Nicht zugeordnet",
  "settings.phases.not_in_list": "{id} (nicht in der Liste)",
  "settings.phases.list_hint": "Es werden nur Leistungssensoren aufgelistet.",
  "settings.phases.grid_sensors":
    "Leistungssensoren am Gerät des Netzzählers: {sensors}",
  "settings.phases.grid_sensors_none":
    "Leistungssensoren am Gerät des Netzzählers: keine gefunden",
  "settings.phases.invert": "Phasenvorzeichen umkehren",
  "settings.phases.invert.desc":
    "Einschalten, wenn die Phasensensoren das umgekehrte Vorzeichen der Netzleistung melden.",
  "settings.phases.check.title": "Phasenprüfung",
  "settings.phases.check.ok":
    "Die zugeordneten Phasen ergeben zusammen {phase} W; die Netzleistung beträgt {grid} W.",
  "settings.phases.check.inverted":
    "Die zugeordneten Phasen ergeben zusammen {phase} W, die Netzleistung beträgt {grid} W. Das sieht nach dem umgekehrten Vorzeichen aus; das Umkehren des Phasenvorzeichens erwägen.",
  "settings.phases.check.mismatch":
    "Die zugeordneten Phasen ergeben zusammen {phase} W, die Netzleistung beträgt {grid} W. Eine Abweichung ist direkt nach einer Laständerung oder bei nur teilweise zugeordneten Phasen zu erwarten. Speichern ist in jedem Fall möglich.",
  "settings.phases.check.skipped":
    "Noch kein Vergleich. Dafür sind mindestens eine zugeordnete Phase und ein aktueller Netzwert nötig.",
  "settings.phases.check.checking": "Wird geprüft\u2026",
  "settings.phases.check.error":
    "Die Prüfung konnte nicht ausgeführt werden ({code}). Speichern ist trotzdem möglich.",
  "settings.phases.check.again": "Erneut prüfen",
  "settings.phases.clear_notice":
    "Speichern ohne zugeordnete Phase entfernt die Zuordnung und die Einstellung zum Vorzeichen.",
  "settings.phases.cta": "Phasen speichern",
  "settings.toast.phases_saved": "Phasenzuordnung gespeichert.",

  // Phase 22 (Plan 22-10): die Karte „Steckdosen-Sitzungen“ (SET-05; UI-SPEC S78).
  "settings.sessions.heading": "Steckdosen-Sitzungen",
  "settings.sessions.lead":
    "Eine Sitzung verwendet den Leistungssensor einer Steckdose als Referenzmessung für einen Kandidaten oder ein Gerät.",
  "settings.sessions.active.heading": "Laufende Sitzungen",
  "settings.sessions.active.empty": "Keine Sitzung läuft.",
  "settings.sessions.started": "Gestartet {when}",
  "settings.sessions.ends": "Geplantes Ende {when}",
  "settings.sessions.target_gone": "Ein Ziel, das nicht mehr existiert",
  "settings.sessions.start.heading": "Sitzung starten",
  "settings.sessions.plug": "Leistungssensor der Steckdose",
  "settings.sessions.target": "Gemessen für",
  "settings.sessions.group.candidates": "Kandidaten",
  "settings.sessions.group.devices": "Bestätigte Geräte",
  "settings.sessions.pick": "Auswählen\u2026",
  "settings.sessions.end_at": "Geplantes Ende (optional)",
  "settings.sessions.end.hint":
    "Datum und Uhrzeit in der Zeitzone von Home Assistant ({tz}). Leer lassen, um die Sitzung von Hand zu beenden.",
  "settings.sessions.cta": "Sitzung starten",
  "settings.sessions.cta.pending": "Wird gestartet\u2026",
  "settings.sessions.reason_pick": "Zuerst einen Leistungssensor und ein Ziel wählen.",
  "settings.toast.session_started": "Sitzung gestartet.",
  "settings.refused.plug_self_reference":
    "Eigene Sensoren von PowerGuesser lassen sich nicht als Steckdose verwenden. Stattdessen den Leistungssensor einer Steckdose wählen.",
  "settings.refused.plug_is_source":
    "Dieser Sensor ist bereits eine Quelle oder ein gemessenes Gerät im Energie-Dashboard und würde doppelt abgezogen. Den Leistungssensor einer anderen Steckdose wählen.",
  "settings.refused.plug_in_session":
    "Diese Steckdose wird bereits von einer laufenden Sitzung verwendet. Zuerst diese Sitzung beenden.",
  "settings.refused.target_gone": "Das verweist auf nichts mehr. Erneut auswählen.",
  "settings.refused.end_date_past":
    "Das geplante Ende muss in der Zukunft liegen. Einen späteren Zeitpunkt wählen oder das Feld leer lassen.",
  "settings.sessions.end": "Sitzung beenden",
  "settings.sessions.end.pending": "Wird beendet\u2026",
  "settings.sessions.end_aria": "Sitzung für {target} beenden",
  "settings.sessions.history.heading": "Frühere Sitzungen",
  "settings.sessions.history.empty": "Keine früheren Sitzungen.",
  "settings.sessions.range": "{start} bis {end}",
  "settings.sessions.truncated": "Es werden nur die neuesten Sitzungen angezeigt.",
  "settings.sessions.reason.user": "Von Hand beendet",
  "settings.sessions.reason.end_date": "Geplantes Ende erreicht",
  "settings.sessions.reason.plug_metered": "Steckdose wurde zur Leistungsquelle",
  "settings.sessions.reason.other": "Beendet",
  "settings.sessions.end_gone":
    "Diese Sitzung war bereits beendet, daher wurde die Liste neu geladen.",
  "settings.toast.session_ended": "Sitzung beendet.",
};
