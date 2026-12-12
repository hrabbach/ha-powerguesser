<!-- generated-by: gsd-doc-writer -->
# Testing

## Test framework and setup

The suite uses **pytest** (asyncio mode `auto`, per-loop fixture scope `function`)
driven by `pytest-homeassistant==2026.11.1`, the Home Assistant test harness that
provides the `hass` core, `MockConfigEntry`, `async_fire_time_changed`, recorder
mocks, and the `enable_custom_integrations` fixture. Snapshot assertions use
**syrupy** (amber `.ambr` files), and CI sharding uses **pytest-split**. All of this
is configured in `pyproject.toml` — there is no separate pytest config file, and
`pythonpath = ["."]` plus `testpaths = ["tests"]` make `pytest` from the repository
root "just work".

Setup requirements:

- **Python >= 3.14.2** (matching Home Assistant 2026.11.1's `requires-python`;
  `ci/pytest.sh` fails fast on anything older).
- `pytest-homeassistant==2026.11.1` and `pytest-split`:
  `python3 -m pip install "pytest-homeassistant==2026.11.1" pytest-split`
- The integration's manifest requirements (`numpy`, `scipy>=1.16.2,<2`) installed
  under the Home Assistant constraint file.

Note that `tests/conftest.py` imports `homeassistant.*`, so **every** test — even
the HA-free engine tests under `tests/engine/` — needs a working Home Assistant
environment to collect. The engine itself is kept HA-free by an AST guard test,
not by a separate venv.

All LLM behavior is tested from **cassettes** (redacted JSON fixtures under
`tests/fixtures/llm/`, replayed via `load_llm_cassette`/`mock_llm` in
`tests/conftest.py`). No test makes a live LLM call, and `ci/pytest.sh` hard-fails
if any `LLM_*` variable is set in the environment.

## Suites

The suite (~100 test files) is split into three directories by concern:

- **`tests/engine/`** — pure engine tests. They import only
  `custom_components/powerguesser/engine/` (the HA-free computation layer) and
  shared helpers; nothing under this tree should touch `homeassistant.*`.
  Sub-packages mirror the engine layout:
  - `detect/` — attribution, joint/online detection, replay/stream parity, tick budgets
  - `learning/` — episodes, digests, proposals, identity, refits, worker subprocess
  - `validation/` — classes, drift, linking, metrics, overlap, reports, stage validation
  - Top-level files cover the SQLite buffer, intervals, prefs model, self-check,
    settle logic, and the bootstrap rows.
- **`tests/ha/`** — real Home Assistant flows through `pytest-homeassistant`:
  config/options flows, consent, buffer writing, learning schedule/caps, device
  detection/drift/merge/proposals/sensors, validation service, diagnostics,
  repairs issues, LLM client and replay, plug sessions, options screens. Includes
  the syrupy characterization snapshot
  `tests/ha/__snapshots__/test_llm_rounds_characterization.ambr`.
- **`tests/scripts/`** — tests for the developer tooling in `scripts/`
  (`llm_spike.py`, `tune_offline.py`, `render_accuracy_table.py`) and for
  `ci/export_github.sh`. They load the scripts via `importlib` from their real
  paths rather than importing the integration.

`tests/fixtures/` holds shared data: a reference day CSV, preference variants,
learning fixtures, LLM cassettes, and trace/program generators.

### Panel tests (Phase 11)

The panel's charts, capture and devices views add these suites:

- `tests/engine/test_trace.py` — the HA-free trace reads: min/max buckets keep a
  one-sample spike, gaps become null, run alignment statistics (median/p10/p90),
  and day-chunked residual reads equal one unchunked read.
- `tests/ha/test_panel_traces.py` — `powerguesser/traces`: only a target's own
  occurrences are read (an unknown `start_ms` is dropped before any buffer read),
  aged vs partial runs, gaps, and device targets.
- `tests/ha/test_panel_compare.py` — `powerguesser/compare`: any candidate/device
  pair, the switched-vs-program "not comparable" step, and a missing side reading
  n/a (never 0).
- `tests/ha/test_panel_capture.py` — the `powerguesser/capture/*` commands: the
  closed-set refusal codes, live start/stop/cancel, the read-only preview (writes
  nothing), the `expect` re-snap guard, and delete/reassign.
- `tests/ha/test_panel_devices.py` — the `powerguesser/devices/*` commands: the
  validated-vs-split figure rules, drift "insufficient evidence", the four report
  states, and that no entity id leaks into a payload.
- `frontend/test/heatmap.test.ts`, `time.test.ts`, `window-select.test.ts`,
  `chart.test.ts`, `devices-view.test.ts` and `capture-view.test.ts` — the pure
  frontend rules: heat levels/orientation, HA-zone time helpers (run in two
  process zones), the window-selection quantise/keys, chart geometry, the device
  figure rules and the capture preview/Create outcomes.

## Frontend suites

The review panel's frontend (`frontend/`) has its own toolchain, separate from pytest:

- **Typecheck:** `npm --prefix frontend run typecheck` (`tsc --noEmit`).
- **Unit tests:** `npm --prefix frontend test` runs `node --test` over every
  `frontend/test/*.test.ts`, so a new suite needs no registration.
  - `contrast.test.ts`, `i18n.test.ts` and `version.test.ts` guard the UI-SPEC theme
    tokens, the en/de string tables and the version rule.
  - `sinks.test.ts` (D-06) fails on any unsafe HTML sink or data-driven
    `href`/`src`/`style` binding in `frontend/src`.
  - `network.test.ts` (SC4) fails on any external call in `frontend/src` or the
    committed bundle.
  - `format.test.ts` pins the display formatters against
    `tests/fixtures/panel/golden.json`, generated and re-checked by
    `tests/ha/test_panel_format_golden.py` from the real Python formatters.

The committed bundle is a build artefact; see "Panel frontend" in DEVELOPMENT.md for the
build command and the drift rule.

## Markers

Three markers matter:

- **`slow`** — registered in `pyproject.toml`; used on tests that spawn the real
  learning-worker subprocess (seconds per test). Deselect them for a fast local
  loop: `pytest -m 'not slow'`. Used in `tests/engine/learning/test_worker_subprocess.py`,
  `tests/ha/test_learning_run.py`, `tests/ha/test_learning_worker_contract.py`,
  `tests/ha/test_device_detection.py`, and `tests/scripts/test_llm_spike.py`.
- **`bootstrap_enabled`** — registered in `tests/conftest.py`; `bootstrap` is the
  only code path that schedules the recorder bootstrap, and tests opt in with
  this marker instead of paying its cost by default.
- **`evidence_enabled`** — registered in `tests/conftest.py`; opt in to the
  background evidence refresh (`LearningSupervisor._async_maybe_evidence`).
  Without it the autouse `disable_evidence_refresh` fixture monkeypatches the
  hook to a no-op, so tests that seed evidence-less candidates spawn no evidence
  stage and stay isolated. Used in `tests/ha/test_evidence_refresh.py`.

## Running tests

```bash
# Full suite (uses the committed shard timings for reporting)
pytest

# Fast local loop — skip the slow worker-subprocess tests
pytest -m 'not slow'

# One suite
pytest tests/engine

# One file or one test
pytest tests/ha/test_sensor.py
pytest tests/ha/test_sensor.py::test_remainder_clamping_and_over_attribution_attribute

# Regenerate a syrupy snapshot after an intentional output change
pytest --snapshot-update
```

`syrupy` fails the session when a snapshot belongs to a deselected test, so any
**sharded** run (CI or local experimentation with `--splits`) must pass
`--snapshot-warn-unused`. The committed `ci/.test_durations` file feeds
pytest-split's `least_duration` algorithm; the convenient wrapper is:

```bash
# One CI-equivalent shard locally (normally driven by CI_NODE_TOTAL/CI_NODE_INDEX)
sh ci/pytest.sh
```

## Writing new tests

- File naming: `test_*.py` colocated with the concern — engine logic under
  `tests/engine/<area>/`, HA-touching behavior under `tests/ha/`, script tooling
  under `tests/scripts/`.
- Async tests need no marker: `asyncio_mode = "auto"` in `pyproject.toml` handles
  `async def` tests automatically.
- Shared fixtures live in `tests/conftest.py` — `energy_manager` (sets up the
  Energy component with default preferences), `std_prefs`, `hass_config_dir`,
  `async_set_power` (sets a power entity state with the right attributes), and
  `async_setup_via_flow` (runs the real config flow). The autouse
  `disable_bootstrap_schedule` and `auto_enable_custom_integrations` fixtures
  keep tests cheap; opt into bootstrap only via `@pytest.mark.bootstrap_enabled`.
- Keep the engine boundary: anything importing `homeassistant.*` belongs in
  `tests/ha/`, and new engine imports are caught by
  `tests/engine/test_no_ha_imports.py` (AST scan of the whole engine package).
- LLM interactions must be cassette-based — extend `tests/fixtures/llm/` and the
  `load_llm_cassette`/`mock_llm` helpers; never add a live-endpoint test.

## Coverage requirements

No coverage plugin or threshold is configured — there is no `--cov`, no
`pytest-cov` dependency, and no coverage gate in CI. Correctness is enforced by
characterization snapshots and the boundary/guard tests instead.

## CI integration

CI is **GitLab** (`.gitlab-ci.yml`). Pipelines run only for merge requests,
version tags (`x.y.z` and betas `x.y.zbN`), and manual/web- or schedule-triggered runs —
plain branch pushes create no pipeline.

The `pytest` job (stage `validate`, image `python:3.14`) runs `sh ci/pytest.sh`
with **`parallel: 6`**: GitLab sets `CI_NODE_TOTAL=6` / `CI_NODE_INDEX=1..6` and
pytest-split executes that shard using the committed `ci/.test_durations`
timings and `--snapshot-warn-unused`. A single failed shard can be retried on its
own. The job has a 30-minute timeout, sized to leave headroom for a hung shard;
the per-shard timings drift as the suite grows, so rebalance them with the
`pytest-durations` job below rather than trusting an old figure.

After any large change to the suite's shape, run the manual `pytest-durations`
job (`STORE_DURATIONS=1`, 90-minute timeout): it does one full unsplit pass,
writes a fresh `ci/.test_durations` artifact (kept for one week), which you then
download and commit so the six shards stay balanced.

Four sibling validation jobs also gate merges: `hassfest` (HA integration lint),
`musl-gate` (verifies the manifest stays limited to `numpy`/`scipy` and that both
resolve for aarch64 musl), `frontend` (typechecks, runs the node:test suites and
fails on bundle drift), and `export-dry-run` (builds and leak-scans the public tree,
so a leak is caught on the branch). On a version tag these five validate jobs
(`hassfest`, `musl-gate`, `pytest`, `frontend`, `export-dry-run`) are skipped — the MR
pipeline already ran them on the same tree — so the tag pipeline is just
`release-check` (plus the inline export scan `export-github` does before it
publishes). `export-dry-run` runs on the tag only if it is pushed with
`RELEASE_VALIDATE=1`, the direct-commit case.

A sixth job, `receiver-test`, exists only in the private repository: it runs the contract suite
of the self-hosted bundle receiver (`pytest -c receiver/pytest.ini receiver/tests`, hash-pinned
install, `python:3.14`) on merge requests that change `receiver/` or the bundle schema and on
web pipelines, never on a tag.

Two more private jobs build the receiver image in CI, on the runner tagged `build`, with
Docker-in-Docker, so the image is never built on the host that runs it. `receiver-image` runs
`receiver/ci/image.sh check` on merge requests that change `receiver/`, the bundle schema or
`.gitlab-ci.yml`: a cold build of `receiver/Dockerfile`, then the image through the real
`receiver/compose.yaml` (non-root, the app port published on 127.0.0.1 only, never on all
interfaces, not on the host network, read-only root, a real bundle accepted, file modes, no
address in the logs). It never logs in to a registry and never pushes. A tag
`receiver-vX.Y.Z` runs `receiver-image-publish`, which repeats that check, reads the receiver
tags from the git remote, and pushes the image to the project's GitLab container registry as
`receiver:X.Y.Z`; it adds `receiver:latest` only when `X.Y.Z` is the highest receiver version,
so a backport tag never moves `latest` backwards (an unreadable tag list fails the job before
any push).
Receiver tags and integration tags never start each other's jobs.
