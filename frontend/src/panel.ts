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
  acceptProposal,
  cancelBackfill,
  cancelCapture,
  captureResidual,
  captureState,
  captureTrace,
  confirmCandidate,
  compareTargets,
  createCapture,
  deleteCapture,
  discardProposal,
  dismissCandidate,
  dismissOccurrence,
  errorCode,
  fetchInfo,
  fetchShareFile,
  getBackfillState,
  getCandidate,
  getDevice,
  getReport,
  getShareState,
  listCandidates,
  listDevices,
  mergeCandidates,
  previewCapture,
  rawCode,
  reassignCapture,
  removeBackfill,
  renameCandidate,
  restoreOccurrence,
  setShareCategory,
  setShareConsent,
  startBackfillPreview,
  startCapture,
  startMerge,
  startShareBuild,
  uploadConsent,
  uploadNow,
  uploadRevoke,
  uploadSchedule,
  stopCapture,
  undoMerge,
  writeBackfill,
  renameDevice,
  rollbackDevice,
  SHARE_CATEGORIES,
  type BackfillJob,
  type BackfillPreview,
  type BackfillRecord,
  type BackfillResult,
  type BackfillState,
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
  type DismissAnswer,
  type HomeAssistant,
  type MergeCandidate,
  type MergeSource,
  type MergeTarget,
  type PanelInfo,
  type PowerguesserInfo,
  type PreviewAnswer,
  type ReportView,
  type ResidualAnswer,
  type ShareState,
  type Target,
  type TargetKind,
} from "./lib/api.ts";
import { formatBytes, formatWhen } from "./lib/format.ts";
import type { StringKey } from "./i18n/en.ts";
import {
  SHARE_POLL_MS,
  exportFileName,
  shareRefusalKey,
  shareViewState,
  shouldPollShare,
  uploadAttemptVerdict,
  uploadNowState,
  uploadOutcomeMessage,
  uploadRefusalKey,
  type UploadAttempt,
} from "./lib/share-view.ts";
import { CONSENT_TEXT_VERSION } from "./lib/privacy-facts.ts";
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
import { refusalKey, shouldPollBackfill } from "./lib/backfill-view.ts";
import {
  renameSubmitOutcome,
  rollbackSubmitOutcome,
  type SubmitResult,
} from "./lib/devices-view.ts";
import {
  actionOutcome,
  actionsDisabled,
  afterAction,
  afterReloadList,
  bannerStack,
  detailOutcome,
  dismissToastKey,
  focusAfterRemoval,
  focusAfterRestore,
  initialSelection,
  listView,
  refreshFailureSurface,
  toastKey,
  type BannerKind,
  type ComparePickRow,
  type DialogKind,
  type FocusTarget,
  type ListView,
  type RestoreFocusTarget,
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
import "./components/pg-share-tab.ts";
import "./components/pg-training-tab.ts";
import "./components/pg-capture-delete-dialog.ts";
import "./components/pg-capture-reassign-dialog.ts";
import "./components/pg-rename-dialog.ts";
import "./components/pg-confirm-dialog.ts";
import "./components/pg-merge-dialog.ts";
import "./components/pg-merge-device-dialog.ts";
import "./components/pg-merge-undo-dialog.ts";
import "./components/pg-rollback-dialog.ts";
import "./components/pg-backfill-dialog.ts";
import "./components/pg-backfill-remove-dialog.ts";
import "./components/pg-dismiss-dialog.ts";
import "./components/pg-compare-dialog.ts";
import "./components/pg-compare.ts";
import "./components/pg-toast.ts";
import "./components/pg-occurrence-dismiss-dialog.ts";
import type { PgDialog } from "./components/pg-dialog.ts";
import type { PgOccurrenceDismissDialog } from "./components/pg-occurrence-dismiss-dialog.ts";
import { TOAST_ACTION_MS, type ToastAction } from "./components/pg-toast.ts";
import type { PgToast } from "./components/pg-toast.ts";
import type { Occurrence } from "./components/pg-runs-table.ts";
import type { PgCandidateDetail } from "./components/pg-candidate-detail.ts";
import type { PgCandidateList } from "./components/pg-candidate-list.ts";
import type { PgDeviceList } from "./components/pg-device-list.ts";
import type { PgDeviceDetail } from "./components/pg-device-detail.ts";
import type { PgRenameDialog } from "./components/pg-rename-dialog.ts";
import type { ProposalPending } from "./components/pg-proposal-card.ts";
import type { PgCompareDialog } from "./components/pg-compare-dialog.ts";
import type { PgShareTab, ShareLoadState } from "./components/pg-share-tab.ts";
import type { PgTrainingTab } from "./components/pg-training-tab.ts";
import { nextRoute } from "./lib/panel-route.ts";

// A bundle cannot contain its own hash (RESEARCH Pitfall 2): read the hash of
// the bytes actually executing from the `?v=` of the module URL (A-02).
const LOADED_HASH = hashFromModuleUrl(import.meta.url);

// The two-pane breakpoint (UI-SPEC Responsive Contract), matched in JS only to
// decide the initial selection.
const WIDE_MIN_PX = 840;

/** The detail of a `pg-occurrence-dismiss` event from the runs table (UI-SPEC S17). */
interface OccurrenceDismissDetail {
  start_ms: number;
  plug_labelled: boolean;
  when_ms: number;
  origin: string;
}

// The in-Home-Assistant navigation target a Training-tab action can ask for
// (S54, S59, D-24, D-30, S81). Plan 22-08 removed the last one: every refusal's
// next action now lands on a panel card or the consent block, so no table of
// absolute HA paths (and no `history.pushState`) remains here. The committed
// bundle therefore carries no contiguous absolute path at all.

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
  // The S26 Review merge-into-device picker (D-09b): the eligible targets from the
  // list read, the hidden-by-merge count, the open/in-flight/error flags and the
  // candidate captured when it opens (a reload can clear `_detail` meanwhile).
  private _mergeTargets: MergeTarget[] = [];
  private _mergeHiddenN = 0;
  private _reviewMergeOpen = false;
  private _reviewMergePending = false;
  private _reviewMergeError: string | null = null;
  private _reviewMergeConflict = false;
  private _reviewMergeTarget: CandidateRow | null = null;
  // The hinted device to pre-check when the S26 picker opens (S62); null for the
  // shipped "Merge into device…" opener, so it checks nothing.
  private _reviewMergePreselect: string | null = null;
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
  // The active tab (D-14) is component state. A known sub-path of the panel's URL
  // (`lib/panel-route.ts`, D-09) selects a tab once, when Home Assistant hands the
  // route over; a tab chosen by hand never writes the URL, so the `{ pg: detail }`
  // entry stays the only pushed history entry.
  private _tab: TabId = "review";
  // The last route path `_applyRoute` handled (normalised); a path is applied once.
  private _routeHandled: string | null = null;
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
  // The proposal accept/discard in flight, the typed error shown on the S15
  // card and the stale banner shown when a proposal answers `conflict`
  // (PROP-01, UI-SPEC S15, S23).
  private _devProposalPending: ProposalPending = null;
  private _devProposalError: string | null = null;
  private _devProposalConflict = false;
  // The S25 device merge dialog (D-09a): open flag, in-flight lock, typed error,
  // the stale-start banner flag, and the device/candidates captured when it opens
  // (a reload can clear `_devDetail` while the dialog is open).
  private _devMergeOpen = false;
  private _devMergePending = false;
  private _devMergeError: string | null = null;
  private _devMergeConflict = false;
  private _devMergeUuid: string | null = null;
  private _devMergeExpectV: number | null = null;
  private _devMergeCandidates: MergeCandidate[] = [];

  // The S29 undo dialog (D-15, MRG-07): the in-flight lock, the typed error, the
  // stale/refused banner flags and the device uuid + guard token captured at open.
  private _undoPending = false;
  private _undoError: string | null = null;
  private _undoStale = false;
  private _undoBlocked = false;
  private _undoUuid: string | null = null;
  private _undoExpectV: number | null = null;

  // The S79 roll-back dialog (SET-08, D-17): the open flag, the target version
  // and its `undoes_merge` (the merge-note paragraph), the in-flight lock, the
  // typed error, the stale-banner flag and the device uuid + active-version
  // guard captured when the dialog opened.
  private _rbkOpen = false;
  private _rbkTargetV: number | null = null;
  private _rbkUndoesMerge = false;
  private _rbkPending = false;
  private _rbkError: string | null = null;
  private _rbkStale = false;
  private _rbkUuid: string | null = null;
  private _rbkExpectV: number | null = null;
  // The S80 device rename (SET-09, D-18, D-27): the in-flight lock, the typed
  // error, the stale-banner flag and the device uuid + name token captured when
  // the dialog opened (the token is the detail's `name_expect`).
  private _devRenamePending = false;
  private _devRenameError: string | null = null;
  private _devRenameConflict = false;
  private _devRenameUuid: string | null = null;
  private _devRenameExpect: string | null = null;
  // The back-fill surface (Phase 15; D-08, D-11, BKF-01..05): the selected
  // device's read state and its latest-read sequence guard, the 10 s poll while
  // a job runs, the in-flight action, the dialogs' typed error, the refusal
  // banner code, the two stale-banner flags, the preview token and written_at
  // captured while a dialog is open, the acknowledgement, and the device the
  // open dialog acts on.
  private _bkfState: BackfillState | null = null;
  private _bkfRequestSeq = 0;
  private _bkfPoll: number | null = null;
  private _bkfPending: "start" | "write" | "remove" | "cancel" | null = null;
  private _bkfDialogError: string | null = null;
  private _bkfRefusal: string | null = null;
  private _bkfStale = false;
  private _bkfRemoveStale = false;
  private _bkfExpect: string | null = null;
  private _bkfAck = false;
  private _bkfWrittenAt: string | null = null;
  private _bkfUuid: string | null = null;
  // The occurrence dismissal (DISM-01, DISM-04): the start_ms whose request is
  // in flight (its row button shows the pending label), and the stale-run banner
  // flag raised when Dismiss or Undo answers `conflict` (UI-SPEC S23).
  private _occPendingStart: number | null = null;
  private _occConflict = false;
  // The tombstone id whose restore is in flight (the S21 row's pending label).
  private _occPendingRestore: string | null = null;
  // The S20 plug-labelled confirm dialog state (DISM-05): the run it acts on,
  // its target, its in-flight lock and its typed error line.
  private _occDialogDetail: OccurrenceDismissDetail | null = null;
  private _occDialogTarget: Target | null = null;
  private _occDialogPending = false;
  private _occDialogError: string | null = null;
  // The Devices tab's validation report (D-17) and its read state.
  private _report: ReportView | null = null;
  private _reportLoading = false;
  private _reportError: string | null = null;
  private _reportRequestSeq = 0;
  // Compare (D-12, D-14): the picker's opener and the active comparison.
  private _compareOpener: ComparePickRow | null = null;
  // The hinted device to pre-check when the Compare picker opens (S62); null for
  // the shipped "Compare with…" openers, so they check nothing.
  private _comparePreselect: Target | null = null;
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
  // The Share tab (Phase 16; SHARE-01, SHARE-03, SHARE-04; D-13..D-16): the
  // server read model and what the first read decided, the three in-flight
  // writes, the build status line, the one refusal banner (key plus the raw
  // values its placeholders need), the conflict banner, the 3 s poll, and the
  // latest-read-wins counter. `_shareBusy` is a re-read in flight (old content
  // stays under aria-busy); `_shareBusySeq` is the seq of the latest busy read,
  // which alone lowers it. `_shareAttempt` is the build attempt the status line
  // follows: whether its job was seen running. `_shareOwnsActionError` marks the
  // action-error banner as raised here so leaving the tab clears it.
  private _shareState: ShareState | null = null;
  private _shareLoad: ShareLoadState = "loading";
  private _shareBusy = false;
  private _shareConsentPending = false;
  private _shareCategoryPending = false;
  private _shareDownloadPending = false;
  private _shareStatus: "building" | "done" | null = null;
  private _shareAttempt: { sawRunning: boolean } | null = null;
  private _shareRefusal: {
    key: StringKey;
    code: string | null;
    limitBytes: number | null;
  } | null = null;
  private _shareConflict = false;
  // Upload consent (Phase 17; UPL-01; UI-SPEC S44, S50): the consent write in
  // flight and the one upload banner (key, the placeholders it needs, and whether
  // it carries the reload action). It renders on the Share tab only, next to the
  // share banners, and clears when the tab is left and at the start of every
  // upload write.
  private _uploadConsentPending = false;
  // The withdrawal (revoke) write in flight (UPL-03, UI-SPEC S48).
  private _uploadRevokePending = false;
  // The Upload profile now write in flight (UPL-01, UI-SPEC S45), from the press
  // until the server answers with the running job.
  private _uploadNowPending = false;
  // The weekly-schedule write in flight (UPL-02, UI-SPEC S46).
  private _uploadSchedulePending = false;
  // The user's own upload attempt (review 8d880fc, T-17-44), the Phase 16
  // `_shareAttempt` pattern: the server's `last_attempt_ms` as it was when the
  // press was made. The attempt settles on the first committed read with no
  // upload job running and a different `last_attempt_ms`, shows its outcome once
  // and clears; once the server accepted the press, the first read with the job
  // gone and `last_attempt_ms` unchanged drops it silently (the attempt recorded
  // nothing). Server values only: the browser clock is never compared with the
  // Home Assistant host's. In memory, cleared by a refusal, an error, a
  // withdrawal and leaving the Share tab.
  private _uploadAttempt: UploadAttempt | null = null;
  private _uploadBanner: {
    key: StringKey;
    params: Record<string, string>;
    reload: boolean;
  } | null = null;
  private _sharePoll: number | null = null;
  private _shareRequestSeq = 0;
  private _shareBusySeq = 0;
  private _shareOwnsActionError = false;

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
    // Home Assistant detaches and re-attaches the panel: a build that was
    // running when it left resumes its poll (D-13); the gate decides.
    this._scheduleSharePoll();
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
    this._stopBackfillPoll();
    this._stopSharePoll();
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
    this._occPendingStart = null;
    this._occPendingRestore = null;
    this._occConflict = false;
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
        if (this._tab === "share") {
          // The poll stopped while offline: one read resumes it (D-13).
          void this._loadShareState({ busy: false });
        }
      }
      this._wasConnected = connected;
    }
    // Applied here, before the render, so a cold deep link never paints Review
    // first. Only once `hass` is set: `render()` returns nothing before that.
    if (this.hass) {
      this._applyRoute();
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
      const previousSelected = this._selected;
      if (this._rows === null) {
        // The first load: the two-pane layout selects the first row.
        this._selected = initialSelection(ids, this._wide);
      } else {
        // A reload keeps the selection only while it is still listed (D-10).
        this._selected = afterReloadList(this._selected, ids, this._wide).select;
      }
      if (
        previousSelected !== null &&
        previousSelected !== this._selected &&
        this._tab !== "devices"
      ) {
        // A refresh that replaced the selection (the old row vanished and
        // `afterReloadList` picked the first row) never runs `_clearDetail` on
        // the kept-selection path, so the old selection's occurrence guards
        // would otherwise strand on the new one: settle them so a stale
        // dismiss/restore completion drops cleanly (review round 4, #13).
        this._settleOccurrenceTransients();
      }
      this._rows = list.candidates;
      this._total = list.total;
      this._truncated = list.truncated;
      this._orphanCount = list.orphan_count;
      this._mergeTargets = list.merge_targets ?? [];
      this._mergeHiddenN = list.merge_hidden_n ?? 0;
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
      } else {
        if (
          hadRows &&
          previousSelected !== null &&
          previousSelected !== this._devSelected
        ) {
          // A reload that replaced the selection (the old uuid vanished and
          // `afterReloadList` picked the first row) leaves the old selection's
          // transients in place — `_clearDeviceDetail` runs only when the
          // selection becomes null. Settle them so a stale Accept/Discard or
          // Dismiss/Undo completion cannot strand its pending guard or stale
          // banner on the new selection (review round 4, #12/#13).
          this._settleProposalTransients();
          if (this._tab === "devices") {
            this._settleOccurrenceTransients();
          }
        }
        if (this._tab === "devices") {
          this._ensureDeviceDetail();
        }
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

  /** Open the Compare picker for the item under view (S4). A hint passes the
   *  device to pre-check (S62); every shipped opener passes none, so the picker
   *  opens with nothing selected. */
  private _openCompare = (
    opener: ComparePickRow,
    preselect: Target | null = null,
  ): void => {
    this._compareOpener = opener;
    this._comparePreselect = preselect;
    this.requestUpdate();
    void this.updateComplete.then(() => this._compareDialogEl()?.open());
  };

  /** Open the Compare picker from whichever detail is on screen. */
  private _onCompareAction = (): void => {
    this._comparePreselect = null;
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
    this._comparePreselect = null;
    this.requestUpdate();
  };

  private _onCompareSubmit = (event: Event): void => {
    const choice = (event as CustomEvent<{ choice: Target | null }>).detail?.choice;
    const opener = this._compareOpener;
    const dialog = this._compareDialogEl();
    this._compareOpener = null;
    this._comparePreselect = null;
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
    this._comparePreselect = null;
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
    this._comparePreselect = null;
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
    this._devProposalPending = null;
    this._devProposalError = null;
    this._devProposalConflict = false;
    this._devMergeOpen = false;
    this._devMergePending = false;
    this._devMergeError = null;
    this._devMergeConflict = false;
    this._devMergeUuid = null;
    this._devMergeExpectV = null;
    this._devMergeCandidates = [];
    this._undoPending = false;
    this._undoError = null;
    this._undoStale = false;
    this._undoBlocked = false;
    this._undoUuid = null;
    this._undoExpectV = null;
    // The S79 roll-back and S80 rename transients of the previous device: a
    // banner or a stale flag never carries over to another device.
    this._rbkOpen = false;
    this._rbkTargetV = null;
    this._rbkUndoesMerge = false;
    this._rbkPending = false;
    this._rbkError = null;
    this._rbkStale = false;
    this._rbkUuid = null;
    this._rbkExpectV = null;
    this._devRenamePending = false;
    this._devRenameError = null;
    this._devRenameConflict = false;
    this._devRenameUuid = null;
    this._devRenameExpect = null;
    this._occPendingStart = null;
    this._occPendingRestore = null;
    this._occConflict = false;
    // The back-fill transients of the previous device: the poll stops and the
    // state, banners, captured tokens and acknowledgement clear, so device A's
    // banner or preview never shows on device B (D-08, review round 1).
    this._stopBackfillPoll();
    this._bkfState = null;
    this._bkfPending = null;
    this._bkfDialogError = null;
    this._bkfRefusal = null;
    this._bkfStale = false;
    this._bkfRemoveStale = false;
    this._bkfExpect = null;
    this._bkfAck = false;
    this._bkfWrittenAt = null;
    this._bkfUuid = null;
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
        // A fresh read replaces the card's proposal, so its error line clears.
        this._devProposalError = null;
        // Follow every device-detail load with a back-fill state read, so a
        // device with a running job resumes its poll on return (D-08).
        void this._loadBackfillState(id);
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
        } else if (this._devDetail !== null) {
          // A failed RE-read of an already-loaded detail rides the Phase 13
          // action-error banner, so the S27 card stays visible with the error
          // above it (UI-SPEC S27 error); a first read with no detail shows the
          // detail-error block instead.
          this._actionError = code;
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

  /** The update banner's Reload: navigate to the current URL with a
   *  `ha_cache_bust` timestamp so the shell and the new panel module are
   *  fetched again, not served from a cache (the folded reload todo).
   *
   *  This is the CONTEXT fix shape and nothing more: it does not unregister
   *  service workers and does not clear Cache Storage. The 16-03 container run
   *  proved the navigation mechanism but could not reproduce the stale module
   *  or exercise Home Assistant's service worker, so the owner decided to ship
   *  this shape (2026-12-08); the root-cause proof is the 0.6.0 beta or
   *  reference-install upgrade check after shipping. */
  private _onReload = (): void => {
    const url = new URL(location.href);
    url.searchParams.set("ha_cache_bust", String(Date.now()));
    location.replace(url.toString());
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
      // when a device detail is open, re-read it in place under aria-busy. It also
      // fans a re-read out to the two Devices-tab settings cards (S70; 22-UI-REVIEW
      // Top 3 #3), so the Phase power and Plug sessions cards never go stale on a
      // toolbar Refresh (the training branch below does the same for its cards).
      this._devDetailRequestedFor = null;
      void this._loadDevices();
      void this._loadReport();
      this._devicesTabEl()?.refresh();
      return;
    }
    if (this._tab === "capture") {
      // Refresh reloads the target list, capture state in place (UI-SPEC Refresh).
      this._captureActionError = null;
      void this._loadCapture();
      void this._loadResidual();
      return;
    }
    if (this._tab === "share") {
      // Refresh on the Share tab re-reads the share state only: old content
      // stays under aria-busy, and it never falls through to the Review list
      // reload or its traces (UI-SPEC Refresh).
      this._actionError = null;
      this._shareOwnsActionError = false;
      void this._loadShareState();
      return;
    }
    if (this._tab === "training") {
      // Refresh on the Training tab re-reads the tab's own state and history
      // through its refresh(); it never falls through to the Review list reload
      // or its traces (review Antigravity MEDIUM L474@45c1e89).
      this._trainingEl()?.refresh();
      return;
    }
    // Refresh re-reads the selected candidate as well as the list.
    void this._loadList(true);
    // The toolbar Refresh also re-reads an open Power traces card in place
    // (UI-SPEC S2 Stale), without dropping its loaded tiles.
    this._detailEl()?.refreshTraces();
  };

  /** Apply the route Home Assistant handed over (D-09), once per path.
   *
   *  A known sub-path selects the Training tab and, after it rendered, moves the
   *  focus to the linked card; an unknown, empty or missing one opens Review. The
   *  path only selects and focuses: nothing is started, granted or saved by it.
   *  The handled path is stored first, so the route is never applied again.
   *
   *  Home Assistant's own navigation has already put a new history entry on top, so
   *  an open narrow detail is closed WITHOUT popping: the pushed flag is cleared
   *  first, which makes `_leaveNarrowDetail` take its clear-only path (going back
   *  would return to the linked URL and apply it again). `_onTab` is not left to do
   *  it: it leaves the detail only while the flag is set, and it returns early when
   *  the tab is already active, as with a bare link opened from a Review detail. The
   *  old detail entry stays in the browser history. The two-pane layout keeps its
   *  selection, because the list is on the page anyway. */
  private _applyRoute(): void {
    const step = nextRoute(this._routeHandled, this.route);
    if (!step.apply) {
      return;
    }
    this._routeHandled = step.handled;
    if (!this._wide) {
      this._pushedHistory = false;
      if (this._comparing) {
        this._closeCompare();
      }
      this._leaveNarrowDetail();
    }
    this._onTab(new CustomEvent("pg-tab", { detail: step.target?.tab ?? "review" }));
    const focus = step.target?.focus;
    if (focus !== undefined) {
      void this.updateComplete.then(() => {
        this._trainingEl()?.focusSettingsTarget(focus);
      });
    }
  }

  /** Switch tabs (D-14).
   *
   *  A tab switch while the narrow detail view is open behaves like Back first:
   *  the pushed `{ pg: "detail" }` entry is popped (exactly the existing back
   *  path) and then the tab changes. Switching from a tab with no detail open
   *  pushes nothing. The active tab is component state; a tab chosen by hand
   *  never writes the URL (a known route sub-path selects one, see
   *  `_applyRoute`). Each tab keeps its own state while another is shown. */
  private _onTab = (event: Event): void => {
    const id = (event as CustomEvent<string>).detail;
    if (
      id !== "review" &&
      id !== "capture" &&
      id !== "devices" &&
      id !== "share" &&
      id !== "training"
    ) {
      return;
    }
    if (id === this._tab) {
      return;
    }
    const leavingShare = this._tab === "share";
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
    // A stale banner belongs to the surface that raised it: a Devices proposal
    // conflict or a Review stale-run banner must not keep rendering (with an
    // action that reloads a hidden detail) on an unrelated tab (review round 4,
    // #10).
    this._devProposalConflict = false;
    this._occConflict = false;
    // Leaving the Devices tab stops the back-fill poll and clears its banners
    // (D-08: the poll stops when the tab hides).
    if (id !== "devices") {
      this._stopBackfillPoll();
      this._bkfRefusal = null;
      this._bkfStale = false;
      this._bkfRemoveStale = false;
    }
    // Leaving the Share tab stops its poll and clears the Share banners while
    // the Share state is kept (D-13).
    if (leavingShare) {
      this._leaveShareTab();
    }
    if (id === "share") {
      // On tab show the Share tab re-reads its state (UI-SPEC S32); the old
      // state, when there is one, stays under aria-busy.
      this._actionError = null;
      this._shareOwnsActionError = false;
      void this._loadShareState();
    } else if (id === "devices") {
      this._ensureDeviceDetail();
    } else if (id === "capture") {
      // On tab show the Capture tab re-reads its state (UI-SPEC S7) and the
      // residual chart reloads its window in place (S9).
      void this._loadCapture();
      void this._loadResidual();
    } else if (id === "training") {
      // Switching to the Training tab clears a stale action-error banner, as the
      // Share switch does (D-14/D-16).
      this._actionError = null;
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
    this._devProposalConflict = false;
    this._devProposalPending = null;
    this._devProposalError = null;
    this._clearDeviceDetail();
    this._devSelected = id;
    if (!this._wide) {
      // Single pane: one pushed history entry gives the back button its way home.
      this._pushDetailHistory();
    }
    this._ensureDeviceDetail();
    this.requestUpdate();
  };

  /** Accept update on the S15 card (PROP-01, D-03): the panel owns the request,
   *  the card only dispatches the event. */
  private _onProposalAccept = (): void => {
    void this._submitProposal("accept");
  };

  /** Discard update on the S15 card (PROP-01, D-03). */
  private _onProposalDiscard = (): void => {
    void this._submitProposal("discard");
  };

  /** Send Accept/Discard with `expect` = the proposal's `proposed_at`. Both
   *  buttons lock while it is in flight; success re-reads the list and detail so
   *  the card and the row chip disappear on that read, then focus moves to the
   *  device name. A `conflict` keeps the card, applies nothing and raises
   *  `banner.prop_stale`; any other code shows the card's error line (S15, S23). */
  private async _submitProposal(kind: "accept" | "discard"): Promise<void> {
    const detail = this._devDetail;
    const proposal = detail?.proposal ?? null;
    if (detail === null || proposal === null || this._devProposalPending !== null) {
      return;
    }
    const uuid = detail.device.uuid;
    // Read the proposal's source into a local before the request, so a re-read
    // after the await can never switch the toast choice (review L481@3fab1ca).
    const source = proposal.source;
    this._devProposalPending = kind;
    this._devProposalError = null;
    // A fresh attempt clears any earlier stale-conflict banner, so a banner from a
    // previous conflict does not survive a later successful Accept/Discard
    // (review round 2, #16).
    this._devProposalConflict = false;
    this.requestUpdate();
    try {
      if (kind === "accept") {
        await acceptProposal(this.hass, uuid, proposal.proposed_at);
      } else {
        await discardProposal(this.hass, uuid, proposal.proposed_at);
      }
      // A device switch mid-flight clears `_devProposalPending`; the stale
      // completion must not unlock or overwrite the new selection with a toast,
      // a conflict reset, a list reload or a focus move (review round 3, #12).
      if (this._devSelected !== uuid) {
        return;
      }
      this._devProposalPending = null;
      this._devProposalConflict = false;
      this._showProposalToast(kind, detail.device.name, source);
      // Re-read the list and the open detail: the card and the row chip go away
      // on that read (server truth).
      this._devDetailRequestedFor = null;
      await this._loadDevices();
      void this.updateComplete.then(() => this._focusDeviceName());
    } catch (err) {
      if (this._devSelected !== uuid) {
        return;
      }
      this._devProposalPending = null;
      const code = rawCode(err);
      if (code === "conflict") {
        // Nothing is applied; the card stays visible and undimmed. Further
        // presses answer the same way until Reload device (S15 stale, S23).
        this._devProposalConflict = true;
        this._devProposalError = null;
        this.requestUpdate();
        void this.updateComplete.then(() => this._focusProposalBanner());
      } else {
        this._devProposalError = code;
        this.requestUpdate();
      }
    }
  }

  /** The stale-proposal banner action (S23): re-read the list, detail and
   *  proposal; keep the selection while the uuid is still listed, else return to
   *  the list. */
  private _onProposalReload = (): void => {
    this._devProposalConflict = false;
    this._devProposalError = null;
    this._devDetailRequestedFor = null;
    void this._loadDevices().then(() => {
      void this.updateComplete.then(() => {
        if (this._devSelected !== null) {
          this._focusDeviceName();
        } else {
          this._focusDeviceList();
        }
      });
    });
  };

  /** Show the accept/discard success toast with the device name (S15 success).
   *  A merge proposal uses the merge toasts (S28); every other source keeps the
   *  Phase 13 keys. `source` is captured before the request, never re-read. */
  private _showProposalToast(
    kind: "accept" | "discard",
    name: string | null,
    source: string,
  ): void {
    const merge = source === "merge";
    const key =
      kind === "accept"
        ? merge
          ? "toast.mrg_accepted"
          : "toast.prop_accepted"
        : merge
          ? "toast.mrg_discarded"
          : "toast.prop_discarded";
    const shown = name || t(this._lang, "candidate.unnamed");
    const text = t(this._lang, key, { name: shown });
    (this.renderRoot.querySelector("pg-toast") as PgToast | null)?.show(text);
  }

  // --- Device merge start (S25; MRG-01, D-09a, D-10) ------------------------

  /** The S25 "Add a candidate…" button on a device detail fires this. The device,
   *  its active-version guard and its eligible candidates are captured now, so a
   *  reload while the dialog is open cannot silently change the target. */
  private _onMergeDeviceOpen = (): void => {
    const detail = this._devDetail;
    if (detail === null) {
      return;
    }
    this._devMergeUuid = detail.device.uuid;
    this._devMergeExpectV = detail.active_v;
    this._devMergeCandidates = detail.merge_candidates ?? [];
    this._devMergeOpen = true;
    this._devMergePending = false;
    this._devMergeError = null;
    this._devMergeConflict = false;
    this.requestUpdate();
    void this.updateComplete.then(() => this._devMergeDialogEl()?.open());
  };

  private _onDevMergeCancel = (): void => {
    this._devMergeOpen = false;
    this._devMergeError = null;
    this.requestUpdate();
  };

  /** The S25 dialog element (its class distinguishes it from the candidate one). */
  private _devMergeDialogEl(): PgDialog | null {
    return this.renderRoot.querySelector(
      "pg-merge-dialog.merge-device",
    ) as PgDialog | null;
  }

  /** The S25 dialog's rows: the eligible merge candidates captured at open. */
  private _devMergeRows(): MergeCandidate[] {
    return this._devMergeCandidates;
  }

  /** Start a merge into a device (S25). The request carries the device's
   *  `active_v` and every ticked source's `expect` token; success closes the
   *  dialog, shows `toast.mrg_started` with the first ticked candidate's name,
   *  re-reads the device and returns focus to the Add a candidate… button
   *  (UI-SPEC S25 success). A `conflict` closes the dialog and shows
   *  `banner.mrg_start_stale` with `Reload device`; any other code shows
   *  `error.generic` with `{code}` in the dialog's alert slot. */
  private _onDevMergeSubmit = async (event: Event): Promise<void> => {
    const detail = (event as CustomEvent<{ sources?: MergeSource[] }>).detail;
    if (this._devMergePending) {
      return;
    }
    const uuid = this._devMergeUuid;
    const expectV = this._devMergeExpectV;
    const dialog = this._devMergeDialogEl();
    if (uuid === null || expectV === null) {
      // No captured target to guard the write with: close with the stale banner.
      this._devMergeOpen = false;
      this._devMergeConflict = true;
      this.requestUpdate();
      void this.updateComplete.then(() => dialog?.close());
      return;
    }
    const sources = detail.sources ?? [];
    this._devMergePending = true;
    this._devMergeError = null;
    this._devMergeConflict = false;
    this.requestUpdate();
    try {
      await startMerge(this.hass, uuid, expectV, sources);
      if (this._devSelected !== uuid) {
        return;
      }
      this._devMergePending = false;
      this._devMergeOpen = false;
      // The toast names the first ticked candidate, before the re-read drops the
      // captured candidate snapshot (S25 success; L509@3fab1ca).
      this._showMergeStartedToast(sources);
      this.requestUpdate();
      void this.updateComplete.then(() => {
        dialog?.close();
        this._focusMergeDeviceButton();
      });
      // Re-read the list and the open detail: the S27 card appears on that read.
      this._devDetailRequestedFor = null;
      await this._loadDevices();
    } catch (err) {
      if (this._devSelected !== uuid) {
        return;
      }
      this._devMergePending = false;
      const code = rawCode(err);
      if (code === "conflict") {
        this._devMergeOpen = false;
        this._devMergeConflict = true;
        this._devMergeError = null;
        this.requestUpdate();
        void this.updateComplete.then(() => {
          dialog?.close();
          this._focusDevMergeBanner();
        });
      } else {
        this._devMergeError = t(this._lang, "error.generic", { code });
        this.requestUpdate();
      }
    }
  };

  /** The S25 success toast: `toast.mrg_started` names the first ticked candidate
   *  only (its stream table defines a single `{name}` placeholder; L509@3fab1ca). */
  private _showMergeStartedToast(sources: readonly MergeSource[]): void {
    const first = sources[0]?.signature_id;
    const row = this._devMergeCandidates.find(
      (candidate) => candidate.signature_id === first,
    );
    const name = row?.name || t(this._lang, "candidate.unnamed");
    const text = t(this._lang, "toast.mrg_started", { name });
    (this.renderRoot.querySelector("pg-toast") as PgToast | null)?.show(text);
  }

  /** The S25 stale-start banner action: re-read the list and the device detail. */
  private _onDeviceMergeReload = (): void => {
    this._devMergeConflict = false;
    this._devMergeError = null;
    this._devDetailRequestedFor = null;
    void this._loadDevices().then(() => {
      void this.updateComplete.then(() => {
        if (this._devSelected !== null) {
          this._focusDeviceName();
        } else {
          this._focusDeviceList();
        }
      });
    });
  };

  private _focusMergeDeviceButton(): void {
    this._deviceDetailEl()?.focusMergeOpen();
  }

  private _focusDevMergeBanner(): void {
    const banner = this.renderRoot.querySelector("pg-banner.dev-merge-stale");
    const button = banner?.shadowRoot?.querySelector(".action") as
      | HTMLElement
      | null;
    button?.focus();
  }

  // --- Undo an accepted merge (S29; MRG-07, D-15, D-16) ----------------------

  /** The S29 "Undo merge…" button on the Last merge card fires this. The device
   *  and its guard token are captured now, so a reload while the dialog is open
   *  cannot silently change the write. The check is re-done here (state, token,
   *  connection), even though the card only emits in the undoable state (review
   *  L532@3fab1ca). */
  private _onMergeUndoOpen = (): void => {
    const detail = this._devDetail;
    const undo = detail?.merge_undo ?? null;
    if (
      detail === null ||
      undo === null ||
      undo.state !== "available" ||
      typeof undo.expect_v !== "number" ||
      this.hass.connected !== true
    ) {
      return;
    }
    this._undoUuid = detail.device.uuid;
    this._undoExpectV = undo.expect_v;
    this._undoPending = false;
    this._undoError = null;
    this._undoStale = false;
    this._undoBlocked = false;
    this.requestUpdate();
    void this.updateComplete.then(() => this._mergeUndoDialogEl()?.open());
  };

  private _onMergeUndoCancel = (): void => {
    this._undoPending = false;
    this._undoError = null;
    this.requestUpdate();
  };

  /** The S29 undo dialog element. */
  private _mergeUndoDialogEl(): PgDialog | null {
    return this.renderRoot.querySelector(
      "pg-merge-undo-dialog",
    ) as PgDialog | null;
  }

  /** Confirm Undo merge (S29): send the captured `expect_v`, close the dialog and
   *  show `toast.mrg_undone`, then re-read the list and the open detail so the
   *  card and chip disappear on that read; focus lands on the device name. A
   *  `conflict` closes with `banner.mrg_undo_stale`; `merge_undo_blocked` closes
   *  with `banner.mrg_undo_blocked`; any other code keeps the dialog open with
   *  `error.generic` and its `{code}` (S29 states). */
  private _onMergeUndoSubmit = async (): Promise<void> => {
    if (this._undoPending) {
      return;
    }
    const uuid = this._undoUuid;
    const expectV = this._undoExpectV;
    const dialog = this._mergeUndoDialogEl();
    if (uuid === null || expectV === null) {
      // No captured target to guard the write with: close with the stale banner.
      this._undoStale = true;
      this._undoError = null;
      this.requestUpdate();
      void this.updateComplete.then(() => dialog?.close());
      return;
    }
    this._undoPending = true;
    this._undoError = null;
    this._undoStale = false;
    this._undoBlocked = false;
    this.requestUpdate();
    try {
      await undoMerge(this.hass, uuid, expectV);
      if (this._devSelected !== uuid) {
        return;
      }
      this._undoPending = false;
      const name =
        this._devDetail?.device.name ?? t(this._lang, "candidate.unnamed");
      this._showToastText(t(this._lang, "toast.mrg_undone", { name }));
      this._devDetailRequestedFor = null;
      void this.updateComplete.then(() => dialog?.close());
      await this._loadDevices();
      void this.updateComplete.then(() => this._focusDeviceName());
    } catch (err) {
      if (this._devSelected !== uuid) {
        return;
      }
      this._undoPending = false;
      const code = rawCode(err);
      if (code === "conflict") {
        // The merge can no longer be undone (the device changed, or it was
        // already undone): close and show the stale banner, change nothing.
        this._undoStale = true;
        this._undoError = null;
        this.requestUpdate();
        void this.updateComplete.then(() => {
          dialog?.close();
          this._focusMergeUndoBanner();
        });
      } else if (code === "merge_undo_blocked") {
        // A race with a newer version: refused (D-15), nothing changes.
        this._undoBlocked = true;
        this._undoError = null;
        this.requestUpdate();
        void this.updateComplete.then(() => {
          dialog?.close();
          this._focusMergeUndoBanner();
        });
      } else {
        this._undoError = t(this._lang, "error.generic", { code });
        this.requestUpdate();
      }
    }
  };

  /** The S29 banner action (both banners): re-read the list and the open detail;
   *  keep focus on the device name while it is still selected. */
  private _onMergeUndoReload = (): void => {
    this._undoStale = false;
    this._undoBlocked = false;
    this._undoError = null;
    this._devDetailRequestedFor = null;
    void this._loadDevices().then(() => {
      void this.updateComplete.then(() => {
        if (this._devSelected !== null) {
          this._focusDeviceName();
        } else {
          this._focusDeviceList();
        }
      });
    });
  };

  /** Focus the visible undo banner's action (S29 stale or refused). */
  private _focusMergeUndoBanner(): void {
    const banner =
      this.renderRoot.querySelector("pg-banner.mrg-undo-stale") ??
      this.renderRoot.querySelector("pg-banner.mrg-undo-blocked");
    const button = banner?.shadowRoot?.querySelector(".action") as
      | HTMLElement
      | null;
    button?.focus();
  }

  // --- Device versions: roll back (S79; SET-08, D-17, D-22) ------------------

  /** The Versions card's `Roll back…` fires this. The device, the target version,
   *  its `undoes_merge` and the active-version guard are captured now, so a
   *  reload while the dialog is open cannot silently change the write. */
  private _onRollbackOpen = (event: Event): void => {
    const detail = this._devDetail;
    if (
      detail === null ||
      typeof detail.active_v !== "number" ||
      this.hass.connected !== true
    ) {
      return;
    }
    const { v, undoes_merge } = (
      event as CustomEvent<{ v: number; undoes_merge: boolean }>
    ).detail;
    this._rbkUuid = detail.device.uuid;
    this._rbkExpectV = detail.active_v;
    this._rbkTargetV = typeof v === "number" ? v : null;
    this._rbkUndoesMerge = undoes_merge === true;
    this._rbkPending = false;
    this._rbkError = null;
    this._rbkStale = false;
    this.requestUpdate();
    void this.updateComplete.then(() => this._rollbackDialogEl()?.open());
  };

  private _onRollbackCancel = (): void => {
    this._rbkPending = false;
    this._rbkError = null;
    this.requestUpdate();
  };

  /** The S79 roll-back dialog element. */
  private _rollbackDialogEl(): PgDialog | null {
    return this.renderRoot.querySelector("pg-rollback-dialog") as PgDialog | null;
  }

  /** Confirm Roll back (S79): send the captured target/expect, close the dialog
   *  and show `dev.toast.rolled_back`, then re-read the list and the open detail
   *  so the Active row and chips move on that read; focus lands on the Versions
   *  card heading. A `conflict` closes with the card banner `dev.versions.stale`
   *  focused; any other code keeps the dialog open with `error.generic` and its
   *  `{code}` (S79 states, E9 error). */
  private _onRollbackSubmit = async (): Promise<void> => {
    if (this._rbkPending) {
      return;
    }
    const uuid = this._rbkUuid;
    const targetV = this._rbkTargetV;
    const expectV = this._rbkExpectV;
    const dialog = this._rollbackDialogEl();
    if (uuid === null || targetV === null || expectV === null) {
      this._rbkStale = true;
      this._rbkError = null;
      this.requestUpdate();
      void this.updateComplete.then(() => dialog?.close());
      return;
    }
    this._rbkPending = true;
    this._rbkError = null;
    this._rbkStale = false;
    this.requestUpdate();
    let result: SubmitResult;
    try {
      await rollbackDevice(this.hass, uuid, targetV, expectV);
      result = { ok: true };
    } catch (err) {
      result = { ok: false, code: rawCode(err) };
    }
    if (this._devSelected !== uuid) {
      return;
    }
    const outcome = rollbackSubmitOutcome(result);
    this._rbkPending = false;
    if (outcome.toastKey !== null) {
      this._showToastText(t(this._lang, outcome.toastKey, { v: targetV }));
    }
    this._rbkError =
      outcome.alertKey !== null
        ? t(this._lang, outcome.alertKey, { code: outcome.code ?? "unknown" })
        : null;
    this._rbkStale = outcome.focus === "versions-stale";
    this.requestUpdate();
    if (!outcome.closeDialog) {
      return;
    }
    void this.updateComplete.then(async () => {
      dialog?.close();
      if (outcome.focus === "versions-stale") {
        this._focusRollbackBanner();
        return;
      }
      this._devDetailRequestedFor = null;
      await this._loadDevices();
      void this.updateComplete.then(() => this._focusVersionsHeading());
    });
  };

  /** The S79 card banner action: re-read the list and the open detail; keep the
   *  selection while the uuid is still listed, else return to the list. */
  private _onRollbackReload = (): void => {
    this._rbkStale = false;
    this._rbkError = null;
    this._devDetailRequestedFor = null;
    void this._loadDevices().then(() => {
      void this.updateComplete.then(() => {
        if (this._devSelected !== null) {
          this._focusVersionsHeading();
        } else {
          this._focusDeviceList();
        }
      });
    });
  };

  /** Focus the Versions card's stale banner action (S79 conflict). */
  private _focusRollbackBanner(): void {
    const banner = this.renderRoot.querySelector("pg-banner.dev-versions-stale");
    const button = banner?.shadowRoot?.querySelector(".action") as HTMLElement | null;
    button?.focus();
  }

  /** Focus the Versions card heading (S79 success). */
  private _focusVersionsHeading(): void {
    this._deviceDetailEl()?.focusVersionsHeading();
  }

  // --- Device rename (S80; SET-09, D-18, D-27) -------------------------------

  /** The detail's `Rename…` button fires this. The device's uuid and its
   *  `name_expect` token are captured now (the token the write sends), so the
   *  dialog itself never sees it (D-27). */
  private _onDeviceRenameOpen = (): void => {
    const detail = this._devDetail;
    const expect = detail?.name_expect ?? null;
    if (detail === null || expect === null || this.hass.connected !== true) {
      return;
    }
    this._devRenameUuid = detail.device.uuid;
    this._devRenameExpect = expect;
    this._devRenamePending = false;
    this._devRenameError = null;
    this._devRenameConflict = false;
    this.requestUpdate();
    void this.updateComplete.then(() => this._deviceRenameDialogEl()?.open());
  };

  private _onDeviceRenameCancel = (): void => {
    this._devRenamePending = false;
    this._devRenameError = null;
    this.requestUpdate();
  };

  /** The S80 device rename dialog element (the second pg-rename-dialog). */
  private _deviceRenameDialogEl(): PgRenameDialog | null {
    return this.renderRoot.querySelector(
      "pg-rename-dialog.device-rename",
    ) as PgRenameDialog | null;
  }

  /** Confirm Save name (S80): send the name exactly as typed with the captured
   *  `expect` token. `ok` closes, re-reads and returns focus to `Rename…`;
   *  `name_invalid` shows on the field; `conflict` closes with the
   *  `dev.rename.stale` banner focused; any other code keeps the dialog open with
   *  `error.generic` and its `{code}` (S80 states, E10 error). */
  private _onDeviceRenameSubmit = async (event: Event): Promise<void> => {
    if (this._devRenamePending) {
      return;
    }
    const uuid = this._devRenameUuid;
    const expect = this._devRenameExpect;
    const dialog = this._deviceRenameDialogEl();
    if (uuid === null || expect === null) {
      this._devRenameConflict = true;
      this._devRenameError = null;
      this.requestUpdate();
      void this.updateComplete.then(() => dialog?.close());
      return;
    }
    const name = String(
      (event as CustomEvent<{ name: string }>).detail?.name ?? "",
    );
    this._devRenamePending = true;
    this._devRenameError = null;
    this._devRenameConflict = false;
    this.requestUpdate();
    let result: SubmitResult;
    try {
      await renameDevice(this.hass, uuid, name, expect);
      result = { ok: true };
    } catch (err) {
      result = { ok: false, code: rawCode(err) };
    }
    if (this._devSelected !== uuid) {
      return;
    }
    const outcome = renameSubmitOutcome(result);
    this._devRenamePending = false;
    if (outcome.fieldError) {
      (dialog as unknown as { showNameInvalid?: () => void } | null)?.showNameInvalid?.();
      this.requestUpdate();
      return;
    }
    if (outcome.banner) {
      this._devRenameConflict = true;
      this._devRenameError = null;
      this.requestUpdate();
      void this.updateComplete.then(() => {
        dialog?.close();
        this._focusRenameBanner();
      });
      return;
    }
    if (outcome.alertKey !== null) {
      this._devRenameError = t(this._lang, outcome.alertKey, {
        code: outcome.code ?? "unknown",
      });
      this.requestUpdate();
      return;
    }
    if (outcome.toastKey !== null) {
      this._showToastText(t(this._lang, outcome.toastKey));
    }
    this._devDetailRequestedFor = null;
    void this.updateComplete.then(async () => {
      dialog?.close();
      await this._loadDevices();
      void this.updateComplete.then(() => this._focusRenameOpen());
    });
  };

  /** The S80 stale-rename banner action (D-27): re-read the list and the open
   *  detail; keep the selection while the uuid is still listed, else return to
   *  the list. There is no overwrite action (D-14). */
  private _onDeviceRenameReload = (): void => {
    this._devRenameConflict = false;
    this._devRenameError = null;
    this._devDetailRequestedFor = null;
    void this._loadDevices().then(() => {
      void this.updateComplete.then(() => {
        if (this._devSelected !== null) {
          this._focusRenameOpen();
        } else {
          this._focusDeviceList();
        }
      });
    });
  };

  /** Focus the `Rename…` header button (S80 success). */
  private _focusRenameOpen(): void {
    this._deviceDetailEl()?.focusRenameOpen();
  }

  /** Focus the stale-rename banner's action (S80 conflict). */
  private _focusRenameBanner(): void {
    const banner = this.renderRoot.querySelector("pg-banner.dev-rename-stale");
    const button = banner?.shadowRoot?.querySelector(".action") as HTMLElement | null;
    button?.focus();
  }

  // --- History back-fill (Phase 15; D-08, D-11, BKF-01..05) -----------------

  /** Re-read the selected device's back-fill state (D-08, D-11).
   *
   *  Latest-read-wins like `_loadDeviceDetail`; called after every device-detail
   *  load and by the poll. It schedules the poll whenever the job it read is
   *  running, so returning to a device with a running job resumes polling. */
  private async _loadBackfillState(uuid: string): Promise<void> {
    const seq = ++this._bkfRequestSeq;
    try {
      const state = await getBackfillState(this.hass, uuid);
      if (seq !== this._bkfRequestSeq || this._devSelected !== uuid) {
        return;
      }
      this._bkfState = state;
      // Capture the preview token while the dialog shows that preview, so the
      // write sends a token read when the preview was shown, never after the
      // click (T-15-18).
      if (
        state.preview !== null &&
        this._bkfUuid === uuid &&
        this._bkfExpect === null
      ) {
        this._bkfExpect = state.preview.expect;
      }
    } catch (err) {
      if (seq !== this._bkfRequestSeq || this._devSelected !== uuid) {
        return;
      }
      // A transient read error keeps the last known state: dropping to null
      // would make `_scheduleBackfillPoll` see no running job and never
      // reschedule, permanently killing the 10 s poll while the job still
      // runs (review !38).
    }
    this._scheduleBackfillPoll();
    this.requestUpdate();
  }

  /** Re-read backfill/state on a 10 s timer only while a job runs, the
   *  connection is up and the Devices tab is visible (D-08). */
  private _scheduleBackfillPoll(): void {
    this._stopBackfillPoll();
    if (
      !shouldPollBackfill(
        this._bkfState?.job ?? null,
        this.hass.connected === true,
        this._tab === "devices",
      )
    ) {
      return;
    }
    this._bkfPoll = window.setTimeout(() => {
      this._bkfPoll = null;
      const uuid = this._devSelected;
      if (uuid === null) {
        return;
      }
      void this._loadBackfillState(uuid).then(() => {
        // When the job the poll just read is no longer running, re-read the
        // device detail so its card follows the finished preview (D-08).
        if (
          this._devSelected === uuid &&
          this._bkfState?.job?.state !== "running"
        ) {
          this._devDetailRequestedFor = null;
          this._ensureDeviceDetail();
        }
      });
    }, 10_000);
  }

  private _stopBackfillPoll(): void {
    if (this._bkfPoll !== null) {
      window.clearTimeout(this._bkfPoll);
      this._bkfPoll = null;
    }
  }

  /** The back-fill preview dialog element, or null. */
  private _backfillDialogEl(): PgDialog | null {
    return this.renderRoot.querySelector("pg-backfill-dialog") as PgDialog | null;
  }

  /** Open the preview dialog on the captured device + preview token, resetting
   *  the acknowledgement and any earlier dialog error. */
  private _openBackfillDialog(uuid: string, expect: string | null): void {
    this._bkfUuid = uuid;
    this._bkfExpect = expect;
    this._bkfAck = false;
    this._bkfDialogError = null;
    this.requestUpdate();
    void this.updateComplete.then(() => this._backfillDialogEl()?.open());
  }

  /** "Back-fill history…" on the device detail (D-08): a ready preview in the
   *  state opens the dialog on it instead, otherwise `startBackfillPreview` runs
   *  and the dialog opens at once on the running job; a refusal shows a banner
   *  above the detail and no dialog opens (BKF-02). */
  private _onBackfillOpen = async (): Promise<void> => {
    const uuid = this._devSelected;
    if (uuid === null || this._bkfPending !== null || this.hass.connected !== true) {
      return;
    }
    const ready = this._bkfState?.preview ?? null;
    if (ready !== null) {
      this._openBackfillDialog(uuid, ready.expect);
      return;
    }
    this._bkfPending = "start";
    this._bkfDialogError = null;
    this._bkfRefusal = null;
    this._bkfStale = false;
    this._bkfRemoveStale = false;
    this._bkfUuid = uuid;
    this._bkfExpect = null;
    this._bkfAck = false;
    this.requestUpdate();
    let result: BackfillResult<{ job: BackfillJob }>;
    try {
      result = await startBackfillPreview(this.hass, uuid);
    } catch (err) {
      result = { ok: false, refused: { code: rawCode(err), details: {} } };
    }
    this._bkfPending = null;
    if (this._devSelected !== uuid) {
      return;
    }
    if (!result.ok) {
      this._bkfRefusal = result.refused.code;
      this.requestUpdate();
      void this.updateComplete.then(() => this._focusBackfillRefusalBanner());
      return;
    }
    this._bkfState = { uuid, job: result.job, preview: null, record: null };
    this.requestUpdate();
    void this.updateComplete.then(() => this._backfillDialogEl()?.open());
    this._scheduleBackfillPoll();
  };

  /** "Review back-fill…" on the ready card opens the dialog on the finished
   *  preview (D-08). */
  private _onBackfillReview = (): void => {
    const uuid = this._devSelected;
    const preview = this._bkfState?.preview ?? null;
    if (uuid === null || preview === null || this.hass.connected !== true) {
      return;
    }
    this._openBackfillDialog(uuid, preview.expect);
  };

  /** "Run again…" on the written card and "Try again" on a failed/cancelled
   *  card start a fresh preview exactly like "Back-fill history…" (BKF-04). */
  private _onBackfillRerun = (): void => {
    void this._onBackfillOpen();
  };

  private _onBackfillRetry = (): void => {
    void this._onBackfillOpen();
  };

  /** Cancel back-fill from the card or the dialog (D-08): one send guarded by
   *  `_bkfPending`, a success toast and a state re-read. The button reads
   *  Cancelling… while the request is in flight and cannot be pressed twice. */
  private _onBackfillCancel = async (): Promise<void> => {
    const uuid = this._devSelected;
    if (uuid === null || this._bkfPending !== null || this.hass.connected !== true) {
      return;
    }
    this._bkfPending = "cancel";
    this._bkfRefusal = null;
    this.requestUpdate();
    try {
      await cancelBackfill(this.hass, uuid);
    } catch (err) {
      this._bkfPending = null;
      if (this._devSelected !== uuid) {
        return;
      }
      // A cancel from the device card runs with the dialog closed: its failure
      // must reach the user as a toast, not an alert inside a hidden dialog
      // (review !38).
      const message = t(this._lang, "error.generic", { code: rawCode(err) });
      if (this._backfillDialogEl()?.isOpen === true) {
        this._bkfDialogError = message;
      } else {
        this._showToastText(message);
      }
      this.requestUpdate();
      return;
    }
    this._bkfPending = null;
    if (this._devSelected !== uuid) {
      return;
    }
    this._showToastText(t(this._lang, "toast.bkf_cancelled"));
    this._devDetailRequestedFor = null;
    await this._loadBackfillState(uuid);
    void this.updateComplete.then(() => {
      this._backfillDialogEl()?.close();
      this._focusDeviceName();
    });
  };

  /** The preview dialog's close: the captured token, device and acknowledgement
   *  clear, so a reopened dialog never reuses them (D-08, review round 1). */
  private _onBackfillDialogCancel = (): void => {
    this._bkfExpect = null;
    this._bkfUuid = null;
    this._bkfAck = false;
    this._bkfDialogError = null;
    this.requestUpdate();
  };

  /** The stale-banner action (both banners): re-read the list, the detail and
   *  the state, and keep focus on the device name (D-08). */
  private _onBackfillReload = (): void => {
    this._bkfStale = false;
    this._bkfRemoveStale = false;
    this._bkfDialogError = null;
    this._devDetailRequestedFor = null;
    void this._loadDevices().then(() => {
      const uuid = this._devSelected;
      if (uuid !== null) {
        void this._loadBackfillState(uuid);
      }
      void this.updateComplete.then(() => {
        if (this._devSelected !== null) {
          this._focusDeviceName();
        } else {
          this._focusDeviceList();
        }
      });
    });
  };

  /** Focus the refusal banner (BKF-02), which has no action of its own. */
  private _focusBackfillRefusalBanner(): void {
    const banner = this.renderRoot.querySelector("pg-banner.bkf-refused") as
      | HTMLElement
      | null;
    banner?.focus();
  }

  /** Confirm Write back-filled history (BKF-02, D-09): the send carries the
   *  token captured when the dialog showed that preview (never re-read after the
   *  click, T-15-18) and the acknowledgement. Success closes the dialog, shows
   *  toast.bkf_written, re-reads the list, the detail and the state and focuses
   *  the device name. A `conflict` closes it with banner.bkf_stale; a refusal
   *  keeps it open with its bkf.refused.<code> sentence; any other error keeps it
   *  open with error.generic. */
  private _onBackfillSubmit = async (event: Event): Promise<void> => {
    if (this._bkfPending !== null) {
      return;
    }
    const uuid = this._bkfUuid;
    const expect = this._bkfExpect;
    const ack =
      (event as CustomEvent<{ acknowledge?: boolean }>).detail?.acknowledge ===
      true;
    const dialog = this._backfillDialogEl();
    if (uuid === null || expect === null) {
      // No captured token to guard the write with: close with the stale banner.
      this._bkfStale = true;
      this._bkfDialogError = null;
      this.requestUpdate();
      void this.updateComplete.then(() => dialog?.close());
      return;
    }
    this._bkfPending = "write";
    this._bkfDialogError = null;
    this._bkfStale = false;
    this.requestUpdate();
    let result: BackfillResult<{ record: BackfillRecord }>;
    try {
      result = await writeBackfill(this.hass, uuid, expect, ack);
    } catch (err) {
      this._bkfPending = null;
      if (this._devSelected !== uuid) {
        return;
      }
      const code = rawCode(err);
      if (code === "conflict") {
        this._bkfStale = true;
        this._bkfDialogError = null;
        this.requestUpdate();
        void this.updateComplete.then(() => {
          dialog?.close();
          this._focusBackfillStaleBanner();
        });
      } else {
        this._bkfDialogError = t(this._lang, "error.generic", { code });
        this.requestUpdate();
      }
      return;
    }
    this._bkfPending = null;
    if (this._devSelected !== uuid) {
      return;
    }
    if (!result.ok) {
      // A refusal stays in the dialog with its own sentence (BKF-02).
      this._bkfDialogError = t(
        this._lang,
        refusalKey(result.refused.code),
        result.refused.details,
      );
      this.requestUpdate();
      return;
    }
    const name = this._devDetail?.device.name ?? t(this._lang, "candidate.unnamed");
    this._showToastText(t(this._lang, "toast.bkf_written", { name }));
    this._bkfExpect = null;
    this._bkfUuid = null;
    this._bkfAck = false;
    this._devDetailRequestedFor = null;
    void this.updateComplete.then(() => dialog?.close());
    await this._loadDevices();
    await this._loadBackfillState(uuid);
    void this.updateComplete.then(() => this._focusDeviceName());
  };

  /** "Remove back-filled history…" on the written card (BKF-04, D-11): the
   *  record's written_at is captured now, so a reload while the dialog is open
   *  cannot change the guarded range. */
  private _onBackfillRemoveOpen = (): void => {
    const record =
      this._bkfState?.record ?? this._devDetail?.backfill?.record ?? null;
    if (record === null || this.hass.connected !== true) {
      return;
    }
    this._bkfWrittenAt = record.written_at;
    this._bkfDialogError = null;
    this._bkfRemoveStale = false;
    this.requestUpdate();
    void this.updateComplete.then(() => this._backfillRemoveDialogEl()?.open());
  };

  /** Confirm Remove history (BKF-04): send the captured written_at, show
   *  toast.bkf_removed and re-read; a conflict closes with
   *  banner.bkf_remove_stale; a refusal keeps it open with its sentence. */
  private _onBackfillRemoveSubmit = async (): Promise<void> => {
    if (this._bkfPending !== null) {
      return;
    }
    const uuid = this._devSelected;
    const writtenAt = this._bkfWrittenAt;
    const dialog = this._backfillRemoveDialogEl();
    if (uuid === null || writtenAt === null) {
      this._bkfRemoveStale = true;
      this._bkfDialogError = null;
      this.requestUpdate();
      void this.updateComplete.then(() => dialog?.close());
      return;
    }
    this._bkfPending = "remove";
    this._bkfDialogError = null;
    this._bkfRemoveStale = false;
    this.requestUpdate();
    let result: BackfillResult<Record<string, never>>;
    try {
      result = await removeBackfill(this.hass, uuid, writtenAt);
    } catch (err) {
      this._bkfPending = null;
      if (this._devSelected !== uuid) {
        return;
      }
      if (rawCode(err) === "conflict") {
        this._bkfRemoveStale = true;
        this._bkfDialogError = null;
        this.requestUpdate();
        void this.updateComplete.then(() => {
          dialog?.close();
          this._focusBackfillStaleBanner();
        });
      } else {
        this._bkfDialogError = t(this._lang, "error.generic", {
          code: rawCode(err),
        });
        this.requestUpdate();
      }
      return;
    }
    this._bkfPending = null;
    if (this._devSelected !== uuid) {
      return;
    }
    if (!result.ok) {
      this._bkfDialogError = t(
        this._lang,
        refusalKey(result.refused.code),
        result.refused.details,
      );
      this.requestUpdate();
      return;
    }
    this._bkfWrittenAt = null;
    const name = this._devDetail?.device.name ?? t(this._lang, "candidate.unnamed");
    this._showToastText(t(this._lang, "toast.bkf_removed", { name }));
    this._devDetailRequestedFor = null;
    void this.updateComplete.then(() => dialog?.close());
    await this._loadDevices();
    await this._loadBackfillState(uuid);
    void this.updateComplete.then(() => this._focusDeviceName());
  };

  /** The remove dialog's close: the captured written_at clears. */
  private _onBackfillRemoveDialogCancel = (): void => {
    this._bkfWrittenAt = null;
    this._bkfDialogError = null;
    this.requestUpdate();
  };

  /** Focus the stale banner's action button (D-08). */
  private _focusBackfillStaleBanner(): void {
    const banner =
      this.renderRoot.querySelector("pg-banner.bkf-stale") ??
      this.renderRoot.querySelector("pg-banner.bkf-remove-stale");
    const button = banner?.shadowRoot?.querySelector(".action") as
      | HTMLElement
      | null;
    button?.focus();
  }

  /** The back-fill remove dialog element, or null. */
  private _backfillRemoveDialogEl(): PgDialog | null {
    return this.renderRoot.querySelector(
      "pg-backfill-remove-dialog",
    ) as PgDialog | null;
  }

  // --- Profile share (Phase 16; SHARE-01, SHARE-03, SHARE-04; D-09, D-12..D-16) --

  /** The Share tab element (the cards sit across its shadow root), or null. */
  private _shareTabEl(): PgShareTab | null {
    return this.renderRoot.querySelector("pg-share-tab") as PgShareTab | null;
  }

  /** Raise the Phase 10 action-error banner for a Share failure (UI-SPEC S40).
   *  The flag lets leaving the tab clear it again (D-13). */
  private _shareFail(code: string): void {
    this._actionError = code;
    this._shareOwnsActionError = true;
    this.requestUpdate();
  }

  /** A new Share action supersedes the banners an earlier one raised. */
  private _shareClearFailures(): void {
    this._shareRefusal = null;
    this._shareConflict = false;
    if (this._shareOwnsActionError) {
      this._actionError = null;
      this._shareOwnsActionError = false;
    }
  }

  /** Raise the one Share refusal banner and move focus to its host (UI-SPEC S40,
   *  focus table). Shown on the Share tab only: a failure that lands after the
   *  user left it is not queued for their return (D-13). */
  private _shareRaiseRefusal(
    key: StringKey,
    code: string | null,
    limitBytes: number | null | undefined,
  ): void {
    if (this._tab !== "share") {
      return;
    }
    this._shareRefusal = { key, code, limitBytes: limitBytes ?? null };
    this.requestUpdate();
    void this.updateComplete.then(() => {
      (this.renderRoot.querySelector("pg-banner.share-refused") as HTMLElement | null)?.focus();
    });
  }

  /** Raise the conflict banner and focus its Reload button (UI-SPEC S34, S40). */
  private _shareRaiseConflict(): void {
    if (this._tab !== "share") {
      return;
    }
    this._shareConflict = true;
    this.requestUpdate();
    void this.updateComplete.then(() => {
      const banner = this.renderRoot.querySelector("pg-banner.share-conflict");
      (banner?.shadowRoot?.querySelector(".action") as HTMLElement | null)?.focus();
    });
  }

  /** Re-read share/state (UI-SPEC S32, D-13, D-16).
   *
   *  Latest-read-wins through `_shareRequestSeq`. `busy` raises aria-busy while
   *  the old content stays (tab show, Refresh, retry) and lasts until that busy
   *  read itself settles; the poll and the re-read after a write pass
   *  `busy: false`. `quiet` keeps a failure from replacing
   *  the page or raising a banner (the poll, and a re-read after a failed write
   *  whose own error is already shown), except `unauthorized`, which is always
   *  the forbidden state. A transient error keeps the last state and the poll
   *  reschedules. Resolves true when the read committed. */
  private async _loadShareState(
    opts: { busy?: boolean; quiet?: boolean } = {},
  ): Promise<boolean> {
    const busy = opts.busy !== false;
    const quiet = opts.quiet === true;
    const seq = ++this._shareRequestSeq;
    if (busy) {
      this._shareBusySeq = seq;
      this._shareBusy = true;
      if (this._shareState === null) {
        this._shareLoad = "loading";
      }
      this.requestUpdate();
    }
    let committed = false;
    try {
      const result = await getShareState(this.hass);
      if (seq !== this._shareRequestSeq) {
        return false;
      }
      if (result.ok) {
        this._shareState = result.state;
        this._shareLoad = "ready";
        committed = true;
        this._shareSettle(result.state);
        this._uploadSettle(result.state);
        // `_shareState` is a plain field: a read that commits must schedule the
        // render itself, or a poll that ends an upload with only a toast (ok,
        // deferred) leaves the card on "Uploading…" until Home Assistant next
        // pushes a `hass` update (Plan 17-11, matrix 85: an upload finishing).
        this.requestUpdate();
      } else if (result.refused.code === "unauthorized" || !quiet) {
        this._shareReadFailed(result.refused.code);
      }
    } catch (err) {
      if (seq !== this._shareRequestSeq) {
        return false;
      }
      const code = rawCode(err);
      if (code === "unauthorized" || !quiet) {
        this._shareReadFailed(code);
      }
    } finally {
      // The busy read owns the flag: a quiet poll that starts later and settles
      // first must not clear aria-busy early.
      if (seq === this._shareBusySeq) {
        this._shareBusy = false;
        this.requestUpdate();
      }
    }
    this._scheduleSharePoll();
    return committed;
  }

  /** A failed read: `unauthorized` is the forbidden state; with no state yet the
   *  page shows its error or not-loaded block; with a state shown the old
   *  content stays and the action-error banner shows (`refreshFailureSurface`). */
  private _shareReadFailed(code: string): void {
    if (code === "unauthorized") {
      this._shareLoad = "forbidden";
      return;
    }
    if (this._shareState === null) {
      this._shareLoad = code === "not_loaded" ? "not_loaded" : "error";
      return;
    }
    this._shareFail(code);
  }

  /** Follow the build through a committed read: a running job is the building
   *  status; a job that ended while this panel watched it raises its failure
   *  banner or the done toast (UI-SPEC Step 2). The toast and "done" need a
   *  running job observed for this attempt and a committed build that is not
   *  already stale: a read during the optimistic window (no running job seen
   *  yet) leaves the status alone, and a stale committed build settles to no
   *  status and no toast. An unchanged rebuild (same content SHA, so the same
   *  build_id) still toasts. "done" lasts until the preview goes stale or is
   *  gone. Nothing is raised once the user left the tab: the status stays and
   *  settles on their return (D-13). */
  private _shareSettle(state: ShareState): void {
    const lang = this._lang;
    if (state.job?.state === "running") {
      this._shareStatus = "building";
      if (this._shareAttempt === null) {
        // A job this panel did not start (reload mid-build, another tab) is
        // followed too, so its completion still toasts.
        this._shareAttempt = { sawRunning: true };
      } else {
        this._shareAttempt.sawRunning = true;
      }
      return;
    }
    if (this._tab !== "share") {
      return;
    }
    if (this._shareStatus === "building") {
      const attempt = this._shareAttempt;
      if (state.job?.state === "failed") {
        this._shareStatus = null;
        this._shareAttempt = null;
        this._shareRaiseRefusal(
          shareRefusalKey(state.job.code),
          state.job.code,
          state.limit_bytes,
        );
        return;
      }
      if (attempt !== null && !attempt.sawRunning) {
        // Optimistic window: a read that was in flight when Build was pressed.
        // The start response decides; no toast and no done from here.
        return;
      }
      this._shareAttempt = null;
      if (attempt !== null && state.build !== null && state.stale === null) {
        this._shareStatus = "done";
        this._showToastText(
          t(lang, "toast.share_built", {
            size: formatBytes(lang, state.build.total_bytes),
          }),
        );
      } else {
        this._shareStatus = null;
      }
      return;
    }
    if (
      this._shareStatus === "done" &&
      (state.stale !== null || state.build === null)
    ) {
      this._shareStatus = null;
    }
  }

  /** Show the outcome of the user's own upload press once (UI-SPEC S45, S50;
   *  review 8d880fc). With no attempt latched nothing is shown, so a scheduled
   *  upload that finishes while the tab is open stays silent (the status block is
   *  the history). A running job is not an outcome; with the job gone the attempt
   *  settles on the first read whose `last_attempt_ms` differs from the value
   *  recorded at the press (17-08 makes manual and scheduled uploads single-flight,
   *  so the next change is this press's own attempt). An accepted press whose job
   *  is gone with `last_attempt_ms` unchanged recorded nothing (the pre-request
   *  re-check refused): the latch is dropped without a message, so a later
   *  scheduled attempt is not attributed to it (`uploadAttemptVerdict`). The latch is cleared before
   *  the message is shown, so it appears once: a toast for ok and for a busy
   *  collection server, a focused danger banner for a failure. */
  private _uploadSettle(state: ShareState): void {
    const attempt = this._uploadAttempt;
    if (attempt === null) {
      return;
    }
    const upload = state.upload;
    const verdict = uploadAttemptVerdict(attempt, upload);
    if (verdict === "wait") {
      return;
    }
    this._uploadAttempt = null;
    if (verdict === "dropped" || this._tab !== "share") {
      return;
    }
    const status = upload.status;
    if (status === null) {
      return;
    }
    const message = uploadOutcomeMessage(status, upload.endpoint_host, this._lang);
    if (message === null) {
      return;
    }
    if (message.kind === "toast") {
      this._showToastText(t(this._lang, message.key, message.params));
    } else {
      this._uploadRaiseBanner(message.key, message.params, false);
    }
  }

  /** Re-read share/state every SHARE_POLL_MS only while a job runs, the
   *  connection is up and the Share tab is visible (D-13, D-16). */
  private _scheduleSharePoll(): void {
    this._stopSharePoll();
    if (
      !this.hass ||
      !shouldPollShare(
        this._shareState,
        this.hass.connected === true,
        this._tab === "share",
      )
    ) {
      return;
    }
    this._sharePoll = window.setTimeout(() => {
      this._sharePoll = null;
      void this._loadShareState({ busy: false, quiet: true });
    }, SHARE_POLL_MS);
  }

  private _stopSharePoll(): void {
    if (this._sharePoll !== null) {
      window.clearTimeout(this._sharePoll);
      this._sharePoll = null;
    }
  }

  /** Leaving the Share tab (D-13): the poll stops and the Share banners clear;
   *  the Share state, its status line and the page itself are kept. */
  private _leaveShareTab(): void {
    this._stopSharePoll();
    this._shareRefusal = null;
    this._shareConflict = false;
    this._uploadBanner = null;
    this._uploadAttempt = null;
    if (this._shareOwnsActionError) {
      this._actionError = null;
      this._shareOwnsActionError = false;
    }
  }

  /** Focus the Build button once the render that follows a state change has
   *  applied (the same button after a build, Rebuild preview after a pruned
   *  download; UI-SPEC focus table). */
  private async _focusShareBuild(): Promise<void> {
    await this.updateComplete;
    const tab = this._shareTabEl();
    await tab?.updateComplete;
    tab?.focusBuild();
  }

  /** Focus the upload card's heading once the render that follows a consent has
   *  applied (UI-SPEC focus table: the pressed control is gone, so the heading
   *  takes focus). Three steps, as the build focus: this panel's render, the
   *  Share tab's render, then the tab awaits the upload card's own render before
   *  it focuses the heading. */
  private async _focusUploadHeading(): Promise<void> {
    await this.updateComplete;
    const tab = this._shareTabEl();
    await tab?.updateComplete;
    await tab?.focusUploadHeading();
  }

  /** Raise the one upload banner and move focus to its host (UI-SPEC S50). Shown
   *  on the Share tab only: a failure that lands after the user left it is not
   *  queued for their return. */
  private _uploadRaiseBanner(
    key: StringKey,
    params: Record<string, string>,
    reload: boolean,
  ): void {
    if (this._tab !== "share") {
      return;
    }
    this._uploadBanner = { key, params, reload };
    this.requestUpdate();
    void this.updateComplete.then(() => {
      (this.renderRoot.querySelector("pg-banner.upload-banner") as HTMLElement | null)?.focus();
    });
  }

  /** Give the upload consent (UPL-01, D-04, D-07; UI-SPEC S44): one write
   *  carrying the occupants declaration and the facts this panel rendered (its
   *  own consent-text version, the schema version and the host, the host passed
   *  on unchanged even when the server reports none, so the server refuses it
   *  itself). The tick and the button lock while it runs. On ok the answer is
   *  applied at once and re-read quietly, so the card shows its on state even if
   *  the re-read fails; the toast shows and focus moves to the card heading. A
   *  `consent_mismatch` refusal records nothing and shows its banner with the
   *  reload action; any other refusal or error shows the action-error banner. */
  private _onUploadConsent = async (): Promise<void> => {
    const current = this._shareState;
    if (
      this._uploadConsentPending ||
      this._uploadRevokePending ||
      this.hass.connected !== true ||
      current === null
    ) {
      return;
    }
    this._shareClearFailures();
    this._uploadBanner = null;
    this._uploadConsentPending = true;
    this.requestUpdate();
    let ok = false;
    try {
      const result = await uploadConsent(this.hass, {
        consent_text_version: CONSENT_TEXT_VERSION,
        schema_version: current.upload.schema_version,
        host: current.upload.endpoint_host,
      });
      if (result.ok) {
        ok = true;
        this._shareState = { ...(this._shareState ?? current), upload: result.upload };
      } else if (result.refused.code === "consent_mismatch") {
        this._uploadRaiseBanner("banner.upload_consent_mismatch", {}, true);
      } else {
        this._shareFail(result.refused.code);
      }
    } catch (err) {
      this._shareFail(rawCode(err));
    }
    await this._loadShareState({ busy: false, quiet: true });
    this._uploadConsentPending = false;
    this.requestUpdate();
    if (ok) {
      this._showToastText(t(this._lang, "toast.upload_consented"));
      void this._focusUploadHeading();
    }
  };

  /** Withdraw the upload consent (UPL-03, D-04, D-22; UI-SPEC S48): one press,
   *  one write, no dialog (withdrawing is as easy as giving consent). The card
   *  locks while it runs. On ok the answer (no consent, no ID, no status) is
   *  applied at once and re-read quietly, so the card shows its off state even
   *  if the re-read fails; the toast shows and focus moves to the card heading,
   *  so a following Enter or Space cannot re-arm an action. A typed refusal or
   *  an error shows the action-error banner with its code and the re-read leaves
   *  the consent shown. */
  private _onUploadRevoke = async (): Promise<void> => {
    const current = this._shareState;
    if (
      this._uploadConsentPending ||
      this._uploadRevokePending ||
      this.hass.connected !== true ||
      current === null
    ) {
      return;
    }
    this._shareClearFailures();
    this._uploadBanner = null;
    this._uploadAttempt = null;
    this._uploadRevokePending = true;
    this.requestUpdate();
    let ok = false;
    try {
      const result = await uploadRevoke(this.hass);
      if (result.ok) {
        ok = true;
        this._shareState = { ...(this._shareState ?? current), upload: result.upload };
      } else {
        this._shareFail(result.refused.code);
      }
    } catch (err) {
      this._shareFail(rawCode(err));
    }
    await this._loadShareState({ busy: false, quiet: true });
    this._uploadRevokePending = false;
    this.requestUpdate();
    if (ok) {
      this._showToastText(t(this._lang, "toast.upload_withdrawn"));
      void this._focusUploadHeading();
    }
  };

  /** Upload profile now (UPL-01, T-17-28; UI-SPEC S45): one write carrying the
   *  build id the preview showed, so the server sends exactly that file and
   *  refuses `stale_build` if it is no longer current. The panel never builds as
   *  part of an upload and never contacts the collection server. The attempt is
   *  latched on the server's own `last_attempt_ms` before the write (see
   *  `_uploadAttempt`); a typed refusal or an error clears it and shows its
   *  banner (the refusal's focused danger banner, or `error.generic`), and the
   *  quiet re-read leaves the page as the server has it. On ok the running job
   *  joins the state and the 3 s poll takes over; `_uploadSettle` shows the
   *  outcome when the job ends. A re-read started before the answer is dropped
   *  (the request counter moves on), so it cannot overwrite the job and stop the
   *  poll. Focus stays on the button (it stays mounted, aria-disabled). */
  private _onUploadNow = async (): Promise<void> => {
    const current = this._shareState;
    if (
      this._uploadNowPending ||
      this._uploadConsentPending ||
      this._uploadRevokePending ||
      this._uploadSchedulePending ||
      this.hass.connected !== true ||
      current === null ||
      current.build === null
    ) {
      return;
    }
    if (!uploadNowState(current, shareViewState(current), true).enabled) {
      return;
    }
    const buildId = current.build.build_id;
    this._shareClearFailures();
    this._uploadBanner = null;
    this._uploadAttempt = {
      prevAttemptMs: current.upload.status?.last_attempt_ms ?? null,
      accepted: false,
    };
    this._uploadNowPending = true;
    this.requestUpdate();
    let started = false;
    try {
      const result = await uploadNow(this.hass, buildId);
      if (result.ok) {
        started = true;
        if (this._uploadAttempt !== null) {
          this._uploadAttempt = { ...this._uploadAttempt, accepted: true };
        }
        this._shareRequestSeq += 1;
        const latest = this._shareState ?? current;
        this._shareState = { ...latest, upload: { ...latest.upload, job: result.job } };
      } else {
        this._uploadAttempt = null;
        const code = result.refused.code;
        this._uploadRaiseBanner(uploadRefusalKey(code), { code }, code === "consent_mismatch");
      }
    } catch (err) {
      this._uploadAttempt = null;
      this._shareFail(rawCode(err));
    }
    this._uploadNowPending = false;
    this.requestUpdate();
    if (started) {
      this._scheduleSharePoll();
      return;
    }
    // A refusal or failure leaves the page as the server has it.
    await this._loadShareState({ busy: false, quiet: true });
  };

  /** The weekly checkbox (UPL-02, D-07; UI-SPEC S46): one write carrying the
   *  toggled value, the checkbox locks, and the state is re-read before the lock
   *  lifts. On ok the answer is applied at once and re-read quietly, so the box
   *  keeps the accepted value even if the re-read fails; the toast names the next
   *  planned time (`{when}`, the server's `next_at_ms` in the Home Assistant zone)
   *  or says nothing is planned. A typed refusal or an error shows the
   *  action-error banner with its code and the quiet re-read reverts the box to
   *  the server's value. One action each way, no confirmation; focus stays on the
   *  checkbox (it is never remounted). */
  private _onUploadSchedule = async (event: Event): Promise<void> => {
    const current = this._shareState;
    if (
      this._uploadSchedulePending ||
      this._uploadConsentPending ||
      this._uploadRevokePending ||
      this._uploadNowPending ||
      this.hass.connected !== true ||
      current === null
    ) {
      return;
    }
    const enabled =
      (event as CustomEvent<{ enabled?: boolean }>).detail?.enabled === true;
    this._shareClearFailures();
    this._uploadBanner = null;
    this._uploadSchedulePending = true;
    this.requestUpdate();
    let ok = false;
    try {
      const result = await uploadSchedule(this.hass, enabled);
      if (result.ok) {
        ok = true;
        this._shareState = { ...(this._shareState ?? current), upload: result.upload };
      } else {
        this._shareFail(result.refused.code);
      }
    } catch (err) {
      this._shareFail(rawCode(err));
    }
    await this._loadShareState({ busy: false, quiet: true });
    this._uploadSchedulePending = false;
    this.requestUpdate();
    if (ok) {
      const lang = this._lang;
      this._showToastText(
        enabled
          ? t(lang, "toast.upload_schedule_on", {
              when:
                formatWhen(
                  this._shareState?.upload.status?.next_at_ms,
                  this.hass.config.time_zone,
                  lang,
                ) ?? t(lang, "common.na"),
            })
          : t(lang, "toast.upload_schedule_off"),
      );
    }
  };

  /** Focus one category row's select after its write: a disabled select drops
   *  focus, so this runs after the pending flag cleared and the render applied. */
  private async _focusShareCategory(kind: string, id: string): Promise<void> {
    await this.updateComplete;
    const tab = this._shareTabEl();
    await tab?.updateComplete;
    tab?.focusCategorySelect(kind, id);
  }

  /** Try again on the first-read error block. */
  private _onShareRetry = (): void => {
    void this._loadShareState();
  };

  /** The conflict banner's Reload: re-read the share state; the banner clears
   *  once the read committed and focus returns to the Share tab button. */
  private _onShareReload = (): void => {
    this._actionError = null;
    this._shareOwnsActionError = false;
    void this._loadShareState().then((committed) => {
      if (!committed) {
        return;
      }
      this._shareConflict = false;
      this.requestUpdate();
      void this.updateComplete.then(() => {
        const tabs = this.renderRoot.querySelector("pg-tabs");
        (tabs?.shadowRoot?.querySelector("#tab-share") as HTMLElement | null)?.focus();
      });
    });
  };

  /** The power-window checkbox (SHARE-03, D-14): one write, the checkbox locks,
   *  the state is re-read, and only then does the lock lift. A successful write
   *  is applied locally at once and re-read quietly, so the box keeps the
   *  accepted value even if the re-read fails transiently. A failed write shows
   *  the action-error banner and the quiet re-read reverts the box (an
   *  unauthorized answer still lands on the forbidden state). */
  private _onShareConsent = async (event: Event): Promise<void> => {
    if (this._shareConsentPending || this.hass.connected !== true) {
      return;
    }
    const next =
      (event as CustomEvent<{ window?: boolean }>).detail?.window === true;
    // Read before the write: a change of this setting pauses an upload consent
    // (S49), and the re-read must not change which toast this press earns.
    const uploadConsented = this._shareState?.upload.consent != null;
    this._shareClearFailures();
    this._shareConsentPending = true;
    this.requestUpdate();
    let failed = false;
    try {
      await setShareConsent(this.hass, next);
      const current = this._shareState;
      if (current !== null) {
        this._shareState = {
          ...current,
          consent: { ...current.consent, window: next },
        };
      }
    } catch (err) {
      failed = true;
      this._shareFail(rawCode(err));
    }
    await this._loadShareState({ busy: false, quiet: true });
    this._shareConsentPending = false;
    this.requestUpdate();
    if (!failed) {
      this._showToastText(
        t(
          this._lang,
          uploadConsented
            ? next
              ? "toast.share_consent_on_paused"
              : "toast.share_consent_off_paused"
            : next
              ? "toast.share_consent_on"
              : "toast.share_consent_off",
        ),
      );
    }
  };

  /** A category select or Confirm (D-12): one write carrying the row's `expect`
   *  token, every category control locks, the state is re-read, the lock lifts
   *  and focus returns to the row's select. `conflict` applies nothing and shows
   *  the conflict banner with its Reload; any other error shows the action-error
   *  banner and the re-read reverts the row. */
  private _onShareCategory = async (event: Event): Promise<void> => {
    if (this._shareCategoryPending || this.hass.connected !== true) {
      return;
    }
    const detail = (
      event as CustomEvent<{
        kind: "device" | "candidate";
        id: string;
        category: string;
        expect: string;
      }>
    ).detail;
    if (!detail) {
      return;
    }
    const lang = this._lang;
    const row = this._shareState?.rows.find(
      (r) => r.kind === detail.kind && r.id === detail.id,
    );
    const name = row?.name ?? t(lang, "candidate.unnamed");
    this._shareClearFailures();
    this._shareCategoryPending = true;
    this.requestUpdate();
    let outcome: "ok" | "conflict" | "error" = "ok";
    try {
      await setShareCategory(this.hass, {
        kind: detail.kind,
        id: detail.id,
        category: detail.category,
        expect: detail.expect,
      });
    } catch (err) {
      const code = rawCode(err);
      if (code === "conflict") {
        outcome = "conflict";
      } else {
        outcome = "error";
        this._shareFail(code);
      }
    }
    await this._loadShareState({ busy: false, quiet: outcome !== "ok" });
    this._shareCategoryPending = false;
    this.requestUpdate();
    if (outcome === "conflict") {
      this._shareRaiseConflict();
      return;
    }
    if (outcome === "ok") {
      const category = (SHARE_CATEGORIES as readonly string[]).includes(
        detail.category,
      )
        ? t(lang, `share.category.${detail.category}` as StringKey)
        : t(lang, "share.category.unrecognised", { code: detail.category });
      this._showToastText(t(lang, "toast.share_category", { name, category }));
    }
    void this._focusShareCategory(detail.kind, detail.id);
  };

  /** Build preview (SHARE-04, D-05, D-16): the button reads Building preview…
   *  at once; a refusal raises its banner and never touches an existing build;
   *  on ok the running job joins the state and the 3 s poll takes over. */
  private _onShareBuild = async (): Promise<void> => {
    const state = this._shareState;
    if (
      state === null ||
      this.hass.connected !== true ||
      this._shareStatus === "building" ||
      state.job?.state === "running"
    ) {
      return;
    }
    this._shareClearFailures();
    this._shareAttempt = { sawRunning: false };
    this._shareStatus = "building";
    this.requestUpdate();
    try {
      const result = await startShareBuild(this.hass);
      if (result.ok) {
        this._shareState = { ...(this._shareState ?? state), job: result.job };
        if (this._shareAttempt !== null && result.job.state === "running") {
          this._shareAttempt.sawRunning = true;
        }
        this.requestUpdate();
        this._scheduleSharePoll();
        return;
      }
      this._shareStatus = null;
      this._shareAttempt = null;
      const code = result.refused.code;
      this._shareRaiseRefusal(
        shareRefusalKey(code),
        code,
        result.refused.details?.limit_bytes ?? this._shareState?.limit_bytes,
      );
    } catch (err) {
      this._shareStatus = null;
      this._shareAttempt = null;
      this._shareFail(rawCode(err));
    }
    // The refusal or failure leaves the page as the server has it.
    await this._loadShareState({ busy: false, quiet: true });
  };

  /** Download file (SHARE-01, D-09): the authenticated fetch, the blob saved
   *  through one anchor, the toast. 404 re-reads the state (the server reports
   *  the pruned file stale) and, once that re-read committed, focuses Rebuild
   *  preview; 409 is the corrupt
   *  banner; 401/403 the forbidden state; anything else the action-error banner
   *  with the button re-enabled. The build id is captured before the request. */
  private _onShareDownload = async (): Promise<void> => {
    if (this._shareDownloadPending || this.hass.connected !== true) {
      return;
    }
    const state = this._shareState;
    if (
      state === null ||
      state.build === null ||
      shareViewState(state) !== "ready"
    ) {
      return;
    }
    const buildId = state.build.build_id;
    const lang = this._lang;
    this._shareClearFailures();
    this._shareDownloadPending = true;
    this.requestUpdate();
    let refocusBuild = false;
    try {
      const file = await fetchShareFile(this.hass, buildId);
      if (file.status === 200 && file.blob !== null) {
        const fileName = exportFileName(buildId);
        this.saveShareBlob(file.blob, fileName);
        this._showToastText(t(lang, "toast.share_downloaded", { file: fileName }));
      } else if (file.status === 404) {
        refocusBuild = await this._loadShareState({ busy: false });
      } else if (file.status === 409) {
        this._shareRaiseRefusal("banner.share_corrupt", file.code, null);
        await this._loadShareState({ busy: false, quiet: true });
      } else if (file.status === 401 || file.status === 403) {
        this._shareLoad = "forbidden";
      } else {
        this._shareFail(String(file.status));
      }
    } catch (err) {
      this._shareFail(rawCode(err));
    }
    this._shareDownloadPending = false;
    this.requestUpdate();
    if (refocusBuild) {
      void this._focusShareBuild();
    }
  };

  /** Save the downloaded bytes through one programmatic anchor (D-09, T-16-28).
   *
   *  The only programmatic `href` in the panel: a `blob:` object URL assigned as
   *  a property, never a template binding, so the sink scanner needs no
   *  allow-list. The bytes are the response body untouched (no re-encoding), so
   *  the file on disk hashes to the SHA the page shows. The anchor is clicked
   *  and removed at once; the object URL is revoked after a short delay so the
   *  browser has begun reading it. */
  private saveShareBlob(blob: Blob, fileName: string): void {
    const objectUrl = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = objectUrl;
    anchor.download = fileName;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    window.setTimeout(() => URL.revokeObjectURL(objectUrl), 30_000);
  }

  /** Copy SHA-256 finished (the card tried the clipboard, then the selection
   *  fallback): the toast names the outcome (UI-SPEC S37). */
  private _onShareCopied = (event: Event): void => {
    const ok = (event as CustomEvent<{ ok?: boolean } | null>).detail?.ok === true;
    this._showToastText(
      t(this._lang, ok ? "toast.share_sha_copied" : "toast.share_sha_copy_failed"),
    );
  };

  // --- Review merge into a device (S26; MRG-01, D-09b, D-10) ----------------

  /** The candidate detail's "Merge into device…" button fires this. The candidate
   *  is captured now, so a reload while the picker is open cannot change the source. */
  private _onReviewMergeDeviceOpen = (): void => {
    const row = this._detail?.candidate ?? null;
    if (row === null) {
      return;
    }
    this._reviewMergeTarget = row;
    this._reviewMergeOpen = true;
    this._reviewMergePending = false;
    this._reviewMergeError = null;
    this._reviewMergeConflict = false;
    this.requestUpdate();
    void this.updateComplete.then(() => this._reviewMergeDialogEl()?.open());
  };

  private _onReviewMergeCancel = (): void => {
    this._reviewMergeOpen = false;
    this._reviewMergePreselect = null;
    this._reviewMergeError = null;
    this.requestUpdate();
  };

  private _reviewMergeDialogEl(): PgDialog | null {
    return this.renderRoot.querySelector(
      "pg-merge-device-dialog",
    ) as PgDialog | null;
  }

  /** Start a merge from Review (S26): one source (the captured candidate) into
   *  the picked device, guarded by the device's `expect_v` and the candidate's
   *  `expect`. Success removes the candidate in place, shows
   *  `toast.mrg_started_device` with `Open device` and re-reads the list; a
   *  `conflict` closes the dialog and shows `banner.mrg_start_stale` with
   *  `Reload list`; any other code shows `error.generic` with `{code}`. */
  private _onReviewMergeSubmit = async (event: Event): Promise<void> => {
    const picked =
      (event as CustomEvent<{ target?: MergeTarget | null }>).detail?.target ??
      null;
    const row = this._reviewMergeTarget;
    if (this._reviewMergePending) {
      return;
    }
    // The preselect has done its job once the picker opened; clear it here so a
    // later shipped open starts unchecked (S62).
    this._reviewMergePreselect = null;
    const dialog = this._reviewMergeDialogEl();
    if (row === null || picked === null) {
      // No captured source or no pick: close with the stale banner, start nothing.
      this._reviewMergeOpen = false;
      this._reviewMergeConflict = true;
      this.requestUpdate();
      void this.updateComplete.then(() => dialog?.close());
      return;
    }
    this._reviewMergePending = true;
    this._reviewMergeError = null;
    this._reviewMergeConflict = false;
    this._actionError = null;
    // The post-action selection rule reads the ids and the acted-on candidate.
    this._actionPreviousIds = (this._rows ?? []).map((r) => r.signature_id);
    this._actionRemovedId = row.signature_id;
    this.requestUpdate();
    try {
      await startMerge(this.hass, picked.uuid, picked.expect_v, [
        { signature_id: row.signature_id, expect: row.expect },
      ]);
      this._reviewMergePending = false;
      this._reviewMergeOpen = false;
      const name = row.name || t(this._lang, "candidate.unnamed");
      const device = picked.name || t(this._lang, "candidate.unnamed");
      this.requestUpdate();
      void this.updateComplete.then(async () => {
        dialog?.close();
        this._showMergeStartedDeviceToast(name, device, picked.uuid);
        const status = await this._loadList(true);
        if (status !== "ok") {
          return;
        }
        await this._afterActionApply("merge");
      });
    } catch (err) {
      this._reviewMergePending = false;
      const code = rawCode(err);
      if (code === "conflict") {
        this._reviewMergeOpen = false;
        this._reviewMergeConflict = true;
        this._reviewMergeError = null;
        this.requestUpdate();
        void this.updateComplete.then(() => {
          dialog?.close();
          this._focusReviewMergeBanner();
        });
      } else {
        this._reviewMergeError = t(this._lang, "error.generic", { code });
        this.requestUpdate();
      }
    }
  };

  /** The S26 success action toast (10 s): `Open device` switches to the Devices
   *  tab with that device selected. */
  private _showMergeStartedDeviceToast(
    name: string,
    device: string,
    uuid: string,
  ): void {
    const text = t(this._lang, "toast.mrg_started_device", { name, device });
    const action: ToastAction = {
      label: t(this._lang, "mrg.open_device"),
      onAction: () => this._openDeviceFromToast(uuid),
    };
    this._showActionToast(text, action);
  }

  /** Open device (the S26 toast action): the Devices tab, that device selected,
   *  focus on its name (UI-SPEC S26 success, Selection and focus). */
  private _openDeviceFromToast = (uuid: string): void => {
    this._tab = "devices";
    this._devConflict = false;
    this._devProposalConflict = false;
    this._devMergeConflict = false;
    this._devSelected = uuid;
    this.requestUpdate();
    void this._loadDevices().then(() => {
      this._ensureDeviceDetail();
      void this.updateComplete.then(() => this._focusDeviceName());
    });
  };

  private _onReviewMergeReload = (): void => {
    this._reviewMergeConflict = false;
    this._reviewMergeError = null;
    void this._onReloadList();
  };

  private _focusReviewMergeBanner(): void {
    const banner = this.renderRoot.querySelector("pg-banner.review-merge-stale");
    const button = banner?.shadowRoot?.querySelector(".action") as
      | HTMLElement
      | null;
    button?.focus();
  }

  // --- Occurrence dismissal (DISM-01, DISM-04; UI-SPEC S17, S19, S23) --------

  /** The open detail's occurrence target (candidate or device), or null. */
  private _occurrenceTarget(): Target | null {
    if (this._tab === "devices") {
      const uuid = this._devDetail?.device.uuid;
      return uuid ? { kind: "device", id: uuid } : null;
    }
    const sig = this._detail?.candidate.signature_id;
    return sig ? { kind: "candidate", id: sig } : null;
  }

  /** True while the open detail's occurrence target is still the one an in-flight
   *  occurrence request started against (DISM-01, review round 3, #13).
   *
   *  A device/candidate switch clears the pending guard (`_clearDeviceDetail` /
   *  `_clearDetail`), so a stale completion must not then unlock or overwrite the
   *  new selection: it re-checks this before mutating pending, the toast or a
   *  banner. A request that started with no open detail (`null`) matches only
   *  while no detail is open. */
  private _sameOccurrenceTarget(target: Target | null): boolean {
    const now = this._occurrenceTarget();
    if (target === null) {
      return now === null;
    }
    if (now === null || now.kind !== target.kind || now.id !== target.id) {
      return false;
    }
    // A list refresh can reassign `_selected`/`_devSelected` without clearing
    // the detail (`_loadList`/`_loadDevices` on the kept-selection path), so the
    // target still resolves through the now-stale detail: also require the live
    // selection to name the target, or a stale completion would mutate the NEW
    // selection's pending guards and banners (review round 4, #13).
    const selected = target.kind === "device" ? this._devSelected : this._selected;
    return selected === target.id;
  }

  /** Drop the Review detail's per-selection occurrence transients when a list
   *  refresh reassigns `_selected` without going through `_clearDetail` (review
   *  round 4, #13). A stale dismiss/restore completion then finds no pending
   *  guard to strand on the new selection. */
  private _settleOccurrenceTransients(): void {
    this._occPendingStart = null;
    this._occPendingRestore = null;
    this._occConflict = false;
  }

  /** The Devices sibling of `_settleOccurrenceTransients`: drop the proposal
   *  accept/discard guards and the stale banner of a selection a list refresh
   *  replaced (review round 4, #12). */
  private _settleProposalTransients(): void {
    this._devProposalPending = null;
    this._devProposalError = null;
    this._devProposalConflict = false;
  }

  /** The open detail's evidence occurrences (the rows the table shows). */
  private _occurrenceRows(): Occurrence[] {
    const ev =
      this._tab === "devices" ? this._devDetail?.evidence : this._detail?.evidence;
    if (ev && ev.state === "ready" && ev.data) {
      return (ev.data.occurrences as Occurrence[] | undefined) ?? [];
    }
    return [];
  }

  /** The removable row keys (start_ms) before a dismissal, for focus placement. */
  private _occurrenceKeys(): string[] {
    return this._occurrenceRows()
      .map((occ) => occ.start_ms)
      .filter((ms): ms is number => typeof ms === "number")
      .map((ms) => String(ms));
  }

  /** The open detail's dismissed tombstone ids (S21 focus placement). */
  private _dismissedIds(): string[] {
    const ev =
      this._tab === "devices" ? this._devDetail?.evidence : this._detail?.evidence;
    if (ev && ev.state === "ready" && ev.data) {
      return (ev.data.dismissed ?? []).map((run) => run.id);
    }
    return [];
  }

  private _whenText(ms: number | null | undefined): string {
    return (
      formatWhen(ms, this.hass.config.time_zone, this._lang) ??
      t(this._lang, "common.na")
    );
  }

  private _onOccurrenceDismiss = (event: Event): void => {
    const detail = (event as CustomEvent<OccurrenceDismissDetail>).detail;
    // The dialog path keys on `plug_labelled` alone, never on `captured` (D-22):
    // a detected run the backend marks plug_labelled (it overlaps another
    // target's plug-labelled capture) opens the S20 dialog too.
    if (detail.plug_labelled) {
      this._openOccurrenceConfirm(detail);
      return;
    }
    void this._dismissOccurrence(detail, false);
  };

  /** One-tap dismissal of a run on the open target (DISM-01, D-09).
   *
   *  The toast with Undo is shown BEFORE the detail re-read so it survives a
   *  re-read that finds the target gone (D-23: dismissing the last run of a
   *  capture preview makes it leave Review; Undo is the only way back). Focus
   *  moves to the next row's button, or the runs heading when none is left. */
  private async _dismissOccurrence(
    detail: OccurrenceDismissDetail,
    confirm: boolean,
  ): Promise<void> {
    const target = this._occurrenceTarget();
    if (target === null || this._occPendingStart !== null) {
      return;
    }
    const keys = this._occurrenceKeys();
    this._occPendingStart = detail.start_ms;
    this._occConflict = false;
    this._actionError = null;
    this.requestUpdate();
    let answer: DismissAnswer;
    try {
      answer = await dismissOccurrence(this.hass, target, detail.start_ms, confirm);
    } catch (err) {
      // A selection switch mid-flight cleared `_occPendingStart`; drop the stale
      // failure so it raises no banner (or dialog) on the new selection
      // (review round 3, #13).
      if (!this._sameOccurrenceTarget(target)) {
        return;
      }
      this._occPendingStart = null;
      const code = rawCode(err);
      if (code === "plug_confirm_required") {
        // The backend refused a plug-labelled run the panel did not know about:
        // open the S20 dialog (DISM-05, D-22).
        this._openOccurrenceConfirm(detail);
        return;
      }
      this._onOccurrenceFailure(code);
      return;
    }
    // A device/candidate switch mid-flight reset the pending guard; do not show
    // the Undo toast or move focus for a detail that is no longer open
    // (review round 3, #13).
    if (!this._sameOccurrenceTarget(target)) {
      return;
    }
    // Show the Undo toast BEFORE the re-read (D-23).
    this._showDismissToast(answer, detail);
    this._occPendingStart = null;
    await this._rereadOpenDetail();
    if (this._tab !== "devices" && this._detailError !== null) {
      // The candidate left the list (D-23): reload so it disappears from Review.
      await this._loadList(true);
    }
    await this.updateComplete;
    this._focusOccurrenceAfterRemoval(detail.origin, keys, String(detail.start_ms));
  }

  /** The only origin branch of the dismissal path: where focus lands (S17/S18). */
  private _focusOccurrenceAfterRemoval(
    origin: string,
    keys: string[],
    removedKey: string,
  ): void {
    const focus = focusAfterRemoval(keys, removedKey);
    if (origin === "tile") {
      this._focusAfterTileRemoval(focus);
    } else {
      this._focusAfterRemoval(focus);
    }
  }

  /** The dismissal success toast with its Undo action (S19). */
  private _showDismissToast(answer: DismissAnswer, detail: OccurrenceDismissDetail): void {
    const text = t(this._lang, dismissToastKey(answer.below_min), {
      when: this._whenText(detail.when_ms),
    });
    const id = answer.id;
    this._showActionToast(text, {
      label: t(this._lang, "occ.undo"),
      onAction: () => void this._restoreOccurrence(id),
    });
  }

  /** Open the S20 plug-labelled confirm dialog for a run (DISM-05). */
  private _openOccurrenceConfirm(detail: OccurrenceDismissDetail): void {
    const target = this._occurrenceTarget();
    if (target === null) {
      return;
    }
    this._occDialogDetail = detail;
    this._occDialogTarget = target;
    this._occDialogPending = false;
    this._occDialogError = null;
    this.requestUpdate();
    void this.updateComplete.then(() => this._occDialogEl()?.open());
  }

  private _occDialogEl(): PgOccurrenceDismissDialog | null {
    return this.renderRoot.querySelector("pg-occurrence-dismiss-dialog");
  }

  /** S20 submit: dismiss with `confirm_plug_run` true, then the S19 path. */
  private _onOccDialogSubmit = (): void => {
    void this._submitOccurrenceConfirm();
  };

  private async _submitOccurrenceConfirm(): Promise<void> {
    const detail = this._occDialogDetail;
    const target = this._occDialogTarget;
    if (detail === null || target === null || this._occDialogPending) {
      return;
    }
    const keys = this._occurrenceKeys();
    this._occDialogPending = true;
    this._occDialogError = null;
    this.requestUpdate();
    let answer: DismissAnswer;
    try {
      answer = await dismissOccurrence(this.hass, target, detail.start_ms, true);
    } catch (err) {
      // A selection switch mid-flight reset the guard; drop the stale failure so
      // it raises no banner on the new selection (review round 3, #13).
      if (!this._sameOccurrenceTarget(target)) {
        return;
      }
      this._occDialogPending = false;
      const code = rawCode(err);
      if (code === "conflict") {
        // Nothing is applied; close and raise the stale banner (S20, S23).
        this._occDialogDetail = null;
        this._occDialogTarget = null;
        this.requestUpdate();
        void this.updateComplete.then(() => {
          this._occDialogEl()?.close();
          this._onOccurrenceFailure(code);
        });
        return;
      }
      this._occDialogError = t(this._lang, "error.generic", { code });
      this.requestUpdate();
      return;
    }
    // A device/candidate switch mid-flight reset the guard; do not close the
    // dialog, show a toast or move focus for a detail that is no longer open
    // (review round 3, #13).
    if (!this._sameOccurrenceTarget(target)) {
      return;
    }
    this._occDialogPending = false;
    this._occDialogDetail = null;
    this._occDialogTarget = null;
    this.requestUpdate();
    await this.updateComplete;
    this._occDialogEl()?.close();
    this._showDismissToast(answer, detail);
    await this._rereadOpenDetail();
    if (this._tab !== "devices" && this._detailError !== null) {
      await this._loadList(true);
    }
    await this.updateComplete;
    this._focusOccurrenceAfterRemoval(detail.origin, keys, String(detail.start_ms));
  }

  /** S20 cancel: keep the run and return focus to the opener (pg-dialog does). */
  private _onOccDialogCancel = (): void => {
    this._occDialogDetail = null;
    this._occDialogTarget = null;
    this._occDialogError = null;
    this.requestUpdate();
  };

  /** Map a refused dismissal or undo: `conflict` raises the stale banner, any
   *  other code the action-error banner (UI-SPEC S23). */
  private _onOccurrenceFailure(code: string): void {
    if (code === "conflict") {
      this._occConflict = true;
      this.requestUpdate();
      void this.updateComplete.then(() => this._focusOccurrenceBanner());
      return;
    }
    this._actionError = code;
    this.requestUpdate();
  }

  /** Undo (the toast action): restore by tombstone id, re-read, then announce.
   *
   *  Guarded like `_restoreFromList` by `_occPendingRestore`, so a double-tap on
   *  Undo cannot fire `restoreOccurrence` twice (a second, conflicting answer
   *  would raise a misleading stale banner after a successful restore; review
   *  round 2, #17). */
  private async _restoreOccurrence(id: string): Promise<void> {
    if (this._occPendingRestore !== null) {
      return;
    }
    const target = this._occurrenceTarget();
    this._occPendingRestore = id;
    this._occConflict = false;
    this._actionError = null;
    this.requestUpdate();
    try {
      await restoreOccurrence(this.hass, id);
    } catch (err) {
      // A selection switch mid-flight reset the guard; drop the stale failure so
      // it raises no banner on the new selection (review round 3, #13).
      if (!this._sameOccurrenceTarget(target)) {
        return;
      }
      this._occPendingRestore = null;
      this._onOccurrenceFailure(rawCode(err));
      return;
    }
    // A device/candidate switch mid-flight reset the guard; do not re-read,
    // move focus or announce for a detail that is no longer open
    // (review round 3, #13).
    if (!this._sameOccurrenceTarget(target)) {
      return;
    }
    this._occPendingRestore = null;
    if (this._occurrenceTarget() === null && this._tab !== "devices") {
      // The detail left Review (D-23): reload the list so the preview returns.
      await this._loadList(true);
    } else {
      await this._rereadOpenDetail();
    }
    await this.updateComplete;
    // Move focus to the runs heading BEFORE the restored toast: the removed Undo
    // button must not hold the toast's focus pause (S19, Antigravity L451@87f53d3).
    this._focusRunsHeading();
    this._showToastText(t(this._lang, "toast.occ_restored"));
  }

  /** Restore run (the S21 dismissed list): restore by tombstone id, re-read the
   *  open detail (server truth), then move focus per `focusAfterRestore` and
   *  announce. Needs no confirm, also for plug-labelled runs (D-11). */
  private _onOccurrenceRestore = (event: Event): void => {
    const id = (event as CustomEvent<{ id: string }>).detail.id;
    void this._restoreFromList(id);
  };

  private async _restoreFromList(id: string): Promise<void> {
    if (this._occPendingRestore !== null) {
      return;
    }
    const target = this._occurrenceTarget();
    const ids = this._dismissedIds();
    this._occPendingRestore = id;
    this._occConflict = false;
    this._actionError = null;
    this.requestUpdate();
    try {
      await restoreOccurrence(this.hass, id);
    } catch (err) {
      // A selection switch mid-flight reset the guard; drop the stale failure so
      // it raises no banner on the new selection (review round 3, #13).
      if (!this._sameOccurrenceTarget(target)) {
        return;
      }
      this._occPendingRestore = null;
      this._onOccurrenceFailure(rawCode(err));
      return;
    }
    // A device/candidate switch mid-flight reset the guard; do not re-read,
    // move focus or announce for a detail that is no longer open
    // (review round 3, #13).
    if (!this._sameOccurrenceTarget(target)) {
      return;
    }
    this._occPendingRestore = null;
    await this._rereadOpenDetail();
    if (this._tab !== "devices" && this._detailError !== null) {
      await this._loadList(true);
    }
    await this.updateComplete;
    const remaining = ids.filter((key) => key !== id);
    this._focusAfterRestore(focusAfterRestore(ids, id, remaining.length > 0));
    this._showToastText(t(this._lang, "toast.occ_restored"));
  }

  /** Re-read the open detail (candidate or device) and await its commit. */
  private async _rereadOpenDetail(): Promise<void> {
    if (this._tab === "devices") {
      const id = this._devSelected;
      if (id !== null) {
        this._devDetailRequestedFor = id;
        await this._loadDeviceDetail(id);
      }
      return;
    }
    const id = this._selected;
    if (id !== null) {
      this._detailRequestedFor = id;
      await this._loadDetail(id);
    }
  }

  private _occurrenceDetailEl():
    | {
        focusRun(startMs: number): void;
        focusTile(startMs: number): void;
        focusHeading(): void;
        focusTracesHeading(): void;
        focusRestore(id: string): void;
        focusDisclosure(): void;
      }
    | null {
    return this._tab === "devices" ? this._deviceDetailEl() : this._detailEl();
  }

  /** Focus the next row's Dismiss button, else the runs heading (S17 focus). */
  private _focusAfterRemoval(focus: FocusTarget): void {
    const el = this._occurrenceDetailEl();
    if (focus.kind === "item") {
      el?.focusRun(Number(focus.key));
    } else {
      el?.focusHeading();
    }
  }

  /** Focus the next tile's footer button, else the traces heading (S18 focus). */
  private _focusAfterTileRemoval(focus: FocusTarget): void {
    const el = this._occurrenceDetailEl();
    if (focus.kind === "item") {
      el?.focusTile(Number(focus.key));
    } else {
      el?.focusTracesHeading();
    }
  }

  /** Focus the next Restore button, else the disclosure, else the heading (S21). */
  private _focusAfterRestore(focus: RestoreFocusTarget): void {
    const el = this._occurrenceDetailEl();
    if (focus.kind === "item") {
      el?.focusRestore(focus.key);
    } else if (focus.kind === "disclosure") {
      el?.focusDisclosure();
    } else {
      el?.focusHeading();
    }
  }

  private _focusRunsHeading(): void {
    this._occurrenceDetailEl()?.focusHeading();
  }

  /** Focus the stale-run banner's action button (UI-SPEC S23 focus map). */
  private _focusOccurrenceBanner(): void {
    const banner = this.renderRoot.querySelector("pg-banner.occ-stale");
    const button = banner?.shadowRoot?.querySelector(".action") as HTMLElement | null;
    button?.focus();
  }

  /** The stale-run banner action (S23): re-read the open detail's evidence. */
  private _onOccurrenceReload = (): void => {
    this._occConflict = false;
    this._occPendingStart = null;
    void this._rereadOpenDetail().then(() => {
      void this.updateComplete.then(() => {
        if (this._occurrenceTarget() !== null) {
          this._focusRunsHeading();
        } else {
          this._listEl()?.focusHeading();
        }
      });
    });
  };

  private _showActionToast(text: string, action: ToastAction): void {
    (this.renderRoot.querySelector("pg-toast") as PgToast | null)?.show(
      text,
      action,
      TOAST_ACTION_MS,
    );
  }

  private _showToastText(text: string): void {
    (this.renderRoot.querySelector("pg-toast") as PgToast | null)?.show(text);
  }

  /** The pg-device-detail of the open Devices tab (across its shadow root). */
  private _deviceDetailEl(): PgDeviceDetail | null {
    const tab = this.renderRoot.querySelector("pg-devices-tab");
    return (
      (tab?.shadowRoot?.querySelector("pg-device-detail") as PgDeviceDetail | null) ??
      null
    );
  }

  /** Focus the device name (a successful Accept or Discard; UI-SPEC focus map). */
  private _focusDeviceName(): void {
    this._deviceDetailEl()?.focusName();
  }

  /** Focus the stale-proposal banner's action button (UI-SPEC S23 focus map). */
  private _focusProposalBanner(): void {
    const banner = this.renderRoot.querySelector("pg-banner.prop-stale");
    const button = banner?.shadowRoot?.querySelector(".action") as HTMLElement | null;
    button?.focus();
  }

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
    // The S25 device merge dialog is a second pg-merge-dialog instance; its class
    // keeps the query unambiguous.
    if (this._devMergeOpen) {
      return this.renderRoot.querySelector(
        "pg-merge-dialog.merge-device",
      ) as PgDialog | null;
    }
    if (this._dialog === "rename") {
      return this.renderRoot.querySelector("pg-rename-dialog:not(.device-rename)");
    }
    if (this._dialog === "confirm") {
      return this.renderRoot.querySelector("pg-confirm-dialog");
    }
    if (this._dialog === "merge") {
      return this.renderRoot.querySelector("pg-merge-dialog:not(.merge-device)");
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
    if (action === "compare-resembles") {
      // The S62 hint action: open the shipped Compare picker with the hinted
      // device pre-checked and the candidate as opener; it sends nothing.
      const candidate = this._detail?.candidate ?? null;
      const uuid = candidate?.resembles?.uuid ?? null;
      if (candidate !== null && uuid !== null) {
        this._openCompare(
          {
            kind: "candidate",
            id: candidate.signature_id,
            name: candidate.name,
            type: candidate.kind === "program" ? "program" : "switched",
          },
          { kind: "device", id: uuid },
        );
      }
      return;
    }
    if (action === "merge-device") {
      // S26: the candidate detail's "Merge into device…" button opens the picker
      // with nothing pre-checked (only the S62 hint preselects a device).
      this._reviewMergePreselect = null;
      this._onReviewMergeDeviceOpen();
      return;
    }
    if (action === "merge-resembles") {
      // The S62 hint action: open the S26 picker with the hinted device
      // pre-checked; the shipped submit remains the only write.
      const uuid = this._detail?.candidate?.resembles?.uuid ?? null;
      if (uuid !== null) {
        this._reviewMergePreselect = uuid;
        this._onReviewMergeDeviceOpen();
      }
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
          .mergeHidden=${this._mergeHiddenN}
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
        .mergeTargets=${this._mergeTargets}
        .disabled=${actionsDisabled({
          connected: this.hass.connected === true,
          pending: this._dialogPending,
        })}
        .pendingStart=${this._occPendingStart}
        .pendingRestoreId=${this._occPendingRestore}
        .offline=${this.hass.connected !== true}
        @pg-check=${this._onRetryDetail}
        @pg-action=${this._onAction}
        @pg-occurrence-dismiss=${this._onOccurrenceDismiss}
        @pg-occurrence-restore=${this._onOccurrenceRestore}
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

  /** The stale-proposal banner (S23): danger, one text action that reloads the
   *  device. Rendered outside the Phase 10 stack because its trigger is the
   *  proposal surface, not a list read. */
  private _renderPropStale(lang: Lang) {
    return html`<pg-banner
      class="prop-stale"
      variant="danger"
      .text=${t(lang, "banner.prop_stale")}
      .actionLabel=${t(lang, "banner.prop_stale_action")}
      @pg-action=${this._onProposalReload}
    ></pg-banner>`;
  }

  /** The stale-run banner (S23): danger, one text action that re-reads the open
   *  detail's evidence and dismissed list. Rendered outside the Phase 10 stack
   *  because its trigger is an occurrence action, not a list read. */
  private _renderOccStale(lang: Lang) {
    return html`<pg-banner
      class="occ-stale"
      variant="danger"
      .text=${t(lang, "banner.occ_stale")}
      .actionLabel=${t(lang, "banner.occ_stale_action")}
      @pg-action=${this._onOccurrenceReload}
    ></pg-banner>`;
  }

  /** The stale-start banner (S25/S26): danger, one text action that reloads the
   *  device (S25) or the list (S26). Rendered outside the Phase 10 stack because
   *  its trigger is a merge start, not a list read. */
  private _renderDevMergeStale(lang: Lang) {
    return html`<pg-banner
      class="dev-merge-stale"
      variant="danger"
      .text=${t(lang, "banner.mrg_start_stale")}
      .actionLabel=${t(lang, "banner.prop_stale_action")}
      @pg-action=${this._onDeviceMergeReload}
    ></pg-banner>`;
  }

  /** The S26 stale-start banner: danger, one text action that reloads the list. */
  private _renderReviewMergeStale(lang: Lang) {
    return html`<pg-banner
      class="review-merge-stale"
      variant="danger"
      .text=${t(lang, "banner.mrg_start_stale")}
      .actionLabel=${t(lang, "banner.conflict_action")}
      @pg-action=${this._onReviewMergeReload}
    ></pg-banner>`;
  }

  /** The S29 stale-undo banner: the merge can no longer be undone; one text
   *  action reloads the device. */
  private _renderMergeUndoStale(lang: Lang) {
    return html`<pg-banner
      class="mrg-undo-stale"
      variant="danger"
      .text=${t(lang, "banner.mrg_undo_stale")}
      .actionLabel=${t(lang, "banner.prop_stale_action")}
      @pg-action=${this._onMergeUndoReload}
    ></pg-banner>`;
  }

  /** The S29 refused-undo banner (a race with a newer version); the same reload
   *  action. */
  private _renderMergeUndoBlocked(lang: Lang) {
    return html`<pg-banner
      class="mrg-undo-blocked"
      variant="danger"
      .text=${t(lang, "banner.mrg_undo_blocked")}
      .actionLabel=${t(lang, "banner.prop_stale_action")}
      @pg-action=${this._onMergeUndoReload}
    ></pg-banner>`;
  }

  /** The S79 stale-versions banner: a rollback answered `conflict`, so nothing was
   *  rolled back; one text action reloads the device (D-17). */
  private _renderVersionsStale(lang: Lang) {
    return html`<pg-banner
      class="dev-versions-stale"
      variant="danger"
      .text=${t(lang, "dev.versions.stale")}
      .actionLabel=${t(lang, "banner.prop_stale_action")}
      @pg-action=${this._onRollbackReload}
    ></pg-banner>`;
  }

  /** The S80 stale-rename banner: a rename answered `conflict`, so the device was
   *  not renamed; one text action reloads the device, no overwrite (D-14, D-27). */
  private _renderRenameStale(lang: Lang) {
    return html`<pg-banner
      class="dev-rename-stale"
      variant="danger"
      .text=${t(lang, "dev.rename.stale")}
      .actionLabel=${t(lang, "banner.prop_stale_action")}
      @pg-action=${this._onDeviceRenameReload}
    ></pg-banner>`;
  }

  private _renderBanners(lang: Lang) {
    const training = this._tab === "training";
    const kinds = bannerStack({
      reloadRequired: this._reloadRequired,
      offline: this.hass.connected !== true,
      conflict: this._detailError === "conflict" || this._devConflict || this._captureConflict,
      actionError: this._actionError !== null,
    }).filter(
      (kind) => !training || kind === "reload_required" || kind === "offline",
    );
    // The Review/Devices/Capture conflict, stale and undo banners belong to
    // surfaces the Training tab does not show (D-14, D-16): skip them there
    // (review Antigravity MEDIUM L475@45c1e89).
    const propStale = !training && this._devProposalConflict;
    const occStale = !training && this._occConflict;
    const devMergeStale = !training && this._devMergeConflict;
    const reviewMergeStale = !training && this._reviewMergeConflict;
    const undoStale = !training && this._undoStale;
    const undoBlocked = !training && this._undoBlocked;
    // The device-version and rename stale banners (S79/S80, D-17, D-27) live on
    // the Devices tab only, like the S23 proposal stale banner.
    const versionsStale = !training && this._rbkStale;
    const renameStale = !training && this._devRenameConflict;
    // The back-fill banners live on the Devices tab only (D-08): the refusal
    // banner above the device detail and the two stale banners.
    const bkfRefused = this._tab === "devices" && this._bkfRefusal !== null;
    const bkfStale = this._tab === "devices" && this._bkfStale;
    const bkfRemoveStale = this._tab === "devices" && this._bkfRemoveStale;
    // The Share banners live on the Share tab only and clear when it is left
    // (D-13): the refusal, failure and corrupt banner and the conflict banner.
    const shareRefused = this._tab === "share" && this._shareRefusal !== null;
    const shareConflict = this._tab === "share" && this._shareConflict;
    // The upload banner (Phase 17, S50) follows the same Share-tab-only rule.
    const uploadBanner = this._tab === "share" && this._uploadBanner !== null;
    if (
      kinds.length === 0 &&
      !propStale &&
      !occStale &&
      !devMergeStale &&
      !reviewMergeStale &&
      !undoStale &&
      !undoBlocked &&
      !versionsStale &&
      !renameStale &&
      !bkfRefused &&
      !bkfStale &&
      !bkfRemoveStale &&
      !shareRefused &&
      !shareConflict &&
      !uploadBanner
    ) {
      return nothing;
    }
    return html`<div class="banners">
      ${kinds.map((kind) => this._renderBanner(kind, lang))}
      ${propStale ? this._renderPropStale(lang) : nothing}
      ${occStale ? this._renderOccStale(lang) : nothing}
      ${devMergeStale ? this._renderDevMergeStale(lang) : nothing}
      ${reviewMergeStale ? this._renderReviewMergeStale(lang) : nothing}
      ${undoStale ? this._renderMergeUndoStale(lang) : nothing}
      ${undoBlocked ? this._renderMergeUndoBlocked(lang) : nothing}
      ${versionsStale ? this._renderVersionsStale(lang) : nothing}
      ${renameStale ? this._renderRenameStale(lang) : nothing}
      ${bkfRefused ? this._renderBkfRefused(lang) : nothing}
      ${bkfStale ? this._renderBkfStale(lang) : nothing}
      ${bkfRemoveStale ? this._renderBkfRemoveStale(lang) : nothing}
      ${shareRefused ? this._renderShareRefused(lang) : nothing}
      ${shareConflict ? this._renderShareConflict(lang) : nothing}
      ${uploadBanner ? this._renderUploadBanner(lang) : nothing}
    </div>`;
  }

  /** The upload banner (UI-SPEC S50): danger, the host takes the focus so the
   *  sentence is announced; only the consent-mismatch banner carries an action,
   *  the shipped reload (cache-busting) one. The placeholders are text-bound. */
  private _renderUploadBanner(lang: Lang) {
    const banner = this._uploadBanner;
    if (banner === null) {
      return nothing;
    }
    return html`<pg-banner
      class="upload-banner"
      tabindex="-1"
      variant="danger"
      .text=${t(lang, banner.key, banner.params)}
      .actionLabel=${banner.reload ? t(lang, "banner.reload_action") : ""}
      @pg-action=${this._onReload}
    ></pg-banner>`;
  }

  /** The Share refusal, failure or corrupt-file banner (UI-SPEC S40): danger,
   *  no action; the host takes the focus so the sentence is announced. The
   *  placeholders are text-bound values: the size limit and the server's code. */
  private _renderShareRefused(lang: Lang) {
    const refusal = this._shareRefusal;
    if (refusal === null) {
      return nothing;
    }
    return html`<pg-banner
      class="share-refused"
      tabindex="-1"
      variant="danger"
      .text=${t(lang, refusal.key, {
        limit: formatBytes(lang, refusal.limitBytes),
        code: refusal.code ?? "unknown",
      })}
    ></pg-banner>`;
  }

  /** The Share conflict banner (UI-SPEC S34, S40): danger, one text action that
   *  re-reads the share state. */
  private _renderShareConflict(lang: Lang) {
    return html`<pg-banner
      class="share-conflict"
      variant="danger"
      .text=${t(lang, "banner.share_conflict")}
      .actionLabel=${t(lang, "banner.share_reload")}
      @pg-action=${this._onShareReload}
    ></pg-banner>`;
  }

  /** The refused back-fill start banner (BKF-02): danger, the code's sentence,
   *  no action; the host takes the focus so the sentence is announced. */
  private _renderBkfRefused(lang: Lang) {
    return html`<pg-banner
      class="bkf-refused"
      tabindex="-1"
      variant="danger"
      .text=${t(lang, refusalKey(this._bkfRefusal))}
    ></pg-banner>`;
  }

  /** The stale-preview banner (D-08): danger, one text action reloads the device. */
  private _renderBkfStale(lang: Lang) {
    return html`<pg-banner
      class="bkf-stale"
      variant="danger"
      .text=${t(lang, "banner.bkf_stale")}
      .actionLabel=${t(lang, "banner.bkf_reload")}
      @pg-action=${this._onBackfillReload}
    ></pg-banner>`;
  }

  /** The changed-record banner (D-08): danger, the same reload action. */
  private _renderBkfRemoveStale(lang: Lang) {
    return html`<pg-banner
      class="bkf-remove-stale"
      variant="danger"
      .text=${t(lang, "banner.bkf_remove_stale")}
      .actionLabel=${t(lang, "banner.bkf_reload")}
      @pg-action=${this._onBackfillReload}
    ></pg-banner>`;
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

  /** The active tab's panel: one flat dispatch instead of a nested conditional. */
  private _renderTabPanel(
    lang: Lang,
    reviewView: ListView<CandidateRow>,
    twoPane: boolean,
  ) {
    if (this._tab === "review") {
      return html`<div
        class="content ${twoPane ? "two-pane" : ""}"
        role="tabpanel"
        id="panel-review"
        aria-labelledby="tab-review"
      >
        ${this._renderState(lang, reviewView)}
      </div>`;
    }
    if (this._tab === "capture") {
      return this._renderCapturePanel(lang);
    }
    if (this._tab === "share") {
      return this._renderSharePanel(lang);
    }
    if (this._tab === "training") {
      return this._renderTrainingPanel(lang);
    }
    return this._renderDevicesPanel(lang);
  }

  private _renderCapturePanel(lang: Lang) {
    return html`<div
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
    </div>`;
  }

  private _renderSharePanel(lang: Lang) {
    return html`<div
      class="content"
      role="tabpanel"
      id="panel-share"
      aria-labelledby="tab-share"
    >
      <pg-share-tab
        .lang=${lang}
        .offline=${this.hass.connected !== true}
        .loadState=${this._shareLoad}
        .state=${this._shareState}
        .tz=${this.hass.config.time_zone}
        .busy=${this._shareBusy}
        .consentPending=${this._shareConsentPending}
        .categoryPending=${this._shareCategoryPending}
        .downloadPending=${this._shareDownloadPending}
        .uploadPending=${this._uploadConsentPending}
        .uploadRevokePending=${this._uploadRevokePending}
        .uploadNowPending=${this._uploadNowPending}
        .uploadSchedulePending=${this._uploadSchedulePending}
        .statusLine=${this._shareStatus}
        @pg-share-retry=${this._onShareRetry}
        @pg-share-consent=${this._onShareConsent}
        @pg-share-upload-consent=${this._onUploadConsent}
        @pg-share-upload-revoke=${this._onUploadRevoke}
        @pg-share-upload-now=${this._onUploadNow}
        @pg-share-upload-schedule=${this._onUploadSchedule}
        @pg-share-category=${this._onShareCategory}
        @pg-share-build=${this._onShareBuild}
        @pg-share-download=${this._onShareDownload}
        @pg-share-copied=${this._onShareCopied}
      ></pg-share-tab>
    </div>`;
  }

  /** Mount the self-contained Training tab (D-14): the root passes only the
   *  language, the HA time zone and the offline flag and answers its two events;
   *  no training state lives here. */
  private _renderTrainingPanel(lang: Lang) {
    return html`<div
      class="content"
      role="tabpanel"
      id="panel-training"
      aria-labelledby="tab-training"
    >
      <pg-training-tab
        .hass=${this.hass}
        .lang=${lang}
        .tz=${this.hass.config.time_zone}
        .offline=${this.hass.connected !== true}
        @pg-training-toast=${this._onTrainingToast}
        @pg-training-navigate=${this._onTrainingNavigate}
        @pg-settings-toast=${this._onSettingsToast}
      ></pg-training-tab>
    </div>`;
  }

  /** The mounted pg-training-tab, for the toolbar Refresh (S59). */
  private _trainingEl(): PgTrainingTab | null {
    return this.renderRoot.querySelector("pg-training-tab") as PgTrainingTab | null;
  }

  /** A Training-tab toast: the tab sends `{ key, params? }`; the root composes
   *  the string from the key (D-14, S59). */
  private _onTrainingToast = (
    event: CustomEvent<{
      key: StringKey;
      params?: Record<string, string | number>;
    }>,
  ): void => {
    this._showToastText(t(this._lang, event.detail.key, event.detail.params));
  };

  /** A settings card's toast (S70, S71): the card sends `{ key, params? }` and
   *  the root composes the one text toast, exactly as the Training tab does.
   *  Every settings card is a child of the tab, so the one hook covers them all. */
  private _onSettingsToast = (
    event: CustomEvent<{
      key: StringKey;
      params?: Record<string, string | number>;
    }>,
  ): void => {
    this._showToastText(t(this._lang, event.detail.key, event.detail.params));
  };

  /** A navigation from a Training-tab action (S54, S57, S59, D-24, D-30, S81).
   *
   *  Only `devices-report` reaches the root: the Devices tab is selected and the
   *  report heading is focused (`_openDevicesReport`). Plan 22-08 retargeted the
   *  last in-HA action (`no_consent`) to the panel's own consent block, so no
   *  refusal navigates away from the panel any more and this handler holds no path
   *  table and no `history.pushState`. The `settings-*` targets never reach here:
   *  the Training tab handles them itself (S81). */
  private _onTrainingNavigate = (event: Event): void => {
    const target = (event as CustomEvent<string>).detail;
    if (target === "devices-report") {
      this._openDevicesReport();
    }
  };

  /** The Training tab's Open the full report (S57, S59, D-24): select the Devices
   *  tab through the same tab-switch code as a click, then re-read the report and
   *  the device list so the tab shows what the panel validation just wrote (not
   *  the copy loaded at startup), then focus the validation report heading after
   *  the update, so the heading takes focus at once and its content updates in
   *  place (the report card renders while the fresh report loads). */
  private _openDevicesReport(): void {
    this._onTab(new CustomEvent("pg-tab", { detail: "devices" }));
    void this._loadReport();
    void this._loadDevices();
    void this.updateComplete.then(() => {
      this._devicesTabEl()?.focusReportHeading();
    });
  }

  /** The mounted pg-devices-tab, for the report-heading focus after the
   *  devices-report navigation and for the toolbar Refresh's settings-card re-read
   *  (S59, S70). */
  private _devicesTabEl(): { focusReportHeading(): void; refresh(): void } | null {
    return this.renderRoot.querySelector("pg-devices-tab") as unknown as {
      focusReportHeading(): void;
      refresh(): void;
    } | null;
  }

  private _renderDevicesPanel(lang: Lang) {
    return html`<div
      class="content"
      role="tabpanel"
      id="panel-devices"
      aria-labelledby="tab-devices"
    >
      <pg-devices-tab
        .lang=${lang}
        .hass=${this.hass}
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
        .proposalPending=${this._devProposalPending}
        .proposalError=${this._devProposalError}
        .offline=${this.hass.connected !== true}
        .mergeUndo=${this._devDetail?.merge_undo ?? null}
        .backfillState=${this._bkfState}
        .backfillPending=${this._bkfPending}
        .pendingStart=${this._occPendingStart}
        .pendingRestoreId=${this._occPendingRestore}
        @pg-select=${this._onDeviceSelect}
        @pg-retry=${this._onRetryDevices}
        @pg-report-retry=${this._onRetryReport}
        @pg-check=${this._onRetryDeviceDetail}
        @pg-action=${this._onAction}
        @pg-occurrence-dismiss=${this._onOccurrenceDismiss}
        @pg-occurrence-restore=${this._onOccurrenceRestore}
        @pg-proposal-accept=${this._onProposalAccept}
        @pg-proposal-discard=${this._onProposalDiscard}
        @pg-merge-open=${this._onMergeDeviceOpen}
        @pg-merge-undo-open=${this._onMergeUndoOpen}
        @pg-rollback-open=${this._onRollbackOpen}
        @pg-device-rename-open=${this._onDeviceRenameOpen}
        @pg-backfill-open=${this._onBackfillOpen}
        @pg-backfill-cancel=${this._onBackfillCancel}
        @pg-backfill-review=${this._onBackfillReview}
        @pg-backfill-rerun=${this._onBackfillRerun}
        @pg-backfill-retry=${this._onBackfillRetry}
        @pg-backfill-remove-open=${this._onBackfillRemoveOpen}
        @pg-change=${this._onCompareChange}
        @pg-close=${this._onCloseCompare}
        @pg-reread=${this._onCompareReread}
        @pg-settings-toast=${this._onSettingsToast}
      ></pg-devices-tab>
    </div>`;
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
        .ids=${["review", "capture", "devices", "share", "training"]}
        .active=${this._tab}
        .rtl=${rtl}
        @pg-tab=${this._onTab}
      ></pg-tabs>
      <main class="body">
        ${this._renderBanners(lang)}
        ${this._renderTabPanel(lang, reviewView, twoPane)}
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
      <pg-rename-dialog
        class="device-rename"
        .lang=${lang}
        .dialogKind=${"rename"}
        .heading=${t(lang, "dev.rename.title")}
        .initialName=${this._devDetail?.device.name ?? ""}
        .pending=${this._devRenamePending}
        .errorText=${this._devRenameError}
        @pg-submit=${this._onDeviceRenameSubmit}
        @pg-cancel=${this._onDeviceRenameCancel}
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
      <pg-merge-dialog
        class="merge-device"
        .lang=${lang}
        .dialogKind=${"merge"}
        .heading=${t(lang, "mrg.dev.title", {
          name: this._devDetail?.device.name ?? t(lang, "candidate.unnamed"),
        })}
        .targetKind=${"device"}
        .replaceNote=${this._devDetail?.pending_merge != null}
        .rows=${this._devMergeRows()}
        .targetId=${this._devDetail?.device.uuid ?? ""}
        .pending=${this._devMergePending}
        .errorText=${this._devMergeError}
        @pg-submit=${this._onDevMergeSubmit}
        @pg-cancel=${this._onDevMergeCancel}
      ></pg-merge-dialog>
      <pg-merge-device-dialog
        .lang=${lang}
        .dialogKind=${"merge"}
        .heading=${t(lang, "mrg.cand.title", { name: this._detailName(lang) })}
        .targets=${this._mergeTargets}
        .preselect=${this._reviewMergePreselect}
        .pending=${this._reviewMergePending}
        .errorText=${this._reviewMergeError}
        @pg-submit=${this._onReviewMergeSubmit}
        @pg-cancel=${this._onReviewMergeCancel}
      ></pg-merge-device-dialog>
      <pg-merge-undo-dialog
        .lang=${lang}
        .dialogKind=${"mrgundo"}
        .heading=${t(lang, "mrg.undo.title", {
          name: this._devDetail?.device.name ?? t(lang, "candidate.unnamed"),
        })}
        .pending=${this._undoPending}
        .errorText=${this._undoError}
        @pg-submit=${this._onMergeUndoSubmit}
        @pg-cancel=${this._onMergeUndoCancel}
      ></pg-merge-undo-dialog>
      <pg-rollback-dialog
        .lang=${lang}
        .dialogKind=${"rbk"}
        .heading=${t(lang, "dev.rollback.title", { v: this._rbkTargetV ?? 0 })}
        .targetV=${this._rbkTargetV}
        .undoesMerge=${this._rbkUndoesMerge}
        .pending=${this._rbkPending}
        .errorText=${this._rbkError}
        @pg-submit=${this._onRollbackSubmit}
        @pg-cancel=${this._onRollbackCancel}
      ></pg-rollback-dialog>
      <pg-backfill-dialog
        .lang=${lang}
        .tz=${this.hass.config.time_zone}
        .dialogKind=${"bkf"}
        .heading=${t(lang, "bkf.dlg.title", {
          name: this._devDetail?.device.name ?? t(lang, "candidate.unnamed"),
        })}
        .state=${this._bkfState}
        .device=${this._devDetail?.device ?? null}
        .pending=${this._bkfPending !== null}
        .errorText=${this._bkfDialogError}
        @pg-submit=${this._onBackfillSubmit}
        @pg-cancel=${this._onBackfillDialogCancel}
      ></pg-backfill-dialog>
      <pg-backfill-remove-dialog
        .lang=${lang}
        .tz=${this.hass.config.time_zone}
        .dialogKind=${"bkfrm"}
        .heading=${t(lang, "bkf.rm.title", {
          name: this._devDetail?.device.name ?? t(lang, "candidate.unnamed"),
        })}
        .record=${this._bkfState?.record ??
        this._devDetail?.backfill?.record ??
        null}
        .pending=${this._bkfPending === "remove"}
        .errorText=${this._bkfDialogError}
        @pg-submit=${this._onBackfillRemoveSubmit}
        @pg-cancel=${this._onBackfillRemoveDialogCancel}
      ></pg-backfill-remove-dialog>
      <pg-dismiss-dialog
        .lang=${lang}
        .dialogKind=${"dismiss"}
        .heading=${t(lang, "dismiss.title", { name: this._detailName(lang) })}
        .pending=${this._dialogPending}
        .errorText=${this._dialogError}
        @pg-submit=${this._onDialogSubmit}
        @pg-cancel=${this._onDialogCancel}
      ></pg-dismiss-dialog>
      <pg-occurrence-dismiss-dialog
        .lang=${lang}
        .dialogKind=${"dismiss"}
        .heading=${t(lang, "occcfm.title", {
          when: this._whenText(this._occDialogDetail?.when_ms ?? null),
        })}
        .pending=${this._occDialogPending}
        .errorText=${this._occDialogError}
        @pg-submit=${this._onOccDialogSubmit}
        @pg-cancel=${this._onOccDialogCancel}
      ></pg-occurrence-dismiss-dialog>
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
        .preselect=${this._comparePreselect}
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
