// The PowerGuesser panel root element and esbuild entry point.
//
// This is the only module the committed bundle needs: it is the entry the
// static route serves, and every component it renders is imported from here,
// each defining itself behind a `customElements.get` guard (no separate index
// module). The types live in lib/api.ts, the version rule in lib/version.ts and
// the pure view rules in lib/ui-state.ts.
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "./styles/tokens.ts";
import { resolveLanguage, t, tn, type Lang } from "./lib/i18n.ts";
import {
  API_VERSION,
  hashFromModuleUrl,
  reloadRequired,
} from "./lib/version.ts";
import {
  cancelCapture,
  captureResidual,
  captureState,
  captureTrace,
  confirmCandidate,
  compareTargets,
  createCapture,
  deleteCapture,
  dismissCandidate,
  errorCode,
  fetchInfo,
  getCandidate,
  getDevice,
  getReport,
  listCandidates,
  listDevices,
  mergeCandidates,
  previewCapture,
  rawCode,
  reassignCapture,
  renameCandidate,
  startCapture,
  stopCapture,
  type CandidateDetail,
  type CandidateRow,
  type CaptureOpen,
  type CaptureResult,
  type CaptureStateAnswer,
  type CaptureTraceAnswer,
  type CompareAnswer,
  type CompareDiff,
  type CompareSide,
  type CompareView,
  type DeviceDetail,
  type HomeAssistant,
  type MergeSource,
  type PanelInfo,
  type PowerguesserInfo,
  type PreviewAnswer,
  type ReportView,
  type ResidualAnswer,
  type Target,
  type TargetKind,
} from "./lib/api.ts";
import {
  createEnabled,
  createOutcome,
  errorKey,
  previewDisabledReason,
  previewKey,
  previewStale,
  shouldPoll,
  startReady,
  type ChosenTarget,
} from "./lib/capture-view.ts";
import {
  actionOutcome,
  actionsDisabled,
  afterAction,
  afterReloadList,
  bannerStack,
  detailOutcome,
  initialSelection,
  listView,
  refreshFailureSurface,
  toastKey,
  type BannerKind,
  type ComparePickRow,
  type DialogKind,
  type ListView,
  type TabId,
} from "./lib/ui-state.ts";
import { session } from "./lib/store.ts";
import type { ResidualRange } from "./lib/chart.ts";
import type { Draft } from "./lib/window-select.ts";
import "./components/pg-icon.ts";
import "./components/pg-banner.ts";
import "./components/pg-button.ts";
import "./components/pg-toolbar.ts";
import "./components/pg-tabs.ts";
import "./components/pg-candidate-list.ts";
import "./components/pg-candidate-detail.ts";
import "./components/pg-devices-tab.ts";
import "./components/pg-capture-tab.ts";
import "./components/pg-capture-delete-dialog.ts";
import "./components/pg-capture-reassign-dialog.ts";
import "./components/pg-rename-dialog.ts";
import "./components/pg-confirm-dialog.ts";
import "./components/pg-merge-dialog.ts";
import "./components/pg-dismiss-dialog.ts";
import "./components/pg-compare-dialog.ts";
import "./components/pg-compare.ts";
import "./components/pg-toast.ts";
import type { PgDialog } from "./components/pg-dialog.ts";
import type { PgToast } from "./components/pg-toast.ts";
import type { PgCandidateDetail } from "./components/pg-candidate-detail.ts";
import type { PgCandidateList } from "./components/pg-candidate-list.ts";
import type { PgDeviceList } from "./components/pg-device-list.ts";
import type { PgCompareDialog } from "./components/pg-compare-dialog.ts";

// A bundle cannot contain its own hash (RESEARCH Pitfall 2): read the hash of
// the bytes actually executing from the `?v=` of the module URL (A-02).
const LOADED_HASH = hashFromModuleUrl(import.meta.url);

// The two-pane breakpoint (UI-SPEC Responsive Contract), matched in JS only to
// decide the initial selection.
const WIDE_MIN_PX = 840;

// The marker put on the pushed history entry for the narrow detail view
// (UI-SPEC Layout, single pane): a popstate with this state returns to the list.
const DETAIL_HISTORY_STATE = { pg: "detail" } as const;

/** The outcome of a list read (review !24 round 3): `ok` committed the server's
 *  list, `failed` committed an error banner/state, `superseded` lost to a newer
 *  read that owns the state. Callers branch on it so a failed or superseded
 *  reload never pops history, moves focus or re-selects as if it had succeeded. */
type ListLoadStatus = "ok" | "failed" | "superseded";

export class PowerguesserPanel extends LitElement {
  static properties = {
    hass: { attribute: false },
    narrow: { type: Boolean },
    route: { attribute: false },
    panel: { attribute: false },
  };

  declare hass: HomeAssistant;
  declare narrow: boolean;
  declare route: unknown;
  declare panel: PanelInfo;

  static styles = [
    tokens,
    css`
      /* The panel root owns the page frame (UI-SPEC Layout): tokens no longer
         paints it, so the root paints --pg-bg and fills the panel's height. */
      :host {
        display: block;
        height: 100%;
        background: var(--pg-bg);
      }

      .banners {
        display: flex;
        flex-direction: column;
        gap: 8px;
        max-width: 1200px;
        margin: 0 auto;
        box-sizing: border-box;
        padding: 8px 16px 0;
      }

      @container (min-width: 600px) {
        .banners {
          padding-inline: 24px;
        }
      }

      .body {
        display: block;
        container-type: inline-size;
      }

      .content {
        box-sizing: border-box;
        margin: 0 auto;
        max-width: 1200px;
        padding: 16px;
      }

      @container (min-width: 600px) {
        .content {
          padding: 24px;
        }
      }

      @container (min-width: 840px) {
        .content.two-pane {
          display: grid;
          grid-template-columns: 360px minmax(0, 1fr);
          gap: 24px;
          align-items: start;
        }

        .content.two-pane .list-pane {
          position: sticky;
          top: 24px;
          /* The extra 48 px is the tab strip (D-14); Phase 10's value had none. */
          max-height: calc(100dvh - 56px - 48px - 48px);
          overflow-y: auto;
        }
      }

      .state {
        padding: 48px 0;
        text-align: center;
      }

      .state-body {
        max-width: 40em;
        margin: 8px auto 0;
        color: var(--pg-text-2);
      }

      .skeleton {
        display: flex;
        flex-direction: column;
        gap: 4px;
      }

      .skeleton-row {
        height: 64px;
        border-radius: 4px;
        background: var(--pg-chip);
      }

      .detail-placeholder {
        height: 64px;
        border-radius: 4px;
        background: var(--pg-chip);
      }

      .detail-error {
        display: flex;
        flex-direction: column;
        align-items: flex-start;
        gap: 8px;
        color: var(--pg-text);
      }

      .visually-hidden {
        position: absolute;
        width: 1px;
        height: 1px;
        margin: -1px;
        padding: 0;
        border: 0;
        clip: rect(0 0 0 0);
        clip-path: inset(50%);
        overflow: hidden;
        white-space: nowrap;
      }
    `,
  ];

  private _info: PowerguesserInfo | null = null;
  private _rows: CandidateRow[] | null = null;
  private _total = 0;
  private _truncated = false;
  private _orphanCount = 0;
  private _loading = false;
  private _error: string | null = null;
  private _selected: string | null = null;
  private _wide = false;
  private _requested = false;
  private _wasConnected = false;
  private _observer: ResizeObserver | null = null;
  private _lang: Lang = "en";
  private _detail: CandidateDetail | null = null;
  private _detailLoading = false;
  private _detailError: string | null = null;
  // The id whose detail read is in flight or has settled; guards repeated reads
  // and lets a refresh force a fresh read of the same candidate.
  private _detailRequestedFor: string | null = null;
  // Which action dialog is open ("rename", "confirm", "merge" or "dismiss"),
  // whether its request is in flight, and the typed alert shown above its footer
  // (null on success, on a field error and on a gate refusal).
  private _dialog: DialogKind | null = null;
  private _dialogPending = false;
  private _dialogError: string | null = null;
  // The candidate the open dialog acts on, captured when it opens: a reload can
  // clear `_detail` while the dialog is open, so the submit must not read the
  // live detail or it silently no-ops (review !24 round 3).
  private _dialogTarget: CandidateRow | null = null;
  // The typed code of a failed refresh or Check again shown as the danger
  // action-error banner (UI-SPEC Banners); null when there is nothing to show.
  private _actionError: string | null = null;
  // The list ids and the acted-on id captured when an action starts, so the
  // post-action selection follows the UI-SPEC Selection and focus rule.
  private _actionPreviousIds: string[] = [];
  private _actionRemovedId = "";
  // True while the narrow detail view has pushed a history entry; the back
  // arrow and the post-action return pop it only then, so history.back() can
  // never leave the panel (10-06 shipped the pushState path).
  private _pushedHistory = false;
  // A monotonic counter for list reads: only the latest request commits
  // `_rows`/`_selected`/`_total`, so an older overlapping refresh that resolves
  // later cannot overwrite a newer one (review !24).
  private _listRequestSeq = 0;
  // The same monotonic guard for info reads: `_info` alone drives the
  // reload-required banner, so only the latest response may commit it
  // (review !24).
  private _infoRequestSeq = 0;
  // The same monotonic guard for detail reads (review !24 round 3): two reads
  // for the same id can overlap when `_loadList(true)` resets
  // `_detailRequestedFor` and re-triggers `_ensureDetail`, and the old
  // `_selected === id` guard passes for both, so only the latest may commit
  // `_detail` and clear `_detailLoading`/`_detailError`.
  private _detailRequestSeq = 0;
  // The active tab (D-14): component state only, no URL, hash or route, so the
  // `{ pg: detail }` entry stays the only pushed history entry.
  private _tab: TabId = "review";
  // The Devices tab's selection: the narrow detail view opens the SAME pushed
  // entry the Review detail uses (D-14).
  private _devSelected: string | null = null;
  // A monotonic guard for device-list reads: only the latest may commit
  // `session.devices` (the review !24 request-sequencing pattern).
  private _devRequestSeq = 0;
  // The Devices tab's detail read state (mirrors the Review detail, D-14).
  private _devDetail: DeviceDetail | null = null;
  private _devDetailLoading = false;
  private _devDetailError: string | null = null;
  private _devDetailRequestedFor: string | null = null;
  private _devDetailRequestSeq = 0;
  // True while a device conflict (a vanished device on refresh) rides the
  // Phase 10 conflict banner (S13 stale).
  private _devConflict = false;
  // The Devices tab's validation report (D-17) and its read state.
  private _report: ReportView | null = null;
  private _reportLoading = false;
  private _reportError: string | null = null;
  private _reportRequestSeq = 0;
  // Compare (D-12, D-14): the picker's opener and the active comparison.
  private _compareOpener: ComparePickRow | null = null;
  private _compareA: ComparePickRow | null = null;
  private _compareB: ComparePickRow | null = null;
  private _compareData: CompareAnswer | null = null;
  private _compareLoading = false;
  private _compareError: string | null = null;
  private _compareRequestSeq = 0;
  // Capture tab (PANEL-04, D-14): the server-mirrored capture state, its read
  // status, the in-flight action, the resolved action-error text and the 10 s
  // poll while resolving.
  private _capture: CaptureStateAnswer | null = null;
  private _captureLoading = false;
  private _captureError: string | null = null;
  private _capturePending: "start" | "stop" | null = null;
  private _captureActionError: string | null = null;
  private _captureTargetGone = false;
  private _captureRequestSeq = 0;
  private _capturePoll: number | null = null;
  private _captureVisible = true;
  // The latest settled capture's trace (S8) and its read status.
  private _captureTrace: CaptureTraceAnswer | null = null;
  private _captureTraceLoading = false;
  private _captureTraceFor: string | null = null;
  private _captureTraceSeq = 0;
  // The open capture dialog (S11) and its in-flight/error state.
  private _captureDialog: "capdel" | "capre" | null = null;
  private _captureDialogPending = false;
  private _captureDialogError: string | null = null;
  // The residual chart's read state (S9); the view itself lives in session.residual.
  private _residualLoading = false;
  private _residualError: string | null = null;
  private _residualSeq = 0;
  // The capture preview/create request guards and the conflict flag (S8 preview).
  private _previewSeq = 0;
  private _captureConflict = false;
  private _previewErrCode: string | null = null;

  /** Install the popstate listener and the wide-layout ResizeObserver. Idempotent:
   *  Home Assistant detaches and re-attaches the panel element, and every
   *  re-attach must re-install the listeners without registering them twice
   *  (review !24). At the first `connectedCallback` the render root is still
   *  empty, and `render()` returns `nothing` until `hass` is set, so `.body` may
   *  not exist yet either: `updated()` retries this once `.body` first appears,
   *  and the `if (this._observer) return;` guard keeps it from double-observing. */
  private _setupPanel(): void {
    window.addEventListener("popstate", this._onPopState);
    document.addEventListener("visibilitychange", this._onVisibility);
    const body = this.renderRoot.querySelector(".body") as HTMLElement | null;
    if (this._observer) {
      return;
    }
    if (body && typeof ResizeObserver !== "undefined") {
      this._setWide(body.getBoundingClientRect().width >= WIDE_MIN_PX);
      this._observer = new ResizeObserver((entries) => {
        const width = entries[0]?.contentRect.width ?? 0;
        this._setWide(width >= WIDE_MIN_PX);
      });
      this._observer.observe(body);
    }
  }

  private _teardownPanel(): void {
    this._observer?.disconnect();
    this._observer = null;
    window.removeEventListener("popstate", this._onPopState);
    document.removeEventListener("visibilitychange", this._onVisibility);
    this._stopCapturePoll();
  }

  connectedCallback(): void {
    super.connectedCallback();
    this._setupPanel();
  }

  protected firstUpdated(): void {
    this._setupPanel();
  }

  protected updated(): void {
    // `render()` returns `nothing` until `hass` is set, so `.body` may be absent
    // at both `connectedCallback` and `firstUpdated`; retrying here installs the
    // observer once `.body` first appears. `_setupPanel` never double-registers
    // (review !24).
    this._setupPanel();
    // The native datetime-local calendar glyph follows the element's
    // color-scheme, which Home Assistant leaves at `normal` on the page, so the
    // glyph would follow the OS and vanish on a mismatched input (HA dark with
    // the OS light: a dark glyph on the dark field). Set the color-scheme on the
    // panel host from the HA theme; it inherits into the shadow inputs, so the
    // glyph follows the HA theme and stays visible (UI-SPEC Verification row 27).
    // The mock-hass dev page has no `themes` and sets the root color-scheme
    // itself, so an absent `darkMode` leaves the host's inherited value alone.
    const darkMode = this.hass?.themes?.darkMode;
    if (typeof darkMode === "boolean") {
      const scheme = darkMode ? "dark" : "light";
      if (this.style.colorScheme !== scheme) {
        this.style.colorScheme = scheme;
      }
    }
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    this._teardownPanel();
  }

  /** The narrow detail view's pushed history entry is popped: return to the list.
   *  Only a pop of this panel's own detail entry may clear the selection: an
   *  unrelated Home Assistant shell navigation, or a wide/two-pane panel that
   *  never pushed, must not (review !24). The push writes
   *  `DETAIL_HISTORY_STATE = { pg: "detail" }`; the pop that returns from it
   *  reports the entry popped *to* (not from), so `_pushedHistory` covers that
   *  direction too. */
  private _onPopState = (event: PopStateEvent): void => {
    if (event.state?.pg !== "detail" && !this._pushedHistory) {
      return;
    }
    this._pushedHistory = false;
    // Compare never pushes its own entry (D-14): a pop from compare returns to
    // the list, so the compare mode is left here too.
    if (this._compareA !== null) {
      this._closeCompare();
    }
    // Whichever tab had the open narrow detail clears with the pop: the Review
    // candidate selection and/or the Devices selection (D-14). Only one is
    // active at a time in the narrow layout, so clearing both is exact.
    let changed = false;
    if (this._devSelected !== null) {
      this._clearDeviceDetail();
      this._devSelected = null;
      changed = true;
    }
    if (this._selected !== null) {
      this._clearDetail();
      this._selected = null;
      changed = true;
    }
    if (changed) {
      this.requestUpdate();
    }
  };

  /** Clear the detail and its read state, and drop the pushed-entry flag.
   *
   *  `_pushedHistory` must be true only while the narrow detail view is
   *  showing, so any clear that is not a real pop drops it: otherwise a later,
   *  unrelated shell/browser pop is treated as the panel's own and clears a
   *  selection that is no longer the narrow detail (review !24). A caller that
   *  means to pop an entry captures the flag before clearing. */
  private _clearDetail(): void {
    this._detail = null;
    this._detailLoading = false;
    this._detailError = null;
    this._detailRequestedFor = null;
    this._pushedHistory = false;
  }

  private _setWide(wide: boolean): void {
    if (wide === this._wide) {
      return;
    }
    this._wide = wide;
    if (wide) {
      // The two-pane layout does not use the narrow detail view's pushed entry.
      // Drop the flag without popping, so a later unrelated shell/browser pop
      // is not treated as ours and cannot clear the wide selection (review !24).
      this._pushedHistory = false;
      // Entering the two-pane layout selects the first row when none is.
      if (this._selected === null && this._rows && this._rows.length > 0) {
        this._selected = this._rows[0].signature_id;
        this._ensureDetail();
      }
      // The Devices tab auto-selects its first row on wide too (UI-SPEC S12
      // zero-one-many).
      const devRows = session.devices.rows;
      if (this._devSelected === null && devRows && devRows.length > 0) {
        this._devSelected = devRows[0].uuid;
        this._ensureDeviceDetail();
      }
    } else {
      // Leaving the two-pane layout drops the selection back to the list;
      // `_clearDetail` also drops the pushed-entry flag.
      this._clearDetail();
      this._selected = null;
      this._clearDeviceDetail();
      this._devSelected = null;
    }
    this.requestUpdate();
  }

  protected willUpdate(changed: Map<PropertyKey, unknown>): void {
    if (changed.has("hass") && this.hass) {
      this._lang = resolveLanguage(this.hass.language);
      this.setAttribute("lang", this._lang);
      // The cards read `hass` from the session store, so none needs a `hass` prop.
      session.hass = this.hass;

      const connected = this.hass.connected === true;
      if (!this._requested) {
        // On the first hass assignment, ask the server once.
        this._requested = true;
        void this._loadInfo();
        void this._loadList();
        void this._loadDevices();
        void this._loadReport();
        void this._loadCapture();
        void this._loadResidual();
      } else if (connected && !this._wasConnected) {
        // Again when the connection comes back after a drop (D-09).
        void this._loadInfo();
        void this._loadList();
        void this._loadDevices();
        void this._loadReport();
        void this._loadCapture();
        void this._loadResidual();
      }
      this._wasConnected = connected;
    }
  }

  private async _loadInfo(): Promise<void> {
    // Only the latest info read may commit `_info`. The reload-required banner
    // is derived from `_info` alone, so an older overlapping reconnect/refresh
    // response that resolves later must not overwrite a newer one, and every
    // commit must schedule a render or the banner waits for an unrelated update
    // (review !24).
    const seq = ++this._infoRequestSeq;
    try {
      const info = await fetchInfo(this.hass);
      if (seq !== this._infoRequestSeq) {
        return;
      }
      this._info = info;
    } catch {
      if (seq !== this._infoRequestSeq) {
        return;
      }
      this._info = null;
    }
    this.requestUpdate();
  }

  private async _loadList(forceDetail = false): Promise<ListLoadStatus> {
    // Only the latest list read may commit state: an older overlapping refresh
    // that resolves later must not overwrite a newer one (review !24).
    const seq = ++this._listRequestSeq;
    // A refresh keeps the old rows visible: rows stay, only the busy flag rises.
    this._loading = true;
    this._error = null;
    // The next refresh clears a stale action-error banner (UI-SPEC Banners).
    this._actionError = null;
    this.requestUpdate();
    try {
      const list = await listCandidates(this.hass);
      if (seq !== this._listRequestSeq) {
        return "superseded";
      }
      const ids = list.candidates.map((row) => row.signature_id);
      if (this._rows === null) {
        // The first load: the two-pane layout selects the first row.
        this._selected = initialSelection(ids, this._wide);
      } else {
        // A reload keeps the selection only while it is still listed (D-10).
        this._selected = afterReloadList(this._selected, ids, this._wide).select;
      }
      this._rows = list.candidates;
      this._total = list.total;
      this._truncated = list.truncated;
      this._orphanCount = list.orphan_count;
      if (this._selected === null) {
        this._clearDetail();
      } else {
        if (
          this._detail !== null &&
          this._detail.candidate.signature_id !== this._selected
        ) {
          // The reload kept a selection that is no longer the loaded detail's
          // candidate (the old row vanished and `afterReloadList` picked the
          // first row): drop the stale detail and its error so the pane shows
          // the loading state, never the wrong candidate, and no action can
          // target the no-longer-listed candidate (review !24 round 3).
          this._detail = null;
          this._detailError = null;
          this._detailRequestedFor = null;
        }
        if (forceDetail) {
          this._detailRequestedFor = null;
        }
        this._ensureDetail();
      }
      return "ok";
    } catch (err) {
      if (seq !== this._listRequestSeq) {
        return "superseded";
      }
      const code = errorCode(err);
      // With a list already shown the rows stay visible and the failure is the
      // action-error banner; with no list yet the list error state applies.
      if (refreshFailureSurface(this._rows !== null) === "action_error_banner") {
        this._actionError = code;
      } else {
        this._error = code;
      }
      return "failed";
    } finally {
      // The latest request owns the busy flag; a stale one leaves it to its
      // successor rather than clearing it early (review !24).
      if (seq === this._listRequestSeq) {
        this._loading = false;
        this.requestUpdate();
      }
    }
  }

  /** Load the selected candidate's detail unless a read for it is already in
   *  flight or settled; a refresh forces a fresh read of the same candidate. */
  private _ensureDetail(): void {
    const id = this._selected;
    if (id === null || this._detailRequestedFor === id) {
      return;
    }
    this._detailRequestedFor = id;
    void this._loadDetail(id);
  }

  private async _loadDetail(id: string): Promise<void> {
    // Only the latest detail read may commit: `_loadList(true)` resets
    // `_detailRequestedFor` and re-triggers `_ensureDetail`, so two reads for
    // the same id can be in flight and the `_selected === id` guard passes for
    // both; without this the stale response could overwrite `_detail` with
    // outdated evidence and a stale `expect` token (review !24 round 3).
    const seq = ++this._detailRequestSeq;
    this._detailLoading = true;
    this._detailError = null;
    this.requestUpdate();
    try {
      const detail = await getCandidate(this.hass, id);
      if (seq !== this._detailRequestSeq) {
        return;
      }
      if (this._selected === id) {
        this._detail = detail;
        this._actionError = null;
      }
    } catch (err) {
      if (seq !== this._detailRequestSeq) {
        return;
      }
      // A refresh races the user: only a failure for the still-selected
      // candidate raises the banner or error (a stale rejection is dropped).
      if (this._selected === id) {
        const code = rawCode(err);
        if (code === "conflict") {
          // A vanished or changed candidate is the conflict banner (D-10).
          this._detailError = code;
        } else if (this._detail !== null) {
          // Check again over a shown detail: keep it and banner the failure.
          this._actionError = code;
        } else {
          this._detailError = code;
        }
      }
    } finally {
      // Only the latest read clears the busy flag: an earlier overlapping read
      // that resolves later must leave `_detailLoading` to its successor, or
      // the still-in-flight latest read loses its busy state (review !24
      // round 3).
      if (seq === this._detailRequestSeq) {
        this._detailLoading = false;
        this.requestUpdate();
      }
    }
  }

  /** Load the confirmed-device list into the session (PANEL-05, D-15).
   *
   *  Read-only and sequence-guarded like the review list: only the latest read
   *  commits `session.devices`, and a refresh keeps the old rows visible (the
   *  new state keeps `rows` while `loading` is true). The devices load at start,
   *  on reconnect and on a Devices-tab refresh. */
  private async _loadDevices(): Promise<void> {
    const seq = ++this._devRequestSeq;
    const hadRows = session.devices.rows !== null;
    session.devices = { rows: session.devices.rows, loading: true, error: null };
    this.requestUpdate();
    try {
      const list = await listDevices(this.hass);
      if (seq !== this._devRequestSeq) {
        return;
      }
      const ids = list.devices.map((row) => row.uuid);
      const previousSelected = this._devSelected;
      if (!hadRows) {
        // The first load: the two-pane layout selects the first row.
        this._devSelected = initialSelection(ids, this._wide);
      } else if (this._devSelected !== null) {
        // A reload keeps the selection only while it is still listed.
        this._devSelected = afterReloadList(this._devSelected, ids, this._wide).select;
      }
      session.devices = { rows: list.devices, loading: false, error: null };
      if (this._devSelected === null) {
        this._clearDeviceDetail();
      } else if (this._tab === "devices") {
        this._ensureDeviceDetail();
      }
      // A reload that dropped or replaced the selection took the open detail —
      // and the keyboard focus inside it — away: move focus to the new row or
      // the list heading, mirroring the Review tab (UI-SPEC S13, review !26).
      if (
        hadRows &&
        previousSelected !== null &&
        previousSelected !== this._devSelected
      ) {
        void this.updateComplete.then(() => this._focusDeviceList());
      }
    } catch (err) {
      if (seq !== this._devRequestSeq) {
        return;
      }
      session.devices = {
        rows: session.devices.rows,
        loading: false,
        error: errorCode(err),
      };
    }
    this.requestUpdate();
  }

  /** Load the latest run_validation report (D-17). Only the latest read commits;
   *  a refresh keeps the old content under aria-busy. */
  private async _loadReport(): Promise<void> {
    const seq = ++this._reportRequestSeq;
    this._reportLoading = true;
    this._reportError = null;
    this.requestUpdate();
    try {
      const report = await getReport(this.hass);
      if (seq !== this._reportRequestSeq) {
        return;
      }
      this._report = report;
    } catch (err) {
      if (seq !== this._reportRequestSeq) {
        return;
      }
      this._reportError = errorCode(err);
    } finally {
      if (seq === this._reportRequestSeq) {
        this._reportLoading = false;
        this.requestUpdate();
      }
    }
  }

  // --- Compare (D-12, D-13, D-14) ------------------------------------------

  /** The compare picker's rows for the candidate list. */
  private _candidatePicks(): ComparePickRow[] {
    return (this._rows ?? []).map((row) => ({
      kind: "candidate",
      id: row.signature_id,
      name: row.name,
      type: row.kind === "program" ? "program" : "switched",
    }));
  }

  /** The compare picker's rows for the confirmed devices. */
  private _devicePicks(): ComparePickRow[] {
    return (session.devices.rows ?? []).map((row) => ({
      kind: "device",
      id: row.uuid,
      name: row.name,
      type: row.kind === "program" ? "program" : "switched",
    }));
  }

  private _pickFor(target: Target): ComparePickRow | null {
    const all = [...this._candidatePicks(), ...this._devicePicks()];
    return (
      all.find((row) => row.kind === target.kind && row.id === target.id) ?? null
    );
  }

  private _compareDialogEl(): PgCompareDialog | null {
    return this.renderRoot.querySelector("pg-compare-dialog") as PgCompareDialog | null;
  }

  /** Open the Compare picker for the item under view (S4). */
  private _openCompare = (opener: ComparePickRow): void => {
    this._compareOpener = opener;
    this.requestUpdate();
    void this.updateComplete.then(() => this._compareDialogEl()?.open());
  };

  /** Open the Compare picker from whichever detail is on screen. */
  private _onCompareAction = (): void => {
    if (this._tab === "devices") {
      const device = this._devDetail?.device;
      if (!device) {
        return;
      }
      this._openCompare({
        kind: "device",
        id: device.uuid,
        name: device.name,
        type: device.kind === "program" ? "program" : "switched",
      });
      return;
    }
    const candidate = this._detail?.candidate;
    if (!candidate) {
      return;
    }
    this._openCompare({
      kind: "candidate",
      id: candidate.signature_id,
      name: candidate.name,
      type: candidate.kind === "program" ? "program" : "switched",
    });
  };

  private _onCompareCancel = (): void => {
    this._compareOpener = null;
    this.requestUpdate();
  };

  private _onCompareSubmit = (event: Event): void => {
    const choice = (event as CustomEvent<{ choice: Target | null }>).detail?.choice;
    const opener = this._compareOpener;
    const dialog = this._compareDialogEl();
    this._compareOpener = null;
    const pick = choice ? this._pickFor(choice) : null;
    if (opener === null || pick === null) {
      this.requestUpdate();
      void this.updateComplete.then(() => dialog?.close());
      return;
    }
    this._compareA = opener;
    this._compareB = pick;
    this._compareData = null;
    this._compareError = null;
    this._compareLoading = true;
    this.requestUpdate();
    void this.updateComplete.then(async () => {
      dialog?.close();
      await this._loadCompare();
    });
  };

  /** Re-read both sides of the comparison (the Refresh / Try again path). */
  private _onCompareReread = (): void => {
    void this._loadCompare();
  };

  private _onCompareChange = (): void => {
    if (this._compareA !== null) {
      this._openCompare(this._compareA);
    }
  };

  private _onCloseCompare = (): void => {
    this._closeCompare();
    this.requestUpdate();
  };

  private async _loadCompare(): Promise<void> {
    const a = this._compareA;
    const b = this._compareB;
    if (a === null || b === null) {
      return;
    }
    const seq = ++this._compareRequestSeq;
    this._compareLoading = true;
    this._compareError = null;
    this.requestUpdate();
    try {
      const answer = await compareTargets(
        this.hass,
        { kind: a.kind, id: a.id },
        { kind: b.kind, id: b.id },
      );
      if (seq !== this._compareRequestSeq) {
        return;
      }
      this._compareData = answer;
    } catch (err) {
      if (seq !== this._compareRequestSeq) {
        return;
      }
      const code = rawCode(err);
      if (code === "conflict") {
        // A replaced target rides the Phase 10 conflict banner and leaves the
        // view (UI-SPEC S5 stale/conflict).
        this._closeCompare();
        if (this._tab === "devices") {
          this._devConflict = true;
        } else {
          this._detailError = "conflict";
        }
      } else {
        this._compareError = code;
      }
    } finally {
      if (seq === this._compareRequestSeq) {
        this._compareLoading = false;
        this.requestUpdate();
      }
    }
  }

  private _closeCompare(): void {
    this._compareOpener = null;
    this._compareA = null;
    this._compareB = null;
    this._compareData = null;
    this._compareLoading = false;
    this._compareError = null;
  }

  /** A side stub (name/kind/type only) so card 1 renders before the answer (S5 loading). */
  private _stubSide(pick: ComparePickRow): CompareSide {
    return {
      kind: pick.kind,
      id: pick.id,
      name: pick.name,
      type: pick.type,
      state: "",
      n_runs: null,
      step_w: null,
      dur_s: null,
      wh_per_run: null,
      wh_per_day: null,
      runs_per_day: null,
      gap_s: null,
      tod: null,
      weekdays: [],
      trace: null,
    };
  }

  /** The current comparison state, or null when not comparing. */
  private _compareView(): CompareView | null {
    if (this._compareA === null || this._compareB === null) {
      return null;
    }
    return {
      a: this._compareData?.a ?? this._stubSide(this._compareA),
      b: this._compareData?.b ?? this._stubSide(this._compareB),
      diff: this._compareData?.diff ?? null,
      stepComparable: this._compareData?.step_comparable ?? true,
      loading: this._compareLoading,
      error: this._compareError,
    };
  }

  private get _comparing(): boolean {
    return this._compareA !== null;
  }

  // --- Capture tab (PANEL-04; D-03, D-14) ---------------------------------

  /** The server's open capture state, or the newest terminal failure, else "idle".
   *
   *  The S7 card mirrors the open capture; when none is open it shows a terminal
   *  failure (failed/cancelled/interrupted) so its state word and sentence reach
   *  the card (UI-SPEC S7). A successful done capture is shown by the S8 card. */
  private _captureStateValue(): string {
    if (this._capture?.open) {
      return this._capture.open.state;
    }
    const latest = this._capture?.latest;
    if (
      latest &&
      (latest.state === "failed" ||
        latest.state === "cancelled" ||
        latest.state === "interrupted")
    ) {
      return latest.state;
    }
    return "idle";
  }

  /** Whether the S7 Start button may be pressed (a target is chosen, no capture
   *  is open; a new device needs a typed name). */
  private _captureCanStart(): boolean {
    return (
      this._capture?.open == null &&
      startReady(session.capture.target, session.capture.newName)
    );
  }

  /** Re-read the Capture tab's state, mirroring the server whichever surface
   *  opened the capture (owner Q3). Only the latest read commits. */
  private async _loadCapture(): Promise<void> {
    const seq = ++this._captureRequestSeq;
    this._captureLoading = true;
    this._captureError = null;
    this.requestUpdate();
    try {
      const answer = await captureState(this.hass);
      if (seq !== this._captureRequestSeq) {
        return;
      }
      this._capture = answer;
      this._captureConflict = false;
      this._reconcileCaptureTarget(answer);
      this._loadCaptureTrace();
    } catch (err) {
      if (seq !== this._captureRequestSeq) {
        return;
      }
      this._captureError = errorCode(err);
    } finally {
      if (seq === this._captureRequestSeq) {
        this._captureLoading = false;
        this.requestUpdate();
        this._scheduleCapturePoll();
      }
    }
  }

  /** A chosen target that the server no longer lists reverts to the placeholder
   *  with cap.err.target (S6 target-no-longer-exists). */
  private _reconcileCaptureTarget(answer: CaptureStateAnswer): void {
    const chosen = session.capture.target;
    if (chosen === null || chosen.kind === "new_device") {
      this._captureTargetGone = false;
      return;
    }
    const pool =
      chosen.kind === "candidate" ? answer.targets.candidates : answer.targets.devices;
    if (pool.some((option) => option.id === chosen.id)) {
      this._captureTargetGone = false;
      return;
    }
    session.capture.target = null;
    this._captureTargetGone = true;
  }

  /** Read the newest terminal capture's trace once per capture (S8). */
  private _loadCaptureTrace(): void {
    const latest = this._capture?.latest ?? null;
    const hasPair =
      latest !== null && latest.rise_ms !== null && latest.fall_ms !== null;
    if (!hasPair || latest === null) {
      this._captureTrace = null;
      this._captureTraceFor = null;
      this._captureTraceLoading = false;
      return;
    }
    const id = latest.capture_id ?? "";
    if (id === "") {
      // A paired capture with no id must not keep the previously loaded trace
      // of a DIFFERENT capture on screen (review !26).
      this._captureTrace = null;
      this._captureTraceFor = null;
      return;
    }
    if (id === this._captureTraceFor) {
      return;
    }
    this._captureTraceFor = id;
    const seq = ++this._captureTraceSeq;
    this._captureTraceLoading = true;
    this.requestUpdate();
    void captureTrace(this.hass, id)
      .then((answer) => {
        if (seq !== this._captureTraceSeq) {
          return;
        }
        this._captureTrace = answer;
      })
      .catch(() => {
        if (seq !== this._captureTraceSeq) {
          return;
        }
        // Surface the failure as the card's typed error state and unlatch the
        // id: the next capture-state reload retries the read instead of
        // leaving the S8 card empty for this capture forever (review !26).
        this._captureTrace = { ok: true, state: "error", trace: null };
        this._captureTraceFor = null;
      })
      .finally(() => {
        if (seq === this._captureTraceSeq) {
          this._captureTraceLoading = false;
          this.requestUpdate();
        }
      });
  }

  /** Re-read capture/state on a 10 s timer only while resolving, connected and
   *  visible (UI-SPEC S7). */
  private _scheduleCapturePoll(): void {
    this._stopCapturePoll();
    if (
      !shouldPoll(
        this._capture?.open?.state ?? null,
        this.hass.connected === true,
        this._captureVisible,
      )
    ) {
      return;
    }
    this._capturePoll = window.setTimeout(() => {
      this._capturePoll = null;
      void this._loadCapture();
    }, 10_000);
  }

  private _stopCapturePoll(): void {
    if (this._capturePoll !== null) {
      window.clearTimeout(this._capturePoll);
      this._capturePoll = null;
    }
  }

  /** Read the residual chart's window (S9). The view (range + end) lives in the
   *  session, so a reload re-reads the same window; only the latest read commits. */
  private async _loadResidual(): Promise<void> {
    const view = session.residual;
    const seq = ++this._residualSeq;
    this._residualLoading = true;
    this._residualError = null;
    this.requestUpdate();
    try {
      const answer = await captureResidual(
        this.hass,
        view.rangeS,
        view.endMs ?? undefined,
      );
      if (seq !== this._residualSeq) {
        return;
      }
      if (answer.state === "error") {
        // A locked/corrupt buffer answers a typed error state, not a rejected
        // promise: same error box and retry as a failed read, and the last
        // good answer stays on screen.
        this._residualError = "unknown";
        return;
      }
      session.residual = { ...view, answer };
    } catch (err) {
      if (seq !== this._residualSeq) {
        return;
      }
      this._residualError = errorCode(err);
    } finally {
      if (seq === this._residualSeq) {
        this._residualLoading = false;
        this.requestUpdate();
      }
    }
  }

  /** A range change (S9): back to the newest page of the new range. */
  private _onResidualRange = (event: Event): void => {
    const rangeS = Number((event as CustomEvent<number>).detail) as ResidualRange;
    if (!Number.isFinite(rangeS) || rangeS === session.residual.rangeS) {
      return;
    }
    session.residual = { rangeS, endMs: null, answer: session.residual.answer };
    void this._loadResidual();
  };

  /** Earlier / Later paging (S9): a full range step; at or past now it is the
   *  newest page (end null). */
  private _onResidualPage = (event: Event): void => {
    const endMs = Number((event as CustomEvent<number>).detail);
    if (!Number.isFinite(endMs)) {
      return;
    }
    session.residual = {
      ...session.residual,
      endMs: endMs >= Date.now() ? null : endMs,
    };
    void this._loadResidual();
  };

  /** A tap on the plot at 24 h / 7 d zooms to a 6 h view centred there (D-07). */
  private _onResidualZoom = (event: Event): void => {
    const endMs = Number((event as CustomEvent<number>).detail);
    if (!Number.isFinite(endMs)) {
      return;
    }
    session.residual = {
      rangeS: 21600,
      endMs: endMs >= Date.now() ? null : endMs,
      answer: session.residual.answer,
    };
    void this._loadResidual();
  };

  private _onResidualRetry = (): void => {
    void this._loadResidual();
  };

  /** A new draft from the window selection (S10). The draft lives in the session
   *  so a tab switch or a remount keeps it. */
  private _onDraft = (event: Event): void => {
    session.draft = (event as CustomEvent<Draft | null>).detail;
    this.requestUpdate();
  };

  /** A typed edge outside the view pans the chart (same range, S10). */
  private _onDraftPan = (event: Event): void => {
    const endMs = Number((event as CustomEvent<number>).detail);
    if (!Number.isFinite(endMs)) {
      return;
    }
    session.residual = {
      ...session.residual,
      endMs: endMs >= Date.now() ? null : endMs,
    };
    void this._loadResidual();
  };

  // --- S8 preview / Create flow (D-01, D-02) ------------------------------

  /** The request key of the current draft and target (S8 stale comparison). */
  private _currentPreviewKey(): string {
    return previewKey(session.draft, session.capture.target);
  }

  /** True while a preview is on screen but its request no longer matches. */
  private _previewStale(): boolean {
    return previewStale(session.capture.previewKey, this._currentPreviewKey());
  }

  /** The Preview button's disabled reason text, or null when it may run. */
  private _previewReasonText(): string | null {
    const key = previewDisabledReason(
      session.capture.target,
      session.draft,
      this.hass.connected === true,
    );
    return key === null ? null : t(this._lang, key);
  }

  /** Whether Create may be pressed for the shown preview. */
  private _createReady(): boolean {
    return createEnabled(
      session.capture.preview?.verdict ?? null,
      this._previewStale(),
      session.capture.creating,
      this.hass.connected === true,
      session.capture.target,
      session.capture.newName,
    );
  }

  /** The display name a capture's success toast and block use. */
  private _captureTargetName(target: ChosenTarget | null): string {
    if (target === null) {
      return t(this._lang, "candidate.unnamed");
    }
    if (target.kind === "new_device") {
      return session.capture.newName || t(this._lang, "candidate.unnamed");
    }
    const pool =
      target.kind === "candidate"
        ? this._capture?.targets.candidates
        : this._capture?.targets.devices;
    return pool?.find((option) => option.id === target.id)?.name ?? t(this._lang, "candidate.unnamed");
  }

  private _onPreview = (): void => {
    void this._runPreview();
  };

  /** One read-only dry-run (S8 preview): a primary refuses to run twice while a
   *  request is in flight; a conflict rides the Phase 10 banner and reloads the
   *  target list. */
  private async _runPreview(): Promise<void> {
    const target = session.capture.target;
    const draft = session.draft;
    if (target === null || draft === null || session.capture.previewLoading) {
      return;
    }
    const targetText = target.kind === "new_device" ? session.capture.newName : target.id;
    const seq = ++this._previewSeq;
    session.capture = {
      ...session.capture,
      previewLoading: true,
      previewError: null,
      createError: null,
      saved: null,
      resnap: false,
    };
    this.requestUpdate();
    let answer: PreviewAnswer | null = null;
    let error: unknown = null;
    try {
      answer = await previewCapture(this.hass, draft, target.kind, targetText);
    } catch (err) {
      error = err;
    }
    if (seq !== this._previewSeq) {
      return;
    }
    session.capture = { ...session.capture, previewLoading: false };
    if (error !== null) {
      this._previewErrCode = null;
      if (errorCode(error) === "conflict") {
        this._captureConflict = true;
        void this._loadCapture();
        this.requestUpdate();
        return;
      }
      session.capture = {
        ...session.capture,
        previewError: t(this._lang, "error.generic", { code: rawCode(error) }),
      };
      this.requestUpdate();
      return;
    }
    const result = answer as PreviewAnswer;
    if (!result.ok) {
      const key = errorKey(result.refused.code);
      this._previewErrCode = result.refused.code;
      session.capture = {
        ...session.capture,
        previewError:
          key !== null
            ? t(this._lang, key, result.refused.details)
            : t(this._lang, "error.generic", { code: result.refused.code }),
      };
      this.requestUpdate();
      return;
    }
    this._previewErrCode = null;
    session.capture = {
      ...session.capture,
      preview: result.preview,
      previewKey: previewKey(draft, target),
      previewError: null,
      resnap: false,
    };
    this.requestUpdate();
    await this.updateComplete;
    this._focusPreviewHeading();
  }

  private _onCreate = (): void => {
    void this._runCreate();
  };

  /** Create the shown preview, carrying its rise/fall (D-02); handle the saved,
   *  re-snap, refused and conflict outcomes (S8 Create flow). */
  private async _runCreate(): Promise<void> {
    const target = session.capture.target;
    const draft = session.draft;
    const preview = session.capture.preview;
    if (
      target === null ||
      draft === null ||
      preview === null ||
      session.capture.creating
    ) {
      return;
    }
    const targetText = target.kind === "new_device" ? session.capture.newName : target.id;
    const name = this._captureTargetName(target);
    session.capture = { ...session.capture, creating: true, createError: null };
    this.requestUpdate();
    let answer: Awaited<ReturnType<typeof createCapture>> | null = null;
    let error: unknown = null;
    try {
      answer = await createCapture(this.hass, draft, target.kind, targetText, {
        rise_ms: preview.rise_ms,
        fall_ms: preview.fall_ms,
      });
    } catch (err) {
      error = err;
    }
    const outcome = createOutcome(answer, error);
    if (outcome.kind === "saved") {
      session.capture = {
        ...session.capture,
        creating: false,
        saved: { name },
        preview: null,
        previewKey: null,
        createError: null,
        resnap: false,
      };
      this.requestUpdate();
      await this.updateComplete;
      (this.renderRoot.querySelector("pg-toast") as PgToast | null)?.show(
        t(this._lang, "toast.capture_created", { name }),
      );
      void this._loadCapture();
      this._focusSaved();
      return;
    }
    if (outcome.kind === "resnap") {
      session.capture = {
        ...session.capture,
        creating: false,
        preview: outcome.preview,
        previewKey: this._currentPreviewKey(),
        resnap: true,
        createError: null,
      };
      this.requestUpdate();
      await this.updateComplete;
      this._focusResnap();
      return;
    }
    if (outcome.kind === "conflict") {
      session.capture = { ...session.capture, creating: false };
      this._captureConflict = true;
      void this._loadCapture();
      this.requestUpdate();
      return;
    }
    session.capture = {
      ...session.capture,
      creating: false,
      createError: t(this._lang, outcome.key, outcome.params),
    };
    this.requestUpdate();
  }

  /** Open Review from the S8 saved block: switch the tab and refetch the list. */
  private _onOpenReview = (): void => {
    this._tab = "review";
    void this._loadList();
    this.requestUpdate();
  };

  /** The preview card heading, focused after a preview (UI-SPEC Interaction). */
  private _previewHeadingEl(): HTMLElement | null {
    const tab = this.renderRoot.querySelector("pg-capture-tab") as HTMLElement | null;
    const cards = tab?.shadowRoot?.querySelectorAll("pg-capture-result");
    const preview = cards?.[1] as HTMLElement | null;
    return preview?.shadowRoot?.querySelector("#pg-preview-heading") as HTMLElement | null;
  }

  private _focusPreviewHeading(): void {
    const heading = this._previewHeadingEl();
    if (heading) {
      heading.focus();
      heading.scrollIntoView({ block: "nearest" });
    }
  }

  private _focusResnap(): void {
    const tab = this.renderRoot.querySelector("pg-capture-tab") as HTMLElement | null;
    const cards = tab?.shadowRoot?.querySelectorAll("pg-capture-result");
    const preview = cards?.[1] as HTMLElement | null;
    const msg = preview?.shadowRoot?.querySelector("#pg-resnap") as HTMLElement | null;
    msg?.focus();
  }

  private _focusSaved(): void {
    const tab = this.renderRoot.querySelector("pg-capture-tab") as HTMLElement | null;
    const cards = tab?.shadowRoot?.querySelectorAll("pg-capture-result");
    const preview = cards?.[1] as HTMLElement | null;
    const block = preview?.shadowRoot?.querySelector("#pg-saved") as HTMLElement | null;
    block?.focus();
  }

  /** Update the visibility flag and, back on the Capture tab while resolving,
   *  re-read the state (UI-SPEC S7 visibilitychange). */
  private _onVisibility = (): void => {
    this._captureVisible = document.visibilityState !== "hidden";
    if (
      this._captureVisible &&
      this._tab === "capture" &&
      this._captureStateValue() === "resolving"
    ) {
      void this._loadCapture();
    }
  };

  private _onCaptureTarget = (event: Event): void => {
    const detail = (
      event as CustomEvent<{ target?: ChosenTarget | null; name?: string }>
    ).detail;
    if ("target" in detail) {
      session.capture.target = detail.target ?? null;
      this._captureTargetGone = false;
      this._captureActionError = null;
    }
    if ("name" in detail) {
      session.capture.newName = detail.name ?? "";
    }
    this.requestUpdate();
  };

  private _onCaptureStart = (): void => {
    void this._captureAction("start");
  };

  private _onCaptureStop = (): void => {
    void this._captureAction("stop");
  };

  private _onCaptureCancel = (): void => {
    void this._captureAction("cancel");
  };

  private _onCaptureCheck = (): void => {
    if (!this._captureLoading) {
      void this._loadCapture();
    }
  };

  private async _captureAction(kind: "start" | "stop" | "cancel"): Promise<void> {
    if (this._capturePending !== null) {
      return;
    }
    this._captureActionError = null;
    this._captureTargetGone = false;
    if (kind === "start" || kind === "stop") {
      this._capturePending = kind;
    }
    this.requestUpdate();
    let result: CaptureResult;
    try {
      if (kind === "start") {
        const chosen = session.capture.target;
        if (chosen === null) {
          return;
        }
        const targetText =
          chosen.kind === "new_device" ? session.capture.newName : chosen.id;
        result = await startCapture(this.hass, chosen.kind, targetText);
      } else if (kind === "stop") {
        result = await stopCapture(this.hass, this._capture?.open?.capture_id);
      } else {
        result = await cancelCapture(this.hass, this._capture?.open?.capture_id);
      }
    } catch (err) {
      result = { ok: false, refused: { code: rawCode(err), details: {} } };
    } finally {
      this._capturePending = null;
    }
    this._applyCaptureResult(result);
  }

  private _applyCaptureResult(result: CaptureResult): void {
    if (result.ok) {
      this._captureActionError = null;
      void this._loadCapture();
      return;
    }
    const code = result.refused.code;
    const key = errorKey(code);
    this._captureActionError =
      key !== null
        ? t(this._lang, key, result.refused.details)
        : t(this._lang, "error.generic", { code });
    this.requestUpdate();
  }

  /** The open capture dialog element, or null. */
  private _captureDialogEl():
    | { open(): void; close(): void; showNameInvalid?(): void }
    | null {
    if (this._captureDialog === "capdel") {
      return this.renderRoot.querySelector(
        "pg-capture-delete-dialog",
      ) as HTMLElement & { open(): void; close(): void };
    }
    if (this._captureDialog === "capre") {
      return this.renderRoot.querySelector(
        "pg-capture-reassign-dialog",
      ) as HTMLElement & { open(): void; close(): void };
    }
    return null;
  }

  private _openCaptureDialog(kind: "capdel" | "capre"): void {
    this._captureDialog = kind;
    this._captureDialogPending = false;
    this._captureDialogError = null;
    this.requestUpdate();
    void this.updateComplete.then(() => this._captureDialogEl()?.open());
  }

  private _onCaptureDelete = (): void => {
    this._openCaptureDialog("capdel");
  };

  private _onCaptureReassign = (): void => {
    this._openCaptureDialog("capre");
  };

  private _onCaptureDialogCancel = (): void => {
    this._captureDialog = null;
    this._captureDialogError = null;
    this.requestUpdate();
  };

  /** The target option name a reassign submits, for the success toast. */
  private _reassignToastName(target: ChosenTarget | null, name: string): string {
    if (target === null) {
      return "";
    }
    if (target.kind === "new_device") {
      return name;
    }
    const pool =
      target.kind === "candidate"
        ? this._capture?.targets.candidates
        : this._capture?.targets.devices;
    return pool?.find((option) => option.id === target.id)?.name ?? "";
  }

  private async _onCaptureDialogSubmit(event: Event): Promise<void> {
    const detail = (
      event as CustomEvent<{ target?: ChosenTarget | null; name?: string }>
    ).detail;
    const kind = this._captureDialog;
    const captureId = this._capture?.latest?.capture_id ?? null;
    if (kind === null || captureId === null || this._captureDialogPending) {
      return;
    }
    this._captureDialogPending = true;
    this._captureDialogError = null;
    this.requestUpdate();
    let result: CaptureResult;
    let toastName = "";
    try {
      if (kind === "capdel") {
        result = await deleteCapture(this.hass, captureId);
      } else {
        const target = detail.target ?? null;
        const name = detail.name ?? "";
        toastName = this._reassignToastName(target, name);
        if (target === null) {
          result = { ok: false, refused: { code: "invalid_request", details: {} } };
        } else {
          const targetText = target.kind === "new_device" ? name : target.id;
          result = await reassignCapture(
            this.hass,
            captureId,
            target.kind,
            targetText,
          );
        }
      }
    } catch (err) {
      result = { ok: false, refused: { code: rawCode(err), details: {} } };
    } finally {
      this._captureDialogPending = false;
    }
    this._applyCaptureDialogResult(kind, result, toastName);
  }

  private _applyCaptureDialogResult(
    kind: "capdel" | "capre",
    result: CaptureResult,
    toastName: string,
  ): void {
    const dialog = this._captureDialogEl();
    if (result.ok) {
      this._captureDialog = null;
      this._captureDialogError = null;
      this._captureActionError = null;
      this.requestUpdate();
      void this.updateComplete.then(() => {
        dialog?.close();
        const action: DialogKind = kind;
        (this.renderRoot.querySelector("pg-toast") as PgToast | null)?.show(
          t(this._lang, toastKey(action), {
            name: toastName || t(this._lang, "candidate.unnamed"),
          }),
        );
        void this._loadCapture();
        this._focusAfterCapture(kind);
      });
      return;
    }
    const code = result.refused.code;
    if (code === "name_invalid") {
      // The field error belongs on the Reassign name field (S11).
      this._captureDialogError = null;
      dialog?.showNameInvalid?.();
      this.requestUpdate();
      return;
    }
    if (
      code === "target_unknown" ||
      code === "target_ambiguous" ||
      code === "not_found" ||
      code === "busy"
    ) {
      // The target is gone (or the capture moved): close and refresh the card.
      this._captureDialog = null;
      this._captureDialogError = null;
      this.requestUpdate();
      void this.updateComplete.then(() => {
        dialog?.close();
        void this._loadCapture();
      });
      return;
    }
    this._captureDialogError = t(this._lang, "error.generic", { code });
    this.requestUpdate();
  }

  /** Move focus after a capture action (UI-SPEC S11): Delete to the Live capture
   *  heading, Reassign to the Reassign button. */
  private _focusAfterCapture(kind: "capdel" | "capre"): void {
    const tab = this.renderRoot.querySelector("pg-capture-tab");
    const shadow = (tab as HTMLElement | null)?.shadowRoot ?? null;
    if (kind === "capdel") {
      const live = shadow?.querySelector("pg-live-capture") as HTMLElement | null;
      const heading = live?.shadowRoot?.querySelector("h3") as HTMLElement | null;
      if (heading) {
        heading.setAttribute("tabindex", "-1");
        heading.focus();
      }
      return;
    }
    const result = shadow?.querySelector("pg-capture-result") as HTMLElement | null;
    const buttons = result?.shadowRoot?.querySelectorAll("pg-button");
    const reassign = buttons?.[0] as HTMLElement | null;
    const inner = reassign?.shadowRoot?.querySelector("button") as HTMLButtonElement | null;
    inner?.focus();
  }

  /** Clear the device detail and its read state, and drop the pushed-entry flag. */
  private _clearDeviceDetail(): void {
    this._devDetail = null;
    this._devDetailLoading = false;
    this._devDetailError = null;
    this._devDetailRequestedFor = null;
    this._pushedHistory = false;
  }

  /** Load the selected device's detail unless a read for it is already in flight
   *  or settled; a refresh forces a fresh read of the same device. */
  private _ensureDeviceDetail(): void {
    const id = this._devSelected;
    if (id === null || this._devDetailRequestedFor === id) {
      return;
    }
    this._devDetailRequestedFor = id;
    void this._loadDeviceDetail(id);
  }

  private async _loadDeviceDetail(id: string): Promise<void> {
    // Only the latest detail read may commit (the review !24 guard).
    const seq = ++this._devDetailRequestSeq;
    this._devDetailLoading = true;
    this._devDetailError = null;
    this.requestUpdate();
    try {
      const detail = await getDevice(this.hass, id);
      if (seq !== this._devDetailRequestSeq) {
        return;
      }
      if (this._devSelected === id) {
        this._devDetail = detail;
        this._devConflict = false;
      }
    } catch (err) {
      if (seq !== this._devDetailRequestSeq) {
        return;
      }
      if (this._devSelected === id) {
        const code = rawCode(err);
        if (code === "conflict") {
          // A device that disappeared returns to the list with the Phase 10
          // conflict banner (UI-SPEC S13 stale).
          this._clearDeviceDetail();
          this._devSelected = null;
          this._devConflict = true;
          this.requestUpdate();
          // The cleared detail took the keyboard focus with it: move it to
          // the conflict banner's action or the list heading, mirroring the
          // Review tab's conflict path (review !26).
          void this.updateComplete.then(() => this._focusDeviceList());
        } else {
          this._devDetailError = code;
        }
      }
    } finally {
      if (seq === this._devDetailRequestSeq) {
        this._devDetailLoading = false;
        this.requestUpdate();
      }
    }
  }

  /** Retry the device-detail read (one re-read per click, UI-SPEC S13 error). */
  private _onRetryDeviceDetail = (): void => {
    if (this._devDetailLoading) {
      return;
    }
    this._devDetailError = null;
    this._devDetailRequestedFor = null;
    this._ensureDeviceDetail();
  };

  private get _reloadRequired(): boolean {
    if (!this._info) {
      return false;
    }
    return reloadRequired(this._info, {
      apiVersion: API_VERSION,
      bundleHash: LOADED_HASH,
    });
  }

  private _onReload = (): void => {
    location.reload();
  };

  private _onRefresh = (): void => {
    void this._loadInfo();
    if (this._comparing) {
      // Refresh re-reads both sides of the comparison in place (S5 stale).
      void this._loadCompare();
      return;
    }
    if (this._tab === "devices") {
      // Refresh is per tab (UI-SPEC Refresh): reload the list, the report and,
      // when a device detail is open, re-read it in place under aria-busy.
      this._devDetailRequestedFor = null;
      void this._loadDevices();
      void this._loadReport();
      return;
    }
    if (this._tab === "capture") {
      // Refresh reloads the target list, capture state in place (UI-SPEC Refresh).
      this._captureActionError = null;
      void this._loadCapture();
      void this._loadResidual();
      return;
    }
    // Refresh re-reads the selected candidate as well as the list.
    void this._loadList(true);
    // The toolbar Refresh also re-reads an open Power traces card in place
    // (UI-SPEC S2 Stale), without dropping its loaded tiles.
    this._detailEl()?.refreshTraces();
  };

  /** Switch tabs (D-14).
   *
   *  A tab switch while the narrow detail view is open behaves like Back first:
   *  the pushed `{ pg: "detail" }` entry is popped (exactly the existing back
   *  path) and then the tab changes. Switching from a tab with no detail open
   *  pushes nothing. The active tab lives in component state only: no URL, hash
   *  or route. Each tab keeps its own state while another is shown. */
  private _onTab = (event: Event): void => {
    const id = (event as CustomEvent<string>).detail;
    if (id !== "review" && id !== "capture" && id !== "devices") {
      return;
    }
    if (id === this._tab) {
      return;
    }
    if (this._pushedHistory) {
      this._leaveNarrowDetail();
    }
    // Switching tabs leaves compare mode, like selecting another row does
    // (D-14): the comparison lives in the Review/Devices detail panes, so on
    // any other tab its back arrow closes something invisible and Refresh
    // would re-read the hidden comparison instead of the tab's own state
    // (review !26).
    if (this._comparing) {
      this._closeCompare();
    }
    this._tab = id;
    if (id === "devices") {
      this._ensureDeviceDetail();
    } else if (id === "capture") {
      // On tab show the Capture tab re-reads its state (UI-SPEC S7) and the
      // residual chart reloads its window in place (S9).
      void this._loadCapture();
      void this._loadResidual();
    }
    this.requestUpdate();
  };

  /** Select a device in the Devices tab (D-14).
   *
   *  The narrow device detail opens the SAME pushed `{ pg: "detail" }` entry the
   *  Review detail uses (wired with the detail component in Task 2); the wide
   *  layout keeps the same pushed-entry invariant as Review. */
  private _onDeviceSelect = (event: Event): void => {
    const id = (event as CustomEvent<string>).detail;
    if (typeof id !== "string" || !id || id === this._devSelected) {
      return;
    }
    // Selecting another device leaves compare mode (D-14).
    if (this._comparing) {
      this._closeCompare();
    }
    // Selecting another device clears a stale conflict and the previous detail.
    this._devConflict = false;
    this._clearDeviceDetail();
    this._devSelected = id;
    if (!this._wide) {
      // Single pane: one pushed history entry gives the back button its way home.
      this._pushDetailHistory();
    }
    this._ensureDeviceDetail();
    this.requestUpdate();
  };

  /** Conflict-banner action on the Devices tab: reload the list (and the open
   *  detail) so a vanished device is reconciled; on Review it is the list reload. */
  private _onBannerReload = (): void => {
    if (this._tab === "devices") {
      this._devConflict = false;
      this._devDetailError = null;
      this._devDetailRequestedFor = null;
      void this._loadDevices();
      return;
    }
    if (this._tab === "capture") {
      // A replaced capture target (S8 preview conflict): reload the target list.
      this._captureConflict = false;
      session.capture = { ...session.capture, previewError: null, createError: null };
      void this._loadCapture();
      return;
    }
    void this._onReloadList();
  };

  /** Retry the device-list read (UI-SPEC S12 error state, one read per click). */
  private _onRetryDevices = (): void => {
    void this._loadDevices();
  };

  /** Retry the validation-report read (S14 error state, one read per click). */
  private _onRetryReport = (): void => {
    void this._loadReport();
  };

  private _onSelect = (event: Event): void => {
    const id = (event as CustomEvent<string>).detail;
    if (typeof id !== "string" || !id || id === this._selected) {
      return;
    }
    // Selecting another candidate leaves compare mode (D-14).
    if (this._comparing) {
      this._closeCompare();
    }
    // Selecting another candidate clears a stale conflict (UI-SPEC Banners).
    this._clearDetail();
    this._selected = id;
    if (!this._wide) {
      // Single pane: one pushed history entry gives the device/browser back
      // button its way home (UI-SPEC Layout; RESEARCH A1).
      this._pushDetailHistory();
    }
    this._ensureDetail();
    this.requestUpdate();
  };

  private _pushDetailHistory(): void {
    try {
      history.pushState(DETAIL_HISTORY_STATE, "", location.href);
      this._pushedHistory = true;
    } catch {
      // A pushState failure (file:// or a sandbox) leaves the toolbar back
      // arrow as the only way home; the toolbar always offers it.
      this._pushedHistory = false;
    }
  }

  /** Return to the list from the narrow detail view. It pops the pushed entry
   *  with history.back() only when one was pushed; otherwise (the pre-approved
   *  toolbar-only fallback) it returns directly, so history.back() can never
   *  leave the panel (review L225/L230 @bb5ab4c). */
  private _leaveNarrowDetail(): void {
    if (this._pushedHistory) {
      history.back();
      return;
    }
    this._clearDetail();
    this._selected = null;
    this._clearDeviceDetail();
    this._devSelected = null;
    this.requestUpdate();
  }

  private _onBack = (): void => {
    if (this._comparing) {
      // The narrow compare view's back arrow returns to the detail without
      // touching history (UI-SPEC Compare mode navigation, D-14).
      this._closeCompare();
      this.requestUpdate();
      return;
    }
    this._leaveNarrowDetail();
  };

  private _onRetryDetail = (): void => {
    // One re-read per click, and never a second read while one is in flight
    // (T-10-19; the Check again button is aria-disabled meanwhile).
    if (this._detailLoading) {
      return;
    }
    this._detailError = null;
    this._actionError = null;
    this._detailRequestedFor = null;
    this._ensureDetail();
  };

  /** Conflict-banner action: refetch the list, keep the selection only while it
   *  is still listed (else first row wide / back to the list narrow), then move
   *  focus to the banner's button (UI-SPEC Conflict handling). */
  private _onReloadList = async (): Promise<void> => {
    // Reload list clears the conflict banner and the action-error banner.
    this._detailError = null;
    this._actionError = null;
    // Capture the pushed-entry flag before the reload: a reload that clears the
    // selection drops it with the detail (the narrow-detail invariant), so the
    // pop decision uses the pre-reload value (review !24).
    const pushedDetail = this._pushedHistory && !this._wide;
    // Force a fresh detail read for the kept selection: a changed candidate
    // (a rescore/refit moved it) still holds a stale `expect` token, so the
    // retried action would be refused with `conflict` again (D-10). Matches the
    // toolbar Refresh path (_loadList(true)).
    const status = await this._loadList(true);
    await this.updateComplete;
    // Only a committed reload resolved the conflict: a failed or superseded one
    // left the rows and the selection untouched, so it must not pop history or
    // move focus as if it had succeeded. A failure surfaces as the action-error
    // banner (or the list error state), so the user can retry (review !24
    // round 3).
    if (status !== "ok") {
      return;
    }
    // A reload that drops the selection in the narrow layout (`afterReloadList`
    // returned `backToList`) leaves the pushed detail entry stale, so the next
    // device/browser back would appear to do nothing: pop it here, mirroring
    // `_afterActionApply` (the popstate handler then clears state) (review !24).
    if (pushedDetail && this._selected === null) {
      this._clearDetail();
      this.requestUpdate();
      history.back();
    }
    // A successful reload removes the conflict banner, so its action button is
    // the focus target only while it is still present; otherwise focus the kept
    // selection's row (two-pane) or the list heading, so focus never silently
    // drops to `<body>` (review !24).
    const banner = this.renderRoot.querySelector("pg-banner.conflict");
    const button = banner?.shadowRoot?.querySelector(".action") as
      | HTMLElement
      | null;
    if (button) {
      button.focus();
      return;
    }
    if (this._selected !== null) {
      this._listEl()?.focusRow(this._selected);
      return;
    }
    this._listEl()?.focusHeading();
  };

  /** The currently open action dialog element, or null. */
  private _dialogEl(): PgDialog | null {
    if (this._dialog === "rename") {
      return this.renderRoot.querySelector("pg-rename-dialog");
    }
    if (this._dialog === "confirm") {
      return this.renderRoot.querySelector("pg-confirm-dialog");
    }
    if (this._dialog === "merge") {
      return this.renderRoot.querySelector("pg-merge-dialog");
    }
    if (this._dialog === "dismiss") {
      return this.renderRoot.querySelector("pg-dismiss-dialog");
    }
    return null;
  }

  /** A candidate-detail action button: open its dialog (UI-SPEC Dialogs). */
  private _onAction = (event: Event): void => {
    const action = (event as CustomEvent<string>).detail;
    if (action === "compare") {
      this._onCompareAction();
      return;
    }
    if (
      action !== "rename" &&
      action !== "confirm" &&
      action !== "merge" &&
      action !== "dismiss"
    ) {
      return;
    }
    this._dialog = action;
    // Capture the acted-on candidate now: a reload can clear `_detail` while
    // the dialog is open, and the submit must act on the candidate the dialog
    // opened for, not on whatever is selected when it is submitted (review !24
    // round 3).
    this._dialogTarget = this._detail?.candidate ?? null;
    this._dialogPending = false;
    this._dialogError = null;
    this.requestUpdate();
    void this.updateComplete.then(() => this._dialogEl()?.open());
  };

  private _onDialogCancel = (): void => {
    this._dialog = null;
    this._dialogTarget = null;
    this._dialogError = null;
    this.requestUpdate();
  };

  /** The selected candidate's display name, or the unnamed placeholder. */
  private _detailName(lang: Lang): string {
    return this._detail?.candidate.name ?? t(lang, "candidate.unnamed");
  }

  /** Show the success toast for an action (UI-SPEC Toasts). */
  private _showToast(action: DialogKind, name: string): void {
    const shown = name || t(this._lang, "candidate.unnamed");
    const text = t(this._lang, toastKey(action), { name: shown });
    (this.renderRoot.querySelector("pg-toast") as PgToast | null)?.show(text);
  }

  private _listEl(): PgCandidateList | null {
    return this.renderRoot.querySelector("pg-candidate-list");
  }

  /** The Devices tab's list element (inside pg-devices-tab's shadow root). */
  private _deviceListEl(): PgDeviceList | null {
    const tab = this.renderRoot.querySelector("pg-devices-tab");
    return (
      (tab?.shadowRoot?.querySelector("pg-device-list") as PgDeviceList | null) ??
      null
    );
  }

  /** Focus after a device-list conflict or a reload that dropped the selection:
   *  the conflict banner's action while it is shown, else the selection's row,
   *  else the list heading — the Devices-tab mirror of the Review tab's focus
   *  management (UI-SPEC S13, review !26). The device list only exists while
   *  the Devices tab is rendered, so a background reload on another tab is a
   *  no-op here. */
  private _focusDeviceList(): void {
    const banner = this.renderRoot.querySelector("pg-banner.conflict");
    const button = banner?.shadowRoot?.querySelector(".action") as
      | HTMLElement
      | null;
    if (button) {
      button.focus();
      return;
    }
    if (this._devSelected !== null) {
      this._deviceListEl()?.focusRow(this._devSelected);
      return;
    }
    this._deviceListEl()?.focusHeading();
  }

  private _detailEl(): PgCandidateDetail | null {
    return this.renderRoot.querySelector("pg-candidate-detail");
  }

  /** Move selection and focus after a successful action (UI-SPEC Selection and
   *  focus after an action): Rename keeps the selection and returns focus to its
   *  button; Confirm, Dismiss and Merge refetch, then select the next row (or
   *  nothing when empty) and focus that row, or the list heading when empty.
   *  The single-pane layout returns to the list, popping the pushed entry only
   *  when one exists. */
  private async _afterActionApply(action: DialogKind): Promise<void> {
    const ids = (this._rows ?? []).map((row) => row.signature_id);
    const { select, backToList, focus } = afterAction(action, {
      previousIds: this._actionPreviousIds,
      removedId: this._actionRemovedId,
      currentIds: ids,
      wide: this._wide,
    });
    if (backToList) {
      // Capture the pushed-entry flag before clearing: `_clearDetail` drops it
      // (the narrow-detail invariant), and the pop is only for an entry that was
      // actually pushed (review !24).
      const pushedDetail = this._pushedHistory;
      this._selected = null;
      this._clearDetail();
      this.requestUpdate();
      if (pushedDetail) {
        // Pop the pushed detail entry; the popstate clears the selection again.
        history.back();
      }
    } else {
      this._selected = select;
      if (select === null) {
        this._clearDetail();
      } else {
        this._ensureDetail();
      }
      this.requestUpdate();
    }
    await this.updateComplete;
    this._focusAfter(focus, select);
  }

  private _focusAfter(
    focus: "rename" | "row" | "heading",
    select: string | null,
  ): void {
    if (focus === "rename") {
      this._detailEl()?.focusAction("rename");
      return;
    }
    if (focus === "heading") {
      this._listEl()?.focusHeading();
      return;
    }
    if (select !== null) {
      this._listEl()?.focusRow(select);
    }
  }

  /** The merge picker's rows: the visible candidates other than the target. */
  private _mergeRows(): CandidateRow[] {
    const target = this._detail?.candidate.signature_id;
    return (this._rows ?? []).filter((row) => row.signature_id !== target);
  }

  /** Submit an open dialog: run the action, then apply its typed outcome (UI-SPEC E4). */
  private _onDialogSubmit = async (event: Event): Promise<void> => {
    const detail = (
      event as CustomEvent<{
        name?: string;
        override?: boolean;
        sources?: MergeSource[];
      }>
    ).detail;
    const action = this._dialog;
    if (action === null || this._dialogPending) {
      return;
    }
    // Submit against the target captured when the dialog opened, not the live
    // `_detail`: a reconnect-triggered reload can clear the detail while the
    // dialog is open, and reading it here would silently no-op the submit (the
    // dialog stays open and apparently enabled) (review !24 round 3).
    const row = this._dialogTarget;
    if (!row) {
      // No captured target to act on: close the dialog with the conflict banner
      // instead of leaving a submit that does nothing (review !24 round 3).
      const dialog = this._dialogEl();
      this._dialog = null;
      this._dialogTarget = null;
      this._dialogError = null;
      this._detailError = "conflict";
      this.requestUpdate();
      void this.updateComplete.then(() => dialog?.close());
      return;
    }
    this._dialogPending = true;
    this._dialogError = null;
    // The next action clears a stale action-error banner (UI-SPEC Banners).
    this._actionError = null;
    // Capture the selection context for the post-action rule (UI-SPEC Selection
    // and focus): the ids as they are now and the acted-on candidate.
    this._actionPreviousIds = (this._rows ?? []).map((r) => r.signature_id);
    this._actionRemovedId = row.signature_id;
    this.requestUpdate();
    let code: string | null = null;
    // The name the success toast shows: the submitted name for confirm and
    // rename, the target name for merge, the dismissed name for dismiss.
    let toastName: string;
    try {
      if (action === "rename") {
        toastName = detail.name ?? "";
        await renameCandidate(this.hass, row, detail.name ?? "");
      } else if (action === "confirm") {
        toastName = detail.name ?? "";
        await confirmCandidate(
          this.hass,
          row,
          detail.name ?? "",
          detail.override === true,
        );
      } else if (action === "merge") {
        toastName = this._detailName(this._lang);
        await mergeCandidates(this.hass, row, detail.sources ?? []);
      } else {
        toastName = this._detailName(this._lang);
        await dismissCandidate(this.hass, row);
      }
    } catch (err) {
      // The raw code drives actionOutcome: known codes map to their action,
      // any other keeps the dialog open with error.generic and this code.
      code = rawCode(err);
      toastName = "";
    } finally {
      this._dialogPending = false;
    }
    this._applyActionOutcome(code, action, toastName);
  };

  /** React to an action's typed result: close+refetch, conflict banner, inline
   *  field error, gate re-show, or an alert above the footer. */
  private _applyActionOutcome(
    code: string | null,
    action: DialogKind,
    toastName: string,
  ): void {
    const outcome = actionOutcome(code);
    if (outcome.close) {
      // Clear the dialog state first, then close the element and (on success)
      // refetch the list, which is the server truth for the visible candidates.
      const dialog = this._dialogEl();
      this._dialog = null;
      this._dialogTarget = null;
      this._dialogError = null;
      if ("refetch" in outcome) {
        this.requestUpdate();
        void this.updateComplete.then(async () => {
          dialog?.close();
          // One toast confirms the success (UI-SPEC Toasts); the name falls
          // back to candidate.unnamed when the action carried none.
          this._showToast(action, toastName);
          const status = await this._loadList(true);
          // The refetch decides the post-action selection from the committed
          // list; a failed or superseded reload left the stale list in place,
          // so applying the rule would select and focus the just-removed
          // candidate right after a success toast. Leave the selection
          // untouched so the user can retry (review !24 round 3).
          if (status !== "ok") {
            return;
          }
          await this._afterActionApply(action);
        });
        return;
      }
      // Conflict: close the dialog and show the conflict banner.
      this._detailError = "conflict";
      this.requestUpdate();
      void this.updateComplete.then(() => dialog?.close());
      return;
    }
    if ("field" in outcome) {
      this._dialogError = null;
      // The `name_invalid` field error belongs to whichever dialog submitted a
      // name (Rename or Confirm): route it to the open dialog, not a hard-wired
      // Rename one (review !24).
      (
        this._dialogEl() as {
          showNameInvalid?: () => void;
        } | null
      )?.showNameInvalid?.();
      // `_onDialogSubmit` clears `_dialogPending` with no render in its
      // `finally`, and this branch neither refetches nor closes: schedule a
      // render here or the dialog's bound `.pending` stays true and the dialog
      // is stuck (input/submit disabled, cancel/Escape/backdrop blocked)
      // (review !24 round 3).
      this.requestUpdate();
      return;
    }
    if ("showGate" in outcome) {
      (
        this.renderRoot.querySelector("pg-confirm-dialog") as {
          showGate?: () => void;
        } | null
      )?.showGate?.();
      // Same as the field branch: schedule the render that returns the dialog's
      // bound `.pending` to false (review !24 round 3).
      this.requestUpdate();
      return;
    }
    this._dialogError =
      outcome.alert === "error.generic"
        ? t(this._lang, outcome.alert, { code: outcome.code })
        : t(this._lang, outcome.alert);
    this.requestUpdate();
  }

  private _renderLoading(lang: Lang) {
    return html`
      <section class="state" aria-busy="true">
        <span class="visually-hidden">${t(lang, "common.loading")}</span>
        <div class="skeleton" aria-hidden="true">
          ${[0, 1, 2, 3].map(() => html`<div class="skeleton-row"></div>`)}
        </div>
      </section>
    `;
  }

  private _renderError(lang: Lang) {
    return html`
      <section class="state">
        <h2 class="pg-heading">${t(lang, "error.load_heading")}</h2>
        <p class="state-body pg-body">${t(lang, "error.load_body")}</p>
        <pg-button
          variant="text"
          .label=${t(lang, "error.retry")}
          @click=${this._onRefresh}
        ></pg-button>
      </section>
    `;
  }

  private _renderNotLoaded(lang: Lang) {
    return html`
      <section class="state">
        <p class="state-body pg-body">${t(lang, "error.not_loaded")}</p>
      </section>
    `;
  }

  private _renderForbidden(lang: Lang) {
    return html`
      <section class="state">
        <h2 class="pg-heading">${t(lang, "forbidden.heading")}</h2>
        <p class="state-body pg-body">${t(lang, "forbidden.body")}</p>
      </section>
    `;
  }

  private _renderEmpty(lang: Lang) {
    return html`
      <section class="state">
        <h2 class="pg-heading">${t(lang, "empty.heading")}</h2>
        <p class="state-body pg-body">${t(lang, "empty.body")}</p>
        ${this._orphanCount > 0
          ? html`<p class="state-body pg-body">
              ${tn(lang, "orphans", this._orphanCount)}
            </p>`
          : nothing}
      </section>
    `;
  }

  private _renderListPane(lang: Lang, view: ListView<CandidateRow>) {
    return html`
      <div class="list-pane" aria-busy=${view.busy ? "true" : nothing}>
        ${view.busy
          ? html`<span class="visually-hidden">${t(lang, "common.loading")}</span>`
          : nothing}
        <pg-candidate-list
          .lang=${lang}
          .rows=${view.rows}
          .total=${this._total}
          .truncated=${this._truncated}
          .selected=${this._selected}
          @pg-select=${this._onSelect}
        ></pg-candidate-list>
      </div>
    `;
  }

  private _renderDetailLoading(lang: Lang) {
    return html`
      <div aria-busy="true">
        <span class="visually-hidden">${t(lang, "common.loading")}</span>
        <div class="detail-placeholder" aria-hidden="true"></div>
      </div>
    `;
  }

  private _renderDetailError(lang: Lang) {
    const outcome = detailOutcome(this._detailError ?? "unknown");
    // A conflict against a candidate that was never read (no stale detail to
    // keep visible) shows its own unavailable text instead of a stuck skeleton
    // (review !24).
    const text =
      "error" in outcome
        ? t(lang, outcome.error.key, { code: outcome.error.code })
        : t(lang, "banner.conflict");
    return html`
      <div class="detail-error">
        <p class="pg-body">${text}</p>
        <pg-button
          variant="text"
          .label=${t(lang, "error.retry")}
          @click=${this._onRetryDetail}
        ></pg-button>
      </div>
    `;
  }

  private _renderDetail(lang: Lang) {
    // A conflict with a stale detail still on screen rides the banner region:
    // the detail stays visible below it.
    if (this._detail !== null) {
      return html`<pg-candidate-detail
        .lang=${lang}
        .row=${this._detail.candidate}
        .evidence=${this._detail.evidence}
        .tz=${this.hass.config.time_zone}
        .checking=${this._detailLoading}
        .visibleCount=${this._rows?.length ?? 0}
        .disabled=${actionsDisabled({
          connected: this.hass.connected === true,
          pending: this._dialogPending,
        })}
        @pg-check=${this._onRetryDetail}
        @pg-action=${this._onAction}
      ></pg-candidate-detail>`;
    }
    // No detail to keep visible: an explicit error/conflict state. A conflict
    // against a candidate never read must not fall through to the loading
    // skeleton (review !24).
    if (this._detailError !== null) {
      return this._renderDetailError(lang);
    }
    return this._renderDetailLoading(lang);
  }

  /** The comparison view (S5), shared by the Review and Devices detail panes. */
  private _renderCompare(lang: Lang) {
    const view = this._compareView();
    if (view === null) {
      return nothing;
    }
    return html`<pg-compare
      .lang=${lang}
      .tz=${this.hass.config.time_zone}
      .a=${view.a}
      .b=${view.b}
      .diff=${view.diff}
      .stepComparable=${view.stepComparable}
      .loading=${view.loading}
      .error=${view.error}
      .disabled=${actionsDisabled({
        connected: this.hass.connected === true,
        pending: false,
      })}
      @pg-change=${this._onCompareChange}
      @pg-close=${this._onCloseCompare}
      @pg-reread=${this._onCompareReread}
    ></pg-compare>`;
  }

  private _renderPopulated(lang: Lang, view: ListView<CandidateRow>) {
    const comparing = this._comparing;
    if (this._wide) {
      return html`
        ${this._renderListPane(lang, view)}
        <section class="detail-pane">
          ${comparing
            ? this._renderCompare(lang)
            : this._selected !== null
              ? this._renderDetail(lang)
              : html`<p class="pg-body">${t(lang, "detail.empty")}</p>`}
        </section>
      `;
    }
    // Single pane: the detail or the comparison is the page while a row is selected.
    if (comparing) {
      return html`<section class="detail-pane">
        ${this._renderCompare(lang)}
      </section>`;
    }
    if (this._selected !== null) {
      return html`<section class="detail-pane">
        ${this._renderDetail(lang)}
      </section>`;
    }
    return this._renderListPane(lang, view);
  }

  /** The text of the action-error banner (UI-SPEC Banners, E6 error). */
  private _actionErrorText(lang: Lang): string {
    const code = this._actionError;
    if (code === "not_loaded") {
      return t(lang, "error.not_loaded");
    }
    return t(lang, "error.generic", { code: code ?? "unknown" });
  }

  /** One banner by kind, in the stack order (UI-SPEC Banners). */
  private _renderBanner(kind: BannerKind, lang: Lang) {
    switch (kind) {
      case "reload_required":
        return html`<pg-banner
          class="reload-required"
          variant="info"
          .text=${t(lang, "banner.reload_required")}
          .actionLabel=${t(lang, "banner.reload_action")}
          @pg-action=${this._onReload}
        ></pg-banner>`;
      case "offline":
        return html`<pg-banner
          class="offline"
          variant="info"
          .text=${t(lang, "banner.offline")}
        ></pg-banner>`;
      case "conflict":
        return html`<pg-banner
          class="conflict"
          variant="danger"
          .text=${t(lang, "banner.conflict")}
          .actionLabel=${t(lang, "banner.conflict_action")}
          @pg-action=${this._onBannerReload}
        ></pg-banner>`;
      case "action_error":
        return html`<pg-banner
          class="action-error"
          variant="danger"
          .text=${this._actionErrorText(lang)}
        ></pg-banner>`;
    }
  }

  private _renderBanners(lang: Lang) {
    const kinds = bannerStack({
      reloadRequired: this._reloadRequired,
      offline: this.hass.connected !== true,
      conflict: this._detailError === "conflict" || this._devConflict || this._captureConflict,
      actionError: this._actionError !== null,
    });
    if (kinds.length === 0) {
      return nothing;
    }
    return html`<div class="banners">
      ${kinds.map((kind) => this._renderBanner(kind, lang))}
    </div>`;
  }

  private _renderState(lang: Lang, view: ListView<CandidateRow>) {
    switch (view.kind) {
      case "loading":
        return this._renderLoading(lang);
      case "error":
        return this._renderError(lang);
      case "not_loaded":
        return this._renderNotLoaded(lang);
      case "forbidden":
        return this._renderForbidden(lang);
      case "empty":
        return this._renderEmpty(lang);
      default:
        return this._renderPopulated(lang, view);
    }
  }

  protected render() {
    if (!this.hass) {
      // Before hass is set the root renders only its background (UI-SPEC
      // Layout): no unthemed frame, no white flash in dark themes.
      return nothing;
    }
    const lang = this._lang;
    const reviewView = listView<CandidateRow>({
      rows: this._rows,
      loading: this._loading,
      error: this._error,
    });
    const twoPane = reviewView.kind === "populated" && this._wide;
    const showBack =
      !this._wide &&
      (this._comparing || this._selected !== null || this._devSelected !== null);
    const compareName =
      this._compareA?.name ?? t(lang, "candidate.unnamed");
    const rtl =
      typeof document !== "undefined" &&
      getComputedStyle(document.documentElement).direction === "rtl";
    return html`
      <pg-toolbar
        .hass=${this.hass}
        .narrow=${this.narrow}
        .showBack=${showBack}
        .refreshLabel=${this._tab === "review" && !this._comparing
          ? t(lang, "nav.refresh")
          : t(lang, "nav.refresh_tab")}
        .backLabel=${this._comparing
          ? t(lang, "nav.back_compare", { name: compareName })
          : this._tab === "review"
            ? t(lang, "nav.back")
            : t(lang, "nav.back_devices")}
        @pg-refresh=${this._onRefresh}
        @pg-back=${this._onBack}
      ></pg-toolbar>
      <pg-tabs
        .lang=${lang}
        .ids=${["review", "capture", "devices"]}
        .active=${this._tab}
        .rtl=${rtl}
        @pg-tab=${this._onTab}
      ></pg-tabs>
      <main class="body">
        ${this._renderBanners(lang)}
        ${this._tab === "review"
          ? html`<div
              class="content ${twoPane ? "two-pane" : ""}"
              role="tabpanel"
              id="panel-review"
              aria-labelledby="tab-review"
            >
              ${this._renderState(lang, reviewView)}
            </div>`
          : this._tab === "capture"
            ? html`<div
                class="content"
                role="tabpanel"
                id="panel-capture"
                aria-labelledby="tab-capture"
                aria-busy=${this._captureLoading ? "true" : nothing}
              >
                <pg-capture-tab
                  .lang=${lang}
                  .tz=${this.hass.config.time_zone}
                  .wide=${this._wide}
                  .targets=${this._capture?.targets ?? null}
                  .targetsLoading=${this._captureLoading && this._capture === null}
                  .targetsError=${this._captureError}
                  .open=${this._capture?.open ?? null}
                  .latest=${this._capture?.latest ?? null}
                  .trace=${this._captureTrace}
                  .traceLoading=${this._captureTraceLoading}
                  .state=${this._captureStateValue()}
                  .reasonCode=${this._capture?.open ? null : (this._capture?.latest?.reason_code ?? null)}
                  .maxOpenMin=${this._capture?.max_open_min ?? 60}
                  .target=${session.capture.target}
                  .name=${session.capture.newName}
                  .targetGone=${this._captureTargetGone}
                  .pending=${this._capturePending}
                  .canStart=${this._captureCanStart()}
                  .errorText=${this._captureActionError}
                  .disabled=${actionsDisabled({
                    connected: this.hass.connected === true,
                    pending: this._capturePending !== null,
                  })}
                  .rangeS=${session.residual.rangeS}
                  .residual=${session.residual.answer}
                  .residualLoading=${this._residualLoading}
                  .residualError=${this._residualError}
                  .draft=${session.draft}
                  .preview=${session.capture.preview}
                  .previewLoading=${session.capture.previewLoading}
                  .previewError=${session.capture.previewError}
                  .previewErrorCode=${this._previewErrCode}
                  .previewReason=${this._previewReasonText()}
                  .stale=${this._previewStale()}
                  .creating=${session.capture.creating}
                  .createError=${session.capture.createError}
                  .saved=${session.capture.saved}
                  .resnap=${session.capture.resnap}
                  .createReady=${this._createReady()}
                  @pg-target=${this._onCaptureTarget}
                  @pg-start=${this._onCaptureStart}
                  @pg-stop=${this._onCaptureStop}
                  @pg-cancel=${this._onCaptureCancel}
                  @pg-check=${this._onCaptureCheck}
                  @pg-retry=${this._onCaptureCheck}
                  @pg-delete=${this._onCaptureDelete}
                  @pg-reassign=${this._onCaptureReassign}
                  @pg-range=${this._onResidualRange}
                  @pg-page=${this._onResidualPage}
                  @pg-zoom=${this._onResidualZoom}
                  @pg-residual-retry=${this._onResidualRetry}
                  @pg-draft=${this._onDraft}
                  @pg-pan=${this._onDraftPan}
                  @pg-preview=${this._onPreview}
                  @pg-create=${this._onCreate}
                  @pg-open-review=${this._onOpenReview}
                ></pg-capture-tab>
              </div>`
            : html`<div
                class="content"
                role="tabpanel"
                id="panel-devices"
                aria-labelledby="tab-devices"
              >
                <pg-devices-tab
                .lang=${lang}
                .tz=${this.hass.config.time_zone}
                .wide=${this._wide}
                .rows=${session.devices.rows}
                .loading=${session.devices.loading}
                .error=${session.devices.error}
                .selected=${this._devSelected}
                .detail=${this._devDetail}
                .detailLoading=${this._devDetailLoading}
                .detailError=${this._devDetailError}
                .report=${this._report}
                .reportLoading=${this._reportLoading}
                .reportError=${this._reportError}
                .compare=${this._compareView()}
                .checking=${this._devDetailLoading}
                .disabled=${actionsDisabled({
                  connected: this.hass.connected === true,
                  pending: this._dialogPending,
                })}
                @pg-select=${this._onDeviceSelect}
                @pg-retry=${this._onRetryDevices}
                @pg-report-retry=${this._onRetryReport}
                @pg-check=${this._onRetryDeviceDetail}
                @pg-action=${this._onAction}
                @pg-change=${this._onCompareChange}
                @pg-close=${this._onCloseCompare}
                @pg-reread=${this._onCompareReread}
              ></pg-devices-tab>
            </div>`}
      </main>
      <pg-toast></pg-toast>
      <pg-rename-dialog
        .lang=${lang}
        .dialogKind=${"rename"}
        .heading=${t(lang, "rename.title")}
        .initialName=${this._detail?.candidate.name ?? ""}
        .firstLabel=${this._detail?.candidate.first_label ?? null}
        .pending=${this._dialogPending}
        .errorText=${this._dialogError}
        @pg-submit=${this._onDialogSubmit}
        @pg-cancel=${this._onDialogCancel}
      ></pg-rename-dialog>
      <pg-confirm-dialog
        .lang=${lang}
        .dialogKind=${"confirm"}
        .heading=${t(lang, "confirm.title")}
        .initialName=${this._detail?.candidate.name ?? ""}
        .status=${this._detail?.candidate.status ?? "validated"}
        .gate=${this._detail?.candidate.gate ?? null}
        .pending=${this._dialogPending}
        .errorText=${this._dialogError}
        @pg-submit=${this._onDialogSubmit}
        @pg-cancel=${this._onDialogCancel}
      ></pg-confirm-dialog>
      <pg-merge-dialog
        .lang=${lang}
        .dialogKind=${"merge"}
        .heading=${t(lang, "merge.title", { name: this._detailName(lang) })}
        .rows=${this._mergeRows()}
        .targetId=${this._detail?.candidate.signature_id ?? ""}
        .pending=${this._dialogPending}
        .errorText=${this._dialogError}
        @pg-submit=${this._onDialogSubmit}
        @pg-cancel=${this._onDialogCancel}
      ></pg-merge-dialog>
      <pg-dismiss-dialog
        .lang=${lang}
        .dialogKind=${"dismiss"}
        .heading=${t(lang, "dismiss.title", { name: this._detailName(lang) })}
        .pending=${this._dialogPending}
        .errorText=${this._dialogError}
        @pg-submit=${this._onDialogSubmit}
        @pg-cancel=${this._onDialogCancel}
      ></pg-dismiss-dialog>
      <pg-compare-dialog
        .lang=${lang}
        .heading=${t(lang, "compare.title", {
          name: this._compareOpener?.name ?? t(lang, "candidate.unnamed"),
        })}
        .candidates=${this._candidatePicks()}
        .devices=${this._devicePicks()}
        .opener=${this._compareOpener
          ? { kind: this._compareOpener.kind, id: this._compareOpener.id }
          : null}
        .pending=${false}
        .errorText=${session.devices.error
          ? t(lang, "error.generic", { code: session.devices.error })
          : null}
        @pg-submit=${this._onCompareSubmit}
        @pg-cancel=${this._onCompareCancel}
      ></pg-compare-dialog>
      <pg-capture-delete-dialog
        .lang=${lang}
        .dialogKind=${"capdel"}
        .heading=${t(lang, "capdel.title")}
        .pending=${this._captureDialogPending}
        .errorText=${this._captureDialogError}
        @pg-submit=${this._onCaptureDialogSubmit}
        @pg-cancel=${this._onCaptureDialogCancel}
      ></pg-capture-delete-dialog>
      <pg-capture-reassign-dialog
        .lang=${lang}
        .dialogKind=${"capre"}
        .heading=${t(lang, "capre.title")}
        .targets=${this._capture?.targets ?? null}
        .initialTarget=${session.capture.target}
        .initialName=${session.capture.newName}
        .pending=${this._captureDialogPending}
        .errorText=${this._captureDialogError}
        @pg-submit=${this._onCaptureDialogSubmit}
        @pg-cancel=${this._onCaptureDialogCancel}
      ></pg-capture-reassign-dialog>
    `;
  }
}

if (!customElements.get("powerguesser-panel")) {
  customElements.define("powerguesser-panel", PowerguesserPanel);
}
