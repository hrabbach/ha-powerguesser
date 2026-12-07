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
  "chip.similar_dismissed": "Ähnlich zu einem verworfenen Kandidaten",
  "chip.merged": "{n} zusammengeführt",
  "chip.plug_session": "Steckdosen-Sitzung aktiv",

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
  "cap.err.across_gap": "Das Fenster enthält fehlende Leistungsdaten.",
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
    "Noch kein Validierungsbericht. Die Aktion run_validation in Home Assistant ausführen, um einen zu erstellen.",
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
    "Die bisherige Version bleibt erhalten. Wiederherstellen über die Geräteoptionen (Eintrag „Restore an earlier parameter version“).",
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
};
