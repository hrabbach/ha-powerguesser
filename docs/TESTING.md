<!-- generated-by: gsd-doc-writer -->
# Testing

## Test framework and setup

The suite uses **pytest** (asyncio mode `auto`, per-loop fixture scope `function`)
driven by `pytest-homeassistant==2026.11.1`, the Home Assistant test harness that
provides the `hass` core, `MockConfigEntry`, `async_fire_time_changed`, recorder
mocks, and the `enable_custom_integrations` fixture. Snapshot assertions use
**syrupy** (amber `.ambr` files), CI sharding uses **pytest-split**, and CI adds
**pytest-timeout** as a stall guard. The pytest configuration lives in
`pyproject.toml` — there is no separate pytest config file, and
`pythonpath = ["."]`, `testpaths = ["tests"]` and `addopts = "-p no:respx"` make
`pytest` from the repository root "just work".

Setup requirements:

- **Python >= 3.14.2** (matching Home Assistant 2026.11.1's `requires-python`;
  `ci/pytest.sh` fails fast on anything older).
- `pytest-homeassistant==2026.11.1` and `pytest-split`:
  `python3 -m pip install "pytest-homeassistant==2026.11.1" pytest-split`
  (CI additionally pins `pytest-split==0.11.0` and `pytest-timeout==2.4.0`).
- The integration's manifest requirements (`numpy`, `scipy>=1.16.2,<2`) installed
  under the Home Assistant constraint file.

Note that `tests/conftest.py` imports `homeassistant.*`, so **every** test — even
the HA-free engine tests under `tests/engine/` — needs a working Home Assistant
environment to collect. The engine itself is kept HA-free by an AST guard test,
not by a separate venv.

All LLM behavior is tested from **cassettes** (redacted JSON fixtures under
`tests/fixtures/llm/`, replayed via `load_llm_cassette`/`mock_llm` in
`tests/conftest.py`). No test makes a live LLM call, and `ci/pytest.sh` hard-fails
if any `LLM_*` variable is set in the environment. Outbound HTTP in tests goes only
through `aioclient_mock`.

## Suites

The suite (about 190 test files) is split into three directories by concern:

- **`tests/engine/`** — pure engine tests. They import only
  `custom_components/powerguesser/engine/` (the HA-free computation layer) and
  shared helpers; nothing under this tree should touch `homeassistant.*`.
  Sub-packages mirror the engine layout:
  - `detect/` — attribution, joint/online detection, program matching, replay/stream
    parity, tick budgets, an attribution characterization snapshot
  - `learning/` — episodes, digests, prompts, proposals, identity, refits, evidence,
    tombstones, stage runners, golden snapshots and the worker subprocess
  - `validation/` — classes, drift, linking, metrics, overlap, reports, stage validation
  - `capture/` — plug-capture windows, snapping, previews, verdicts, exclusion,
    similar/earlier-run search and the replay check
  - `export/` — the share bundle builder, schema, staging, windowing and leak checks
  - Top-level files cover the SQLite buffer, back-fill, compute, coverage, hierarchy,
    intervals, LLM wire format, phases, prefs model, reader, self-check, settle logic,
    traces, the bootstrap rows and the no-HA-imports guard.
- **`tests/ha/`** — real Home Assistant flows through `pytest-homeassistant`:
  the config flow, the Configure pointer screen, consent, buffer writing and maintenance, learning schedule,
  caps and gates, device detection/drift/merge/proposals/sensors/lifecycle,
  validation service, diagnostics, repairs issues, LLM client and replay, plug
  capture, back-fill, the Share (upload) feature, dismissals, the review flow, the
  panel's WebSocket API and the stored-data upgrade fixtures. Includes the syrupy
  characterization snapshot `tests/ha/__snapshots__/test_llm_rounds_characterization.ambr`.
- **`tests/scripts/`** — tests for the developer tooling in `scripts/`
  (`llm_spike.py`, `tune_offline.py`, `render_accuracy_table.py`) and for the
  release, privacy-document and export wiring (`test_release_ci.py`,
  `test_release_artifacts.py`, `test_privacy_docs.py`, `test_export_github.py`).
  They load the scripts via `importlib` from their real paths rather than importing
  the integration. Checks that depend on files not shipped in the public tree
  (for example the GitLab CI file or the export script) skip cleanly there.

`tests/fixtures/` holds shared data: a reference day CSV, preference variants,
the consent-text lock, learning fixtures (`synth.py`, `fake_llm.py`), LLM cassettes
(`client.json`, `litellm.json`, `probe.json`), trace/program generators, the fixed
format fixture of the panel's formatters (`panel/golden.json`), and `upgrade/<tag>/` stored-data fixtures
written by earlier released versions (see `tests/fixtures/upgrade/README.md` for how
they are regenerated).

### Guard tests worth knowing

- `tests/engine/test_no_ha_imports.py` — AST scan of the engine package; fails on any
  `homeassistant` import or any import of the integration package.
- `tests/ha/test_network_call_sites.py` — AST scan that allows only the LLM client and
  the consent-gated upload module to reference an aiohttp client session.
- `tests/ha/test_consent_text_lock.py` — pins the consent text against
  `tests/fixtures/consent_text_lock.json`.
- `tests/ha/test_upgrade_fixtures.py` — loads data written by earlier releases and
  proves candidates, devices, energy totals and captures survive.
- `tests/ha/test_panel_parity.py` — the panel's review and proposal commands write
  exactly the pinned stored result on the same seeded store.

### Panel tests (Python side)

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
- `tests/ha/test_panel_api.py` and `test_panel_registration.py` — the command surface
  and the panel registration.

## Frontend suites

The review panel's frontend (`frontend/`) has its own toolchain, separate from pytest:

- **Typecheck:** `npm --prefix frontend run typecheck` (`tsc --noEmit`).
- **Unit tests:** `npm --prefix frontend test` runs `node --test "test/**/*.test.ts"`,
  so a new suite needs no registration. Install first with `npm --prefix frontend ci`.
  - Pure view rules: `heatmap`, `time` (HA-zone helpers, run in two process zones),
    `window-select`, `chart`, `devices-view`, `capture-view`, `backfill-view`,
    `share-view` and `ui-state`.
  - `contrast.test.ts`, `i18n.test.ts`, `version.test.ts` and `styles.test.ts` guard
    the theme tokens, the en/de string tables, the version rule and key CSS
    invariants.
  - `api.test.ts` covers the typed API error mapping and mutation wrappers;
    `components.test.ts`, `panel.test.ts` and `audit.test.ts` pin source-level
    invariants of the Lit components that cannot be imported under `node --test`.
  - `sinks.test.ts` fails on any unsafe HTML sink or data-driven `href`/`src`/`style`
    binding in `frontend/src`.
  - `network.test.ts` fails on any external call in `frontend/src` or the committed
    bundle.
  - `format.test.ts` pins the display formatters against
    `tests/fixtures/panel/golden.json`, a fixed fixture: no Python formatter
    generates or re-checks it any more.

The committed bundle is a build artefact; see "Panel frontend" in DEVELOPMENT.md for the
build command and the drift rule.

## Markers

Three markers matter:

- **`slow`** — registered in `pyproject.toml`; used on tests that spawn the real
  learning-worker subprocess or otherwise take seconds each. Deselect them for a
  fast local loop: `pytest -m 'not slow'`. It is used across `tests/engine/`,
  `tests/ha/` and `tests/scripts/`; find the current set with
  `grep -rl "mark.slow" tests`.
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
# Full suite (about 35 minutes unsharded)
pytest

# Fast local loop — skip the slow tests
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

`ci/pytest.sh` installs its dependencies, then runs pytest with a 600-second
per-test timeout (`--timeout=600`), which turns a hung test into a named failure
with a traceback instead of a silent stalled job. Without `CI_NODE_TOTAL` it runs
everything as a single shard. It also writes the timings it measured to
`ci/.test_durations.part.<group>` (git-ignored build output) instead of to
`ci/.test_durations`; `python3 ci/merge_durations.py --parts 'ci/.test_durations.part.*'`
merges such parts into one file, which is how the `pytest-durations` job below
produces the committed one.

Frontend commands are listed under "Frontend suites" above.

## Writing new tests

- File naming: `test_*.py` colocated with the concern — engine logic under
  `tests/engine/<area>/`, HA-touching behavior under `tests/ha/`, script tooling
  under `tests/scripts/`. Frontend suites are `frontend/test/<name>.test.ts`.
- Async tests need no marker: `asyncio_mode = "auto"` in `pyproject.toml` handles
  `async def` tests automatically.
- Shared fixtures and helpers live in `tests/conftest.py` — `energy_manager` (sets up
  the Energy component with default preferences), `std_prefs`, `hass_config_dir`,
  `async_set_power` (sets a power entity state with the right attributes),
  `async_setup_via_flow` (runs the real config flow), `async_fill_synth_buffer`
  (fills the SQLite buffer from `tests/fixtures/learning/synth.py`),
  `inprocess_worker` (runs learning-worker stages in-process through the same output
  contract as the real subprocess), and the seeding helpers `async_seed_llm`,
  `async_seed_consent`, `seed_candidates` and `seed_validation_report`. The autouse
  `disable_bootstrap_schedule`, `disable_evidence_refresh` and
  `auto_enable_custom_integrations` fixtures keep tests cheap; opt into bootstrap or
  evidence refresh only via `@pytest.mark.bootstrap_enabled` /
  `@pytest.mark.evidence_enabled`.
- Keep the engine boundary: anything importing `homeassistant.*` belongs in
  `tests/ha/`, and new engine imports are caught by
  `tests/engine/test_no_ha_imports.py`.
- LLM interactions must be cassette-based — extend `tests/fixtures/llm/` and the
  `load_llm_cassette`/`mock_llm` helpers (or the `proposal_responder` helper); never
  add a live-endpoint test.
- Prefer pure view-rule modules in `frontend/src/lib/` for new panel logic so it can be
  tested with `node --test` without a DOM.

## Coverage requirements

No coverage plugin or threshold is configured — there is no `--cov`, no
`pytest-cov` dependency, and no coverage gate in CI. Correctness is enforced by
characterization snapshots and the boundary/guard tests instead.

## CI integration

CI is **GitLab** (`.gitlab-ci.yml`). Pipelines run only for merge requests,
version tags (`x.y.z` and betas `x.y.zbN`), and manual/web- or schedule-triggered runs —
plain branch pushes create no pipeline.

Merge-request pipelines run only the jobs whose inputs the MR changes: a job runs when a
file it or a test it runs reads changes, and a change to the CI configuration runs every
job. The always-run `changes-summary` job (stage `validate`, on merge-request and web
pipelines) prints each changed path with the jobs it selects and fails, naming the path,
when a path matches no known area. `changes-summary` and every scoped job share one list
of path areas, and `tests/scripts/test_release_ci.py` pins that each job's merge-request
changes list matches it; the advisory `code-review` job keeps its own path list and is not
part of the printed selection. A docs-only merge request runs `pytest-docs` — the tests
that read docs, README, CONTRIBUTING, NOTICE, LICENSE, `.github` or frontend files,
through `sh ci/pytest.sh <paths>` on one AWS runner (`tags: [aws, x86-64]`) — and
`export-dry-run` instead of the six shards. Tag, web, schedule and `RELEASE_VALIDATE=1`
pipelines are not scoped.

The `pytest` job (stage `validate`, image `python:3.14`) runs `sh ci/pytest.sh`
with **`parallel: 6`**: GitLab sets `CI_NODE_TOTAL=6` / `CI_NODE_INDEX=1..6` and
pytest-split executes that shard using the committed `ci/.test_durations`
timings and `--snapshot-warn-unused`. It is pinned to the AWS runners
(`tags: [aws, x86-64]`), so all six shards run on the same kind of fast host and
the recorded durations balance them. A single failed shard can be retried on its
own. The job has a 30-minute timeout, sized to leave headroom for a hung shard;
the per-shard timings drift as the suite grows, so rebalance them with the
`pytest-durations` job below rather than trusting an old figure.

After any large change to the suite's shape, run the manual `pytest-durations`
job: it merges the six `ci/.test_durations.part.<shard>` artifacts the `pytest`
shards uploaded into a fresh `ci/.test_durations` (kept for one week), which you
then download and commit so the six shards stay balanced. Each shard measures
only the tests it ran, and it finishes in 12-17 minutes on the AWS runner — the
older design, one unsplit pass of the whole suite on a docker host, needed about
2-3 hours there and wrote nothing when the 90-minute cap killed it. The merge is
a stdlib script, so the job has a 10-minute timeout and stays on the persistent
docker hosts (`tags: [docker]`); the durations only set the relative balance, so
timings from another kind of host are fine as long as all six shards run on the
same kind of instance. A merge request that changes any of this writes to
`ci/.test_durations.part.*` locally too — those files are git-ignored and are
never committed.

Sibling validation jobs also gate merges: `hassfest` (HA integration lint),
`musl-gate` (verifies the manifest stays limited to `numpy`/`scipy` and that both
resolve for aarch64 musl), `frontend` (typechecks, runs the node:test suites and
fails on bundle drift), and `export-dry-run` (builds and leak-scans the public tree,
so a leak is caught on the branch). On a version tag these five validate jobs
(`hassfest`, `musl-gate`, `pytest`, `frontend`, `export-dry-run`) are skipped — each
validate job already ran on the merge requests whose changes touched its inputs, and the
release MR (which bumps `manifest.json`) ran pytest and export-dry-run, which the release
gate checks — so the tag pipeline is just `release-check` and the publish step. The
validate jobs run on a tag only if it is pushed with `RELEASE_VALIDATE=1`, the
direct-commit case.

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

On the public GitHub mirror, `.github/workflows/validate.yml` runs `hacs/action` and
`hassfest` (pushes to `main`, pull requests, a nightly schedule and manual dispatch);
it does not run the pytest suite. See "CI pipeline" in DEVELOPMENT.md for the full job
table.
