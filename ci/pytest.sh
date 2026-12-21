#!/bin/sh
set -eu

# (a) Guard: exit 1 when any LLM variable is set (D-21: cassettes only)
if [ -n "${LLM_BASE_URL:-}" ] || [ -n "${LLM_API_KEY:-}" ] || [ -n "${LLM_MODEL:-}" ]; then
    echo "ERROR: LLM_* variables must not be set in CI (D-21: cassettes only)" >&2
    exit 1
fi

# (b) Python version check: fail unless python3 is at least 3.14.2 (HA 2026.11.1 requires-python)
python3 -c '
import sys
if sys.version_info < (3, 14, 2):
    print(f"ERROR: Python >= 3.14.2 required, found {sys.version}", file=sys.stderr)
    sys.exit(1)
'

# (c) Environment configuration for pip
export PIP_DISABLE_PIP_VERSION_CHECK=1
export PIP_ROOT_USER_ACTION=ignore
export PYTHONDONTWRITEBYTECODE=1

# (d) Install pytest-homeassistant==2026.11.1, pytest-split (CI sharding) and
# pytest-timeout (stall diagnostics)
# WR-08: pin the harness AND the sharder. An unpinned pytest-split resolves the
# newest release every run, so two runs of the same commit can execute different
# test-selection code (the sharding itself would be non-reproducible). Bump the
# pytest-split pin deliberately. The HA constraint file is not applied here: it
# is derived from the homeassistant this line installs (see (e) below).
python3 -m pip install --quiet "pytest-homeassistant==2026.11.1" "pytest-split==0.11.0" "pytest-timeout==2.4.0"

# (e) Resolve HA constraint file and install manifest requirements under it
CONSTRAINT_FILE=$(python3 -c "import homeassistant.requirements as hr; print(hr.pip_kwargs()['constraints'])")
if [ ! -f "$CONSTRAINT_FILE" ]; then
    echo "ERROR: Constraint file $CONSTRAINT_FILE does not exist" >&2
    exit 1
fi

MANIFEST_REQS=$(python3 -c 'import json; print(" ".join(json.load(open("custom_components/powerguesser/manifest.json"))["requirements"]))')
# The harness is installed again under the same constraints: step (d) resolves
# its dependencies freely, so a package HA pins (habluetooth==7.1.2 for 2026.11.1)
# could arrive in a newer major. habluetooth 10.0.0 (2026-12-20) dropped
# util.recover_adapter, which the harness patches in every test's setup, and every
# test errored. Under the constraints pip moves each pinned package back to HA's
# version.
python3 -m pip install --quiet --constraint "$CONSTRAINT_FILE" "pytest-homeassistant==2026.11.1" $MANIFEST_REQS

# (f) Print versions
python3 -V
python3 -c '
import importlib.metadata as im
for pkg in ["homeassistant", "pytest-homeassistant", "pytest-split", "numpy", "scipy", "habluetooth"]:
    print(f"{pkg}: {im.version(pkg)}")
'

# (g) Run the suite, preserving the exit code (WR-15).
#
# CI runs this job as `parallel: 6`, so GitLab sets CI_NODE_TOTAL=6 and
# CI_NODE_INDEX=1..6; pytest-split then selects this shard's tests. Each shard
# also MEASURES its own tests, into a shard-unique part file, and the manual
# pytest-durations job merges the six parts into ci/.test_durations (see (h)).
# Running with STORE_DURATIONS=1 still does one full, unsplit pass and writes
# ci/.test_durations directly (kept for a local run). When
# positional test paths are given (the merge-request-only pytest-docs job, as
# `sh ci/pytest.sh $PYTEST_DOC_TESTS`), one unsplit pass runs exactly those
# paths; with no arguments the sharded / STORE_DURATIONS behaviour is unchanged.
#
# least_duration spreads heavy tests across shards instead of clustering them in
# a trailing contiguous chunk. --snapshot-warn-unused is required when sharding:
# syrupy fails the session when a snapshot belongs to a deselected test (every
# shard would otherwise exit 1 with all its tests passing). Off CI (no CI_NODE_*),
# SPLITS=1 runs everything.
#
# --timeout=600 (pytest-timeout, signal method): since 2026-11-21 CI shards have
# repeatedly gone silent mid-run — no output for 7-30 min until the job timeout
# SIGTERMed the whole shard (9 occurrences across all runners, often near 55-58%).
# A 10-min per-test cap turns that silent hang into a named test failure with a
# traceback, and the suite continues — so a stalled shard still finishes and
# still writes its own durations part for the merge. 600s is far above the slowest
# legitimate test (shards run ~170 tests in 12-17 min). If the hang is in a C-level
# call the signal cannot interrupt, behaviour degrades to today's (job timeout).
SPLITS="${CI_NODE_TOTAL:-1}"
GROUP="${CI_NODE_INDEX:-1}"
DURATIONS_PATH="${PYTEST_DURATIONS_PATH:-ci/.test_durations}"

if [ "$#" -gt 0 ]; then
    exec python3 -m pytest -q -p no:cacheprovider \
        --snapshot-warn-unused \
        --timeout=600 \
        "$@"
fi

if [ "${STORE_DURATIONS:-0}" = "1" ]; then
    exec python3 -m pytest -q -p no:cacheprovider \
        --timeout=600 \
        --store-durations --durations-path "$DURATIONS_PATH"
fi

# (h) Sharded run: this shard MEASURES its own tests as well as running them.
#
# WR-15 / D-26 (Phase 25, owner decision Q7 = A): the old measurement was one
# unsplit pass of the whole suite on a docker host (STORE_DURATIONS=1, the
# pytest-durations job). It no longer fits: the suite needs roughly 2-3 h there,
# past the 90m cap, and pytest-split writes ci/.test_durations only in
# pytest_sessionfinish, so a job killed at the cap produced NO file. The six
# shards instead run in parallel on the AWS runners and each finishes in 12-17
# min, so each shard stores what it ran into its own part file and the
# pytest-durations job merges the parts into ci/.test_durations.
#
# Why the copy and --clean-durations (verified against pytest-split 0.11.0's
# plugin, 2026-12-20, not assumed): --durations-path is ONE option read by BOTH
# plugins. The split plugin reads it to select this group's tests — that must
# stay the committed ci/.test_durations or the balance changes — while the cache
# plugin writes it in pytest_sessionfinish from the reports of THIS session, and
# without --clean-durations it MERGES them into whatever it read there. So the
# shard seeds its own path with the committed file and stores with
# --clean-durations: the selection reads the same timings as before, and the part
# holds exactly this group's tests. The six parts are therefore disjoint, and
# ci/merge_durations.py unions them back into ci/.test_durations.
#
# The seed and the stored file cannot be the same path for long, though: a shard
# SIGTERMed by the job timeout never reaches pytest_sessionfinish and would leave
# the SEED behind, which the merge would accept as this shard's own measurement
# (the silent corruption CI-05 warns about). So the shard works on a pending path
# that is NOT the artifact path, and publishes it as this shard's part only when
# the pending file differs from a second copy of the same seed: unchanged means
# pytest never rewrote it, i.e. the store did not run. A killed shard therefore
# publishes nothing, and the merge fails on the missing part — loudly — instead of
# merging a stale copy. cmp is byte-exact, so the one wrong verdict is a local
# one-part run whose stored timings equal the committed file exactly: it prints
# the error and leaves the committed file untouched.
#
# Off CI (SPLITS=1) this is one part covering the whole suite, which the merge
# script accepts as a one-part merge. The part, pending and seed files are build
# output, never committed (.gitignore).
PART_PATH="${DURATIONS_PATH}.part.${GROUP}"
PENDING_PATH="ci/.durations-pending.${GROUP}"
SEED_PATH="ci/.durations-seed.${GROUP}"
rm -f "$PART_PATH"
if [ -f "$DURATIONS_PATH" ]; then
    cp "$DURATIONS_PATH" "$PENDING_PATH"
else
    : > "$PENDING_PATH"
fi
cp "$PENDING_PATH" "$SEED_PATH"

RC=0
python3 -m pytest -q -p no:cacheprovider \
    --splits "$SPLITS" --group "$GROUP" \
    --splitting-algorithm least_duration \
    --snapshot-warn-unused \
    --timeout=600 \
    --store-durations --clean-durations \
    --durations-path "$PENDING_PATH" || RC=$?

if cmp -s "$PENDING_PATH" "$SEED_PATH"; then
    echo "ERROR: pytest wrote no durations for group $GROUP ($PENDING_PATH is still the seed);" >&2
    echo "ERROR: the merge step will refuse the missing part" >&2
    rm -f "$PENDING_PATH" "$SEED_PATH"
    [ "$RC" -ne 0 ] || RC=1
else
    mv "$PENDING_PATH" "$PART_PATH"
    rm -f "$SEED_PATH"
    echo "pytest.sh: stored this shard's durations in $PART_PATH"
fi
exit "$RC"

