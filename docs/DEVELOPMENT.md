<!-- generated-by: gsd-doc-writer -->
# Development

How to set up a working development environment, run the tests, and land a change.
PowerGuesser is a pure-Python Home Assistant custom integration. The Python code needs no
compile or install step; the one build step in the project is the review panel's frontend
bundle, compiled from `frontend/` with esbuild and committed to the repository (see
"Panel frontend" below). Everything else is the test suite plus a set of CI gate scripts.

## Repository layout

```
custom_components/powerguesser/   The integration (the only runtime artifact)
  ├─ *.py                         Home Assistant layer: config_flow, hub, sensor, devices,
  │                               learning, validation, backfill, capture, share, share_upload,
  │                               llm_client, panel_api, ...
  ├─ engine/                      HA-free computation package (never imports
  │   │                           homeassistant; also runs in the worker process)
  │   ├─ detect/                  Online detector (residual attribution)
  │   ├─ learning/                Learning pipeline stages + worker.py
  │   ├─ validation/              Holdout validation, drift, metrics, reports
  │   ├─ capture/                 Plug-capture windows, preview and replay checks
  │   └─ export/                  Profile bundle builder and schema
  ├─ panel/                       Committed review-panel bundle (powerguesser-panel.js),
  │                               built from frontend/ by `npm run build`
  ├─ manifest.json                Integration metadata; requirements: numpy, scipy
  ├─ strings.json + translations/ UI text
  └─ brand/                       Icons (checked by the release gate)
frontend/                         Review-panel frontend: Lit + TypeScript source (src/),
                                  node:test suites (test/), the esbuild build script, the
                                  dev harness (dev/) and the pinned lockfile. The built
                                  bundle under custom_components/powerguesser/panel/ is
                                  what Home Assistant loads
tests/
  ├─ conftest.py                  Shared fixtures and helpers (see "Test helpers")
  ├─ engine/                      Engine tests — plain pytest, no hass fixture
  ├─ ha/                          Integration tests — pytest-homeassistant hass fixture
  ├─ scripts/                     Tests for the dev scripts in scripts/ and the release gates
  └─ fixtures/                    Synthetic data, Energy prefs variants, LLM cassettes
scripts/                          Dev-only tools (never imported by the integration):
                                  llm_spike.py, tune_offline.py, render_accuracy_table.py
ci/                               CI shell scripts, the durations merge script
                                  + .test_durations (shard timings)
.githooks/                        Version-controlled git hooks (pre-commit)
.github/workflows/                Workflows for the public GitHub mirror
docs/                             Documentation, release notes (releases/), validation report
pyproject.toml                    pytest configuration only (not a build file)
hacs.json                         Marketplace/HACS metadata (min HA 2026.11.0)
```

The public GitHub repository carries an allowlisted subset of this tree: it omits
`.gitlab-ci.yml`, `.githooks/`, the maintainer-only CI scripts (`ci/export_github.sh`,
`ci/privacy_gate.sh`, `ci/leak_scan.py`, `ci/leak_check_local.py`, `ci/merge_durations.py`)
and the maintainer's release runbook. Commands
below that need those files are marked "maintainer repository".

The hard architectural boundary is `engine/`: it must stay free of `homeassistant`
imports so it can run in a separate low-priority worker process and be tested without a
running Home Assistant. See [ARCHITECTURE.md](ARCHITECTURE.md) for the full picture.

## Local setup

Prerequisites:

- **Python >= 3.14.2** (Home Assistant 2026.11.1's `requires-python`; `ci/pytest.sh`
  refuses anything older).
- **Linux or WSL** for the test runner. `pytest-homeassistant` needs Python 3.14 and the
  shell-based CI gates assume a POSIX environment; native Windows is not supported for
  running the suite.
- **Node 24 or newer** only if you touch the panel frontend (CI uses `node:26-slim`).
- **Docker** (optional) for running the CI gate scripts locally exactly as CI does.

1. Clone the repository and create a venv with the HA test package (exact pin — it tracks
   HA core releases):

   ```bash
   uv venv ~/.venvs/powerguesser --python 3.14
   ~/.venvs/powerguesser/bin/python -m pip install pytest-homeassistant==2026.11.1 freezegun
   ```

2. Install the integration's runtime requirements (`numpy`, `scipy>=1.16.2,<2` from
   `manifest.json`) under Home Assistant's own constraint file, mirroring what CI does:

   ```bash
   CONSTRAINT_FILE=$(~/.venvs/powerguesser/bin/python -c \
     "import homeassistant.requirements as hr; print(hr.pip_kwargs()['constraints'])")
   ~/.venvs/powerguesser/bin/python -m pip install --constraint "$CONSTRAINT_FILE" \
     numpy "scipy>=1.16.2,<2"
   ```

3. Maintainer repository: enable the version-controlled git hooks (see "Branch conventions"):

   ```bash
   git config core.hooksPath .githooks
   ```

4. Sanity check — run the fast half of the suite:

   ```bash
   ~/.venvs/powerguesser/bin/pytest -q -m 'not slow'
   ```

No environment variables are needed for development, and **no LLM endpoint is required**:
every LLM HTTP call in the test suite is mocked. In fact `ci/pytest.sh` fails immediately
if `LLM_BASE_URL`, `LLM_API_KEY`, or `LLM_MODEL` are set — unset them before running the
CI script locally.

**Line endings:** `.gitattributes` forces LF for `*.sh`. If your Windows checkout uses
`core.autocrlf`, strip carriage returns before running the CI shell scripts (the local
proof commands below do this with `sed 's/\r$//'`).

### Panel frontend

The review panel is a Lit + TypeScript app under `frontend/`. Install from the committed
lockfile and run the scripts:

```bash
npm --prefix frontend ci          # installs exactly the pinned versions
npm --prefix frontend run typecheck
npm --prefix frontend test        # node:test over every frontend/test/*.test.ts
npm --prefix frontend run build   # rebuild custom_components/powerguesser/panel/powerguesser-panel.js
```

`npm ci` is the only install command — never `npm install` — so the exact versions pinned in
`frontend/package-lock.json` are what CI builds. The built bundle is a **committed** artefact:
every change to a file under `frontend/src/` must be committed together with the rebuilt
bundle, and the `frontend` CI job fails when the committed bundle does not match what the
source builds. See [PANEL.md](PANEL.md) for what the panel does.

### Panel dev harness (`frontend/dev/`)

The panel's visual and end-to-end checks run against `frontend/dev/`, never against a
production install:

- **Mock-`hass` page** (`frontend/dev/index.html`, `main.ts`, `fixtures.ts`, `serve.mjs`): serves
  the real panel with a fake `hass` whose `callWS` answers per-scenario fixtures (theme, language,
  width, time zone, delay). Start it with `node frontend/dev/serve.mjs` and open
  `http://127.0.0.1:8321`. A surface is added by editing the `surfaces` registry in `fixtures.ts`.
- **Automated audit** (`frontend/dev/audit.mjs`, `audit.ts`): `node frontend/dev/audit.mjs
  <surface>` drives the `gsd-browser` CLI over every theme × language × width combination and
  fails on horizontal overflow, a touch target under 44 px, a contrast failure, clipped text, or
  a failed row check (chart contrast, heatmap integrity, phone layout, flashes, XSS).
- **Dev HA container** (`frontend/dev/ha/`): a **throwaway** Home Assistant
  (`ghcr.io/home-assistant/home-assistant`) on `http://127.0.0.1:8124` with its own git-ignored
  config (`frontend/dev/ha/config/`) and a seeded 40-day buffer, for the end-to-end checks.
  `node frontend/dev/ha/e2e.mjs up | check | stale | down` onboards a throwaway admin, seeds, and
  asserts over the websocket; `stale` checks that a panel tab left open across a restart onto a
  second bundle hash shows the reload banner; `seed.py --report none|refused|not_passed|passed`
  rewrites only the report store.

**Safety rule:** the dev container must never be pointed at a real installation. `e2e.mjs`
refuses every base URL except `http://127.0.0.1:8124` and only ever manages the container it
named (`pg-dev-ha`). The generated config (which holds a throwaway admin token) stays in the
git-ignored `frontend/dev/ha/config/` and is removed by `down`.

## Upload endpoint override (`share_endpoint`)

The optional profile upload posts to one fixed collection endpoint,
`DEFAULT_UPLOAD_ENDPOINT` in `const.py`. A developer can point it at another server, for
example a local collection server that accepts the bundle schema in
[bundle-schema-v1.json](bundle-schema-v1.json) behind a TLS proxy, with the config entry option
`share_endpoint`:

- The value must be an **https** URL with a host and **no userinfo, query or fragment**. Anything else
  fails closed: `resolve_endpoint` (in `share_upload.py`) returns `None` and no request is ever made.
- There is **no field in the panel** for it. Set it in the entry's options directly: with
  `hass.config_entries.async_update_entry(entry, options={**entry.options, "share_endpoint": url})`
  from a script, or in `.storage/core.config_entries` while Home Assistant is stopped.
- The consent is bound to the endpoint **origin** (scheme, host and port). A change of the origin pauses
  an active upload consent with the renewal reason `endpoint`, and the Share tab asks for consent again,
  naming the new host. Nothing is sent to the new server before then.
- Diagnostics redact the option, and any collection origin other than the default.

See [PRIVACY.md](PRIVACY.md) for what the upload sends and the consent model.

## Running tests

pytest is configured in `pyproject.toml` (`asyncio_mode = "auto"`, `testpaths = ["tests"]`,
`pythonpath = ["."]`, `addopts = "-p no:respx"`).

| Command | What it runs |
| --- | --- |
| `pytest -q` | Full suite (~35 min unsharded; CI shards it 6 ways) |
| `pytest -q -m 'not slow'` | Fast local loop — deselects the `slow` marker (tests that spawn the real worker subprocess, seconds each) |
| `pytest tests/engine -q` | Engine-only tests — plain pytest, no `hass` fixture needed |
| `pytest tests/ha/test_setup.py -q` | A single test file |
| `sh ci/pytest.sh` | The CI entry point (installs deps, then runs pytest; unsharded when `CI_NODE_TOTAL` is unset) |

Test layout conventions:

- **`tests/engine/`** mirrors `engine/` and never touches Home Assistant.
  `tests/engine/test_no_ha_imports.py` AST-scans the engine package and fails on any
  `homeassistant` import or any import of the integration package — keep it green.
- **`tests/ha/`** uses the `hass` fixture from `pytest-homeassistant` for config-flow,
  sensor, learning, capture, back-fill, share and validation behaviour. Snapshot tests use
  syrupy (`tests/ha/__snapshots__/*.ambr`).
- **`tests/scripts/`** covers the dev tools in `scripts/` and the release and export gates.
- **LLM traffic is always mocked.** Use `mock_llm(aioclient_mock, base_url, responder)`
  with canned responses from `tests/fixtures/llm/*.json` (`load_llm_cassette`), or the
  `proposal_responder` helper that answers with a valid device proposal for whatever
  clusters the request contains.
- The `slow` marker is declared in `pyproject.toml`; CI runs slow tests too (in the
  shards), so only deselect them locally.

Test helpers in `tests/conftest.py` worth knowing before writing a new test:

- `energy_manager` / `std_prefs` — set up the Energy component with a standard
  grid + solar + battery + one metered device preference set.
- `async_setup_via_flow(hass)` — run the config flow and return the loaded `ConfigEntry`.
- `async_fill_synth_buffer(hass, entry, spec)` — fill the SQLite buffer with synthetic
  days of data from `tests/fixtures/learning/synth.py` (`SynthSpec`).
- `inprocess_worker` — run learning worker stages in-process (through the same output
  contract as the real subprocess) so most tests never spawn a process.
- `async_seed_llm` / `async_seed_consent` / `seed_candidates` / `seed_validation_report` —
  seed the LLM config, consent record, and the learning/validation stores.

See [TESTING.md](TESTING.md) for more on the suite.

## Build and check commands

Most of the project has no compile step; the review panel's frontend bundle is the one
build (`npm --prefix frontend run build`, see "Panel frontend" above). The commands below
are the project's "build": the gates CI runs, all of which can be run locally.

| Command | Description |
| --- | --- |
| `pytest -q` (venv) | Full test suite |
| `npm --prefix frontend run typecheck && npm --prefix frontend test` | Frontend typecheck and the node:test suites (`frontend/test/*.test.ts`) |
| `sh ci/musl_gate.sh` | Dependency gate: manifest requirements limited to numpy/scipy, real amd64 install under HA constraints, and an `aarch64-unknown-linux-musl` dry-run resolve (HAOS has no compiler, so only pure wheels are allowed) |
| `sh ci/export_github.sh dry-run <dir>` | Maintainer repository. Build the public tree from the export allowlist (which includes all of `frontend/`), leak-scan it for tokens, private hostnames, personal home paths, a missing/empty or non-clean panel bundle and any `.map` file, and print the file list |
| `sh ci/release_check.sh <tag>` | Release gate: tag == `manifest.version`, `hacs.json`, brand icons, README accuracy markers, README What-is-new heading for the tag's minor version, release notes exist |
| `python3 -I -S scripts/render_accuracy_table.py --check` | Fail if the README accuracy block drifted from `docs/validation/accuracy-report.json` (`--write` regenerates it) |
| `python3 scripts/tune_offline.py <subcommand>` | Offline tuning harness — opens a copy of a real buffer read-only and prints measurements; dev-only, assigns no engine constants |
| `python3 scripts/llm_spike.py <subcommand>` | Probe an OpenAI-compatible endpoint (`probe`, `payload`, `truncation`, `preview-body`) without Home Assistant; dev-only |

Local proof of the two Docker-based CI gates (from Git Bash or WSL; strips CR line
endings from a Windows checkout):

```bash
# musl gate, in the real HA container image
MSYS_NO_PATHCONV=1 docker run --rm -v "$(pwd -W):/repo" -w /repo \
  --entrypoint sh ghcr.io/home-assistant/home-assistant:2026.12.2 ci/musl_gate.sh

# CI pytest job, in the same image CI uses
MSYS_NO_PATHCONV=1 docker run --rm -v "$(pwd -W):/repo" -w /repo \
  python:3.14 sh -c "sed 's/\r$//' ci/pytest.sh > /tmp/pytest.sh && sh /tmp/pytest.sh"
```

## Code style and conventions

- **Home Assistant conventions are the baseline**: fully async, no blocking I/O in the
  event loop (file/SQLite work goes through the executor), config flow only (no YAML
  configuration), UI text in `strings.json` + `translations/`.
- **Type annotations and docstrings throughout** — every module and helper carries both;
  match the surrounding file when editing.
- **The engine stays HA-free.** No `homeassistant` imports, no imports of the
  integration package, relative-import levels kept inside the package. Enforced by
  `tests/engine/test_no_ha_imports.py`.
- **Runtime dependencies are frozen to numpy + scipy.** HAOS containers have no C
  compiler and no musllinux wheels exist for scikit-learn/onnxruntime/etc., so a new
  runtime dependency would break installs. Enforced by `ci/musl_gate.sh`. Dev-only
  tooling (scripts/, tests/) may use more, but never under `custom_components/`.
- **No network in tests.** LLM calls go through `aioclient_mock` and recorded cassettes;
  CI runs with no LLM variables set and fails if any are present.
- **Tests use invented entity IDs.** A new invented ID goes on
  `ci/invented_entity_ids.txt`, and `python ci/leak_scan.py --list-unlisted` prints the
  candidates locally. That list is not part of the public repository (maintainer
  repository), so a maintainer adds the line when a contribution brings a new invented ID.
  The shape leak scan (`ci/leak_scan.py`) reads the list together with the database-file,
  store-content and raw-sample shape classes.
- **Lint/format:** no linter or formatter config is committed and CI has no lint job.
  Ruff and mypy are used locally (unpinned; `.ruff_cache/` is gitignored) with Home
  Assistant's own style as the reference. The merge-request code review (see below) is
  the de facto style gate.

## Branch conventions

- **`main` is the base branch.** All work lands on it through merge requests.
- **Direct code commits to `main` are blocked by a pre-commit hook**
  (`.githooks/pre-commit`, enabled with `git config core.hooksPath .githooks`). Allowed
  directly on `main`: documentation-only changes — anything under `docs/`, a top-level
  `README`/`LICENSE`/`NOTICE`, and any `*.md` file. Merge commits are always allowed.
  One-time override: `ALLOW_MAIN_COMMIT=1 git commit ...` (or `git commit --no-verify`).
- **No branch naming convention is documented.** Name branches however you like; the MR
  targets `main`.
- Plain branch pushes — including direct commits to `main` — create **no CI pipeline**.
  CI runs on merge requests, version tags, and manual/web/scheduled runs, so land work
  through an MR to get a pipeline.

### The local leak check (maintainer repository)

The pre-commit hook has a second purpose. On **every** branch, before the base-branch
rule above, it runs `ci/leak_check_local.py` over what the commit adds, so a real entity
id, a household name, a copied sample run, store content or a database file cannot enter
history unnoticed. CI sees shapes only, and `.planning/` commits never reach a pipeline,
so this local check is where the real data is compared.

- **The data path** is the git setting `powerguesser.dataDir` of this clone, set once
  with `git config powerguesser.dataDir <path>`. The check copies `buffer.sqlite` (with
  `-wal` and `-shm`) out of that directory, reads the copy and deletes it; the directory
  itself is never written. An unset, missing or empty data path fails the commit — this
  is deliberate (D-15). Output is the class and the path only, never the matched text.
- **Names are read at run time** from the stores (under `name`, `label`, `title` and
  `new_device_name`) and are never written into the repository. The optional
  `<data-dir>-notes/names.txt` adds names the stores do not hold (persons, rooms); without
  it a run says it covers store names only.
- **The word list `ci/generic_words.txt`** switches the name check on. While it is not
  committed, every run says that names are not checked yet and the commit goes on;
  committing the list (the owner's decision, plan 25-06) turns the check on, with no
  other change. A whole name is exempt when all its words are on the list, and a single
  word when it is on it. The list is read from git's index, so an unstaged edit exempts
  nothing.
- **One-time skip:** `LEAK_CHECK_SKIP=1 git commit ...` prints that the check was skipped
  and lets the commit through.
- **What it does not see:** samples that were converted or summed, because it finds exact
  copies only (12 or more numbers in a row, matched in groups of 8 against a channel);
  and single words under four letters, which count only as part of a whole name or when
  they stand in `names.txt`.

Before a release the same check runs over the whole tracked tree and the dry-run export:
`python ci/leak_check_local.py --all --tree <export>` (step 1d of the release gate).
`python ci/leak_check_local.py --commits <range>` judges every commit of a range, so a
branch can be checked before it is pushed.

## Merge request process

1. Push a branch and open a merge request targeting `main`.
2. The MR pipeline runs automatically (see "CI pipeline" below). The project merge rule
   is **"Pipelines must succeed"** — a green pipeline is required to merge.
3. An **advisory AI code review** job also runs on MRs that touch code paths
   (`custom_components/`, `tests/`, `scripts/`, `ci/`, `frontend/`, `.githooks/`, CI config,
   `pyproject.toml`, `hacs.json`). It posts review comments on the MR; it is
   `allow_failure: true` and never blocks a merge. For docs-only MRs it is available as a
   manual job.
4. Address review feedback, keep the pipeline green, and merge. Squash merges work, but
   note the pre-commit hook: `git merge --squash` writes no `MERGE_HEAD`, so committing
   the squashed result locally on `main` needs the override above.

Development happens on the project's GitLab. The public GitHub repository
(`hrabbach/ha-powerguesser`) is a **read-only export mirror**: on each version tag, CI
publishes the allowlisted public tree there (see `ci/export_github.sh`). File issues on
GitHub; expect code review and merges on GitLab. See
[CONTRIBUTING.md](../CONTRIBUTING.md) for the contributor-facing summary.

## CI pipeline

CI is GitLab (`.gitlab-ci.yml`), with two small GitHub Actions workflows on the public
mirror. Pipelines run for merge requests, version tags (`x.y.z`) and betas (`x.y.zbN`),
and web/scheduled triggers — nothing else. Merge-request pipelines run only the jobs
whose inputs the MR changes (a job runs when a file it or a test it runs reads changes;
a change to the CI configuration runs every job), reported by the always-run
`changes-summary` job. All jobs are interruptible except the two release jobs, so a newer
pipeline on the same ref auto-cancels a superseded one. The heavy validate jobs
(`hassfest`, `musl-gate`, `pytest`, `frontend`, `export-dry-run`) are skipped on a version
tag (a beta included), where only `release-check` and `export-github` run.

Stages: `review` → `validate` → `release`.

| Job | Stage | What it does |
| --- | --- | --- |
| `code-review` | review | MR-only, advisory (`allow_failure: true`). Runs a pinned, checksum-verified LLM review tool over the MR diff and posts the comments back. Credentials come from masked CI variables; every failure path is loud and posts nothing. |
| `changes-summary` | validate | Merge requests and web pipelines; always runs on merge requests. Prints each changed path with the jobs it selects and fails closed on an unknown path or an unreadable diff. It also runs the shape leak scan, so a merge request that changes only `.planning/` (which selects no other job) is still scanned. |
| `hassfest` | validate | Official `ghcr.io/home-assistant/hassfest` image (pinned to `2026.12.2`) — Home Assistant's integration validator. |
| `musl-gate` | validate | `ci/musl_gate.sh` inside the pinned HA `2026.12.2` container image: manifest requirements limited to numpy/scipy, real amd64 install under HA's constraint file, aarch64-musl dry-run resolve. |
| `pytest` | validate | `python:3.14` image, `parallel: 6` shards via pytest-split (`ci/pytest.sh`), 30 min job timeout per shard and a 600 s per-test timeout (pytest-timeout). Pinned to the AWS runners (`tags: [aws, x86-64]`), so all six shards run on one kind of host and `ci/.test_durations` balances them. Shard balance comes from the committed `ci/.test_durations`; each shard also uploads the timings it measured as `ci/.test_durations.part.<shard>` (kept 1 day), which the merge job below turns into that file. |
| `pytest-docs` | validate | Merge requests only: runs the doc-reading test files in one unsplit pass on one AWS runner (`tags: [aws, x86-64]`, `sh ci/pytest.sh $PYTEST_DOC_TESTS`) when docs, README/CONTRIBUTING/NOTICE/LICENSE, `.github` or frontend files change. |
| `pytest-durations` | validate | Manual job (`allow_failure: true`, 10 min timeout) that merges the six `ci/.test_durations.part.*` artifacts of the `pytest` shards into a fresh `ci/.test_durations` with `ci/merge_durations.py`, and uploads it for one week. Stays on the persistent docker hosts (`tags: [docker]`); it runs no tests, so the host only has to run a stdlib script. Run it once the branch's shards are done, then download and commit the file. |
| `frontend` | validate | `node:26-slim`: `npm ci`, `npm run typecheck`, `npm test`; rebuilds the panel bundle and fails on any drift from the committed bundle (`git diff --exit-code` / untracked-file check) or a token-pattern hit in the bundle. |
| `export-dry-run` | validate | `ci/export_github.sh dry-run` — builds and leak-scans the public tree (tokens, private hostnames, personal home paths, the panel bundle and any `.map` file, plus the shape classes database files, PowerGuesser store contents, long runs of raw samples and unlisted entity IDs) on merge requests that change an exported file, and on web and scheduled pipelines, so a leak is caught on the branch, not at release time. |
| `release-check` | validate | Tag pipelines only (`interruptible: false`). `ci/release_check.sh "$CI_COMMIT_TAG"` followed by `ci/privacy_gate.sh` (refuses a release while a privacy-document controller fact is still a placeholder). |
| `export-github` | release | Tag pipelines only (`interruptible: false`), after `release-check` (and, in a forced run, the other validate jobs). `ci/export_github.sh publish` pushes the public tree and tag to the GitHub mirror. |

`hassfest`, `musl-gate`, `pytest`, `frontend` and `export-dry-run` are **skipped on version
tags** (see Releasing below): each validate job already ran on the merge requests whose
changes touched its inputs, and the release MR (which bumps `manifest.json`) ran pytest
and export-dry-run, which the release gate checks.

On the GitHub mirror, `.github/workflows/validate.yml` runs `hacs/action` and `hassfest`
on pushes to `main`, PRs, a nightly schedule, and manual dispatch; `release.yml` runs on
version tags and beta tags (`x.y.z` and `x.y.zbN`) — `hacs/action` + `hassfest`, then the
release gate, then creates the GitHub Release from `docs/releases/<tag>.md` as a **draft**,
asserts its `isPrerelease` value against the tag shape, and only then publishes it. A
failed check leaves the release a draft, never a wrong public release.

## Releasing

Releasing is tag-driven and gated end to end. The full runbook (preconditions, the
go-ahead gate, tag push, and GitHub-side confirmation) is maintained in the private
repository and is not part of the public tree. In short: bump
`custom_components/powerguesser/manifest.json`, add `docs/releases/<tag>.md`, refresh
README.md's What-is-new section for a new minor release (the release gate checks its X.Y
against the tag), land the change through a green-pipeline MR, then tag. The validate jobs are **skipped on the
tag** — each validate job already ran on the merge requests whose changes touched its
inputs, and the release MR ran pytest and export-dry-run, which the release gate checks —
so the tag pipeline is just `release-check` then `export-github`, which publishes to the mirror where the GitHub
Release workflow takes over. A direct-commit release (no MR pipeline of its own) forces
the validate jobs back on with `git push -o ci.variable="RELEASE_VALIDATE=1" origin <tag>`.

A **beta** (`x.y.zbN`, for example `0.4.0b1`) goes through the same gate but publishes a
GitHub pre-release and pushes the tag only — public `main` keeps its stable commit, so
stable users never see it. Published tags are never deleted or moved.

Past release notes live in `docs/releases/`.

## Next steps

- [ARCHITECTURE.md](ARCHITECTURE.md) — system overview, component diagram, and the
  engine/HA-layer boundary you must respect when writing code.
- [CONFIGURATION.md](CONFIGURATION.md) — how the integration is configured (config flow,
  settings in the panel, stores) — useful context for config-flow and learning tests.
- [TESTING.md](TESTING.md) — the test suite in more detail.
- [PANEL.md](PANEL.md) — the review panel the frontend builds.
