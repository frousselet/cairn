"""The release workflow publishes the section of the latest version of CHANGELOG.md."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("release_notes", ROOT / "scripts" / "release_notes.py")
release_notes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release_notes)

CHANGELOG = """# Changelog

## [Unreleased]

### Added

- Something not released yet.

## [1.2.0] - 2026-12-06

### Added

- A feature.

### Fixed

- A bug.

## [1.1.0] - 2026-11-01

### Added

- An older feature.

[1.2.0]: https://github.com/frousselet/cairn/compare/v1.1.0...v1.2.0
"""


def test_latest_release_is_the_first_version_heading():
    version, previous, section = release_notes.latest_release(CHANGELOG)
    assert (version, previous) == ("1.2.0", "1.1.0")
    assert section == "### Added\n\n- A feature.\n\n### Fixed\n\n- A bug."


def test_oldest_release_stops_before_the_link_references():
    oldest = "## [1.1.0] - 2026-11-01\n\n### Added\n\n- An older feature.\n\n[1.1.0]: https://example.test\n"
    version, previous, section = release_notes.latest_release(oldest)
    assert (version, previous) == ("1.1.0", None)
    assert section == "### Added\n\n- An older feature."


def test_notes_end_on_the_comparison_link(tmp_path, capsys):
    changelog = tmp_path / "CHANGELOG.md"
    changelog.write_text(CHANGELOG, encoding="utf-8")
    notes = tmp_path / "notes.md"
    release_notes.main(changelog, notes)
    assert capsys.readouterr().out == "tag=v1.2.0\nprevious=v1.1.0\n"
    assert notes.read_text(encoding="utf-8").endswith(
        "**Full changelog**: https://github.com/frousselet/cairn/compare/v1.1.0...v1.2.0\n"
    )


def test_a_changelog_without_release_is_refused():
    with pytest.raises(SystemExit):
        release_notes.latest_release("# Changelog\n\n## [Unreleased]\n")


def test_the_repository_changelog_has_a_publishable_release():
    version, _previous, section = release_notes.latest_release((ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))
    assert version and section.startswith("### ")
