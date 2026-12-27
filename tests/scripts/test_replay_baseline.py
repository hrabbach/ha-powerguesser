"""RPL-03 (plan 25-06): the frozen 0.8.0 baseline and the before/after rule built on it.

RPL-03 is the phase's contract with Phases 26 to 30: "every change to detection or
learning in this milestone records replay results before and after it". The mechanism
is tested on synthetic data (`tests/scripts/test_replay_score.py`: `compare`, its
refusal of other inputs, determinism), but nothing pinned the two carriers the later
phases actually use:

* `.planning/replay/2026-12-19-0.8.0-active.json` — the file each later change is
  compared against (D-23, D-24). If it loses its hashes, its policy or a device row,
  the first Phase 26 comparison refuses with no test having failed today.
* `.planning/replay/README.md` — where the rule for Phases 26 to 30 lives, including
  the 0.9.0 release bar it is measured against (DET-12). It is the only carrier of
  the rule; deleting it would leave the requirement with no executable meaning.

`.planning/` is outside the exported public tree (`ci/export_github.sh` forbids the
prefix), so every case skips when the directory is absent, like the other tests that
read a maintainer-only file.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[2]
_REPLAY_DIR = _REPO_ROOT / ".planning" / "replay"
_SCRIPT = _REPO_ROOT / "scripts" / "replay_score.py"

_ACTIVE = _REPLAY_DIR / "2026-12-19-0.8.0-active.json"
_HISTORY = _REPLAY_DIR / "2026-12-19-0.8.0-history.json"
_README = _REPLAY_DIR / "README.md"

# The one period the rule always carries (D-25 / roadmap criterion 2).
_OVEN_PERIOD = "2026-12-19"

_HASH_FIELDS = ("buffer_sha256", "run_list_sha256", "devices_sha256", "periods_sha256")


def _load_script():
    """Load scripts/replay_score.py as a module via spec_from_file_location."""
    if not _SCRIPT.exists():
        pytest.skip("scripts/replay_score.py is not part of this tree")
    spec = importlib.util.spec_from_file_location("replay_score", _SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _baseline(path: Path) -> dict:
    if not path.is_file():
        pytest.skip(f"{path.relative_to(_REPO_ROOT)} is not part of the public tree")
    return json.loads(path.read_text(encoding="utf-8"))


# --- the frozen baseline ----------------------------------------------------


def test_the_frozen_baseline_carries_every_frozen_input_and_every_confirmed_device() -> None:
    """D-23, D-24: the hashes a later result has to match, and a row (or a reason) per device."""
    payload = _baseline(_ACTIVE)

    assert payload["schema"] == 1
    assert payload["code"]["manifest"] == "0.8.0"
    assert payload["code"]["dirty"] is False, "the baseline must come from a clean tree"
    assert payload["code"]["commit"], payload["code"]

    for field in _HASH_FIELDS:
        value = payload[field]
        if isinstance(value, dict):
            assert value, field
            for name, digest in value.items():
                assert len(digest) == 64 and int(digest, 16) >= 0, (field, name, digest)
        else:
            assert len(value) == 64 and int(value, 16) >= 0, (field, value)
    # The buffer's side files travel with it (copy `-wal` and `-shm` together).
    assert sorted(payload["buffer_sha256"]) == [
        "buffer.sqlite",
        "buffer.sqlite-shm",
        "buffer.sqlite-wal",
    ], sorted(payload["buffer_sha256"])

    # D-27: the baseline row uses each device's active version.
    assert payload["versions"]["policy"] == "active"
    assert payload["versions"]["devices"], payload["versions"]

    confirmed = payload["confirmed_devices"]
    not_scored = payload["not_scored"]
    assert confirmed and not_scored
    assert all(isinstance(reason, str) and reason.strip() for reason in not_scored.values()), not_scored
    # `confirmed_devices` is the install's list; `not_scored` names the ones the owner
    # accepted a reason for, so the two overlap by design (D-23).
    assert set(not_scored) <= set(confirmed), not_scored

    for row_name, row in payload["rows"].items():
        assert sorted(row) == ["devices", "pooled"], (row_name, sorted(row))
        # Every confirmed device has a row of its own or a reason in `not_scored`.
        assert set(row["devices"]) == set(confirmed) - set(not_scored), row_name
        assert set(row["devices"]) | set(not_scored) == set(confirmed), row_name
        for device, device_row in row["devices"].items():
            assert isinstance(device_row["energy_wh"], (int, float)), (row_name, device)
            assert isinstance(device_row["hits"]["clear"], int), (row_name, device)
            # RPL-02: an interval is shown from ten clear runs; below that it stays absent.
            interval = device_row["interval"]
            assert interval is None or len(interval) == 2, (row_name, device, interval)

    # The spread of the off-day count under plug-time shifts (D-25).
    assert payload["spread"]["min_off_day"] <= payload["spread"]["max_off_day"]


def test_the_history_row_is_the_labelled_check_on_the_same_frozen_inputs() -> None:
    """D-27: the version-active-at-each-moment run is a check of the replay, on the same inputs."""
    active = _baseline(_ACTIVE)
    history = _baseline(_HISTORY)

    assert history["versions"]["policy"] == "history"
    for field in (*_HASH_FIELDS, "settings", "confirmed_devices", "not_scored"):
        assert history[field] == active[field], f"{field} differs: the check is not on the same copy"
    assert set(history["rows"]) == set(active["rows"])


def test_a_later_result_can_be_put_beside_the_frozen_baseline(
    capsys: pytest.CaptureFixture,
) -> None:
    """RPL-03: the tool puts a result beside the committed baseline, and only on equal inputs."""
    payload = _baseline(_ACTIVE)
    mod = _load_script()

    rc = mod.main(["compare", str(_ACTIVE), str(_ACTIVE)])
    out = capsys.readouterr().out

    assert rc == 0
    assert "hits clear +0" in out
    assert "energy_wh +0.000" in out
    assert "+1" not in out and "-1" not in out
    for label in (*payload["rows"]["live"]["devices"], *payload["rows"]):
        assert label in out, label


def test_a_result_with_other_inputs_is_refused_by_the_real_baseline(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """D-24 on the frozen file: a copy with another hash cannot be compared with it."""
    payload = _baseline(_ACTIVE)
    mod = _load_script()
    other = json.loads(json.dumps(payload))
    other["buffer_sha256"]["buffer.sqlite"] = "0" * 64
    path = tmp_path / "other.json"
    path.write_text(json.dumps(other), encoding="utf-8")

    rc = mod.main(["compare", str(_ACTIVE), str(path)])
    err = capsys.readouterr().err

    assert rc == 1
    assert err.strip().startswith("ERROR: "), err
    assert "buffer_sha256" in err


# --- the rule the later phases read -----------------------------------------


def test_the_readme_states_the_before_after_rule_for_the_later_phases() -> None:
    """RPL-03 and DET-12: the exact commands, the always-present Oven row, the release bar."""
    if not _README.is_file():
        pytest.skip("the replay README is not part of the public tree")
    text = _README.read_text(encoding="utf-8")

    # The two commands a later phase runs, with the file the pair is compared against.
    assert "scripts/replay_score.py score --data-dir" in text
    assert "--totals" in text
    assert "scripts/replay_score.py compare" in text
    assert _ACTIVE.name in text, "the rule must name the committed 0.8.0 baseline"
    assert "refused" in text, "the rule must state that other inputs are refused"
    assert "before" in text.lower() and "after" in text.lower()

    # The rules for the pair (RPL-03: rows stay separate; the Oven period is always one).
    assert _OVEN_PERIOD in text
    assert "row of their own" in text
    assert "does not verify without them" in text

    # The 0.9.0 release bar the baseline is measured against (DET-12).
    assert "90 %" in text
    assert "5 %" in text
    assert "at most 1" in text


def test_the_readme_states_the_late_value_check_for_changes_of_the_publish_rule() -> None:
    """0.9.0b1 showed the battery a reading late and no replay figure said so."""
    if not _README.is_file():
        pytest.skip("the replay README is not part of the public tree")
    text = " ".join(_README.read_text(encoding="utf-8").split())

    assert "Every later change of the publish rule runs this check, old rule against new" in text
    assert "scripts/replay_score.py late --data-dir" in text
    assert "--against" in text
