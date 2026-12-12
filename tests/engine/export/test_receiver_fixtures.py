"""The two receiver fixtures stay equal to what the current builder produces (plan 17-03).

``receiver/tests/fixtures`` holds a real PowerGuesser bundle and one with the
power window, built by ``build_bundle`` and ``pack`` over the shared bundle test
jobs. ``receiver_fixture_bytes`` is the one recipe: the ``--write`` entry point below
(``python -m tests.engine.export.test_receiver_fixtures --write``, from the repository
root) and this test both call it, so a builder change cannot leave the receiver tested
against stale bytes.

The comparison is on the decompressed canonical bytes, not the gzip bytes: gzip
output can differ between zlib builds (the schema test says so, SC4), and the
receiver needs the file to be a bundle the builder would make, not the same
deflate stream.

The receiver tree is never exported; the test skips when it is absent.
"""

import gzip
from pathlib import Path
import tempfile

import pytest

from custom_components.powerguesser.engine.export.bundle import build_bundle, pack
from tests.engine.export.bundle_fixtures import make_job, make_window_job

FIXTURE_DIR = Path(__file__).resolve().parents[3] / "receiver" / "tests" / "fixtures"

# 7 days of a flat gross channel on the 30 s grid with a small fixed ripple: the
# window needs at least one whole block, a week keeps the bundle small.
_WINDOW_STEPS = 7 * 2880


def receiver_fixture_bytes() -> dict[str, bytes]:
    """Build both receiver fixtures from the current builder, keyed by file name."""
    out: dict[str, bytes] = {}
    with tempfile.TemporaryDirectory() as plain, tempfile.TemporaryDirectory() as windowed:
        job = make_job(Path(plain))
        raw, _sections, refused = build_bundle(job)
        assert refused is None
        out["bundle-valid.json.gz"] = pack(raw)[0]

        values: list[int | None] = [300 + (i % 11) for i in range(_WINDOW_STEPS)]
        window_job = make_window_job(Path(windowed) / "w", values)
        raw, _sections, refused = build_bundle(window_job)
        assert refused is None
        out["bundle-window.json.gz"] = pack(raw)[0]
    return out


def test_receiver_fixtures_match_the_builder() -> None:
    """Each committed fixture decompresses to the bytes a fresh build produces."""
    if not FIXTURE_DIR.is_dir():
        pytest.skip("receiver/tests/fixtures is absent (the exported public tree)")
    fresh = receiver_fixture_bytes()
    assert sorted(fresh) == ["bundle-valid.json.gz", "bundle-window.json.gz"]
    for name, fresh_gz in fresh.items():
        committed = (FIXTURE_DIR / name).read_bytes()
        assert gzip.decompress(committed) == gzip.decompress(fresh_gz), (
            f"{name} is stale: run "
            "`python -m tests.engine.export.test_receiver_fixtures --write` from the repository root"
        )
        # the gzip header stays reproducible (mtime 0), which the receiver relies on for the SHA it posts
        assert committed[4:8] == b"\x00\x00\x00\x00"


def write_fixtures() -> list[Path]:
    """Rewrite the committed receiver fixtures from the current builder; returns the paths."""
    if not FIXTURE_DIR.is_dir():
        raise SystemExit(f"{FIXTURE_DIR} is absent (the exported public tree has no receiver)")
    written: list[Path] = []
    for name, data in sorted(receiver_fixture_bytes().items()):
        path = FIXTURE_DIR / name
        path.write_bytes(data)
        written.append(path)
    return written


if __name__ == "__main__":
    import sys

    if sys.argv[1:] != ["--write"]:
        raise SystemExit(
            "usage: python -m tests.engine.export.test_receiver_fixtures --write"
        )
    for written_path in write_fixtures():
        print(f"wrote {written_path}")
