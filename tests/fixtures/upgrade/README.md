# Upgrade fixtures

Fixture folders under this directory hold the stored data that a released tag's
**own code** wrote, so this tree can be proven to read what earlier releases
produced (SC1, D-09/D-10). See `.planning/phases/12-panel-release-hardening/`
(`12-02-PLAN.md`, `12-CONTEXT.md` D-09/D-10) for the requirement.

## How a fixture is produced

`generate_fixture.py` is the generator. It is not collected from here (its file
name does not match `test_*.py`). For one tag it is copied byte-for-byte into
that tag's own tree and run with the tree's own code and its own
`tests/conftest.py` helpers:

```bash
# from the repository root, one tag at a time
TAG=0.3.1
SHA=$(git rev-parse "${TAG}^{commit}")
TREE=/tmp/pg-gen-$TAG
rm -rf "$TREE" && mkdir -p "$TREE"
git archive "$TAG" | tar -x -C "$TREE"
cp tests/fixtures/upgrade/generate_fixture.py \
   "$TREE/tests/ha/test_generate_upgrade_fixture.py"
cd "$TREE"
PG_FIXTURE_OUT=<repo>/tests/fixtures/upgrade/$TAG \
PG_FIXTURE_TAG=$TAG \
PG_FIXTURE_SHA=$SHA \
  timeout 590 ~/.venvs/powerguesser/bin/pytest -q -p no:cacheprovider \
  tests/ha/test_generate_upgrade_fixture.py
```

The generator asserts that the tree's `manifest.json` version equals
`PG_FIXTURE_TAG` before it writes anything, so a fixture produced by the wrong
code cannot pass its own generator. Where the tags differ, the generator checks
what the tree itself has (the captures services, the evidence helpers), never
the tag name, so one committed generator file produces all four folders.
`meta.json` records the tag, the commit, the
manifest version, the fixed instant it used and the SHA-256 of the generator
file; `tests/ha/test_upgrade_fixtures.py` asserts all of them.

The fixture folders are written to a fixed instant, and the test freezes its own
clock at exactly `meta.json`'s `time`, so every stored key the clock touches
(`usable_days.computed_at`, the restart sweep's `resolved_at`) is comparable.

## Folders

| Tag | Commit | Generated | Wall time |
|-----|--------|-----------|-----------|
| 0.2.0 | `9c20e7f8abe8b12cf1e7b0094f1b32fa4d993420` | 2026-12-01 | about 7 s (1.6 s in pytest) |
| 0.2.2 | `f7b65e36301b876fb3328b8e21428e999be9d1f0` | 2026-12-01 | about 5 s (1.6 s in pytest) |
| 0.2.3 | `4b1b2c5d2b8b1f1928907589dd7292449a4a6ee9` | 2026-12-01 | about 7 s (1.7 s in pytest) |
| 0.3.1 | `fbce4a28d06c98dd56f1bec7bc64eee17ebbf3c9` | 2026-12-01 | about 9 s (2.6 s in pytest) |

The four are the four stored shapes of the six releases. The per-tag shape
differences are asserted by `tests/ha/test_upgrade_fixtures.py`:
0.2.0 writes no candidate evidence and no captures store, 0.2.2 writes
candidate evidence v1 and no captures store, 0.2.3 and 0.3.1 write a captures
store. Each folder is produced by one committed generator file, whose SHA-256
all four `meta.json` files share.

### Why there is no 0.3.0 folder

Per the owner clarification "0.3.0 in SC1" (2026-12-01): the tag diff
0.3.0..0.3.1 changes `custom_components` in four files and the manifest only —
`engine/capture/config.py`, `engine/capture/constants.py`,
`engine/capture/snap.py`, `engine/capture/window.py` and `manifest.json` — so
0.3.0 writes the same stores 0.3.1 writes. No fixture and no test is made from
0.3.0; the diff itself is the evidence.

Each folder holds `stores.json` (every `powerguesser.*` Store), `entry.json`
(version, minor version, entry id, title, unique id, data, options and each
subentry), `entities.json` (entity id, unique id, domain, platform, config
subentry id, state, unit), `restore_state.json` (the restore cache the entities
wrote), `buffer.sqlite.gz` (the buffer, gzipped) and `meta.json`.

0.3.1 was generated first because it has every store and every helper, so the
generator meets every branch before the older trees do.

## Limits of this method

- 0.2.0, 0.2.2 and 0.2.3 are proven on stored data only: no real upgrade is run
  for them. The only real upgrade is the beta over the 0.3.1 reference install
  (plan 12-04), which is why 0.3.1's fixture matters most.
- Devices, device state, evidence and captures are written by the tag's own
  runtime. Candidates come from the tag's own seeding helper
  (`tests/conftest.py`), not from a live LLM run, so they are tag-authored rather
  than tag-produced. They still exercise this tree's candidate schema and review
  paths, which is what SC1 asks for.
- The fixtures hold synthetic data only (the `tests/fixtures/learning/synth.py`
  generator); a test in `tests/ha/test_upgrade_fixtures.py` refuses any fixture
  file that carries a machine path.
