"""Read the latest released version of CHANGELOG.md and write its release notes.

The release workflow (.github/workflows/release.yml) runs this on main : the
first ``## [x.y.z] - YYYY-MM-DD`` heading under ``## [Unreleased]`` is the
version to publish, its section is the body of the GitHub release, and the
heading after it names the version it is compared with.

Usage : python scripts/release_notes.py CHANGELOG.md NOTES_PATH
Prints ``tag=vX.Y.Z`` and ``previous=vA.B.C`` (empty when there is none) on
standard output, in the format of ``$GITHUB_OUTPUT``.
"""

import re
import sys

HEADING = re.compile(r"^## \[(\d+\.\d+\.\d+)\] - \d{4}-\d{2}-\d{2}\s*$")
REPOSITORY = "https://github.com/frousselet/cairn"


def latest_release(changelog):
    """Return (version, previous version or None, section text) of the latest release."""
    lines = changelog.splitlines()
    starts = [(index, HEADING.match(line).group(1)) for index, line in enumerate(lines) if HEADING.match(line)]
    if not starts:
        raise SystemExit("CHANGELOG.md has no released version heading.")
    first, version = starts[0]
    previous = starts[1][1] if len(starts) > 1 else None
    end = len(lines)
    for index in range(first + 1, len(lines)):
        if lines[index].startswith("## [") or (lines[index].startswith("[") and "]: " in lines[index]):
            end = index
            break
    section = "\n".join(lines[first + 1 : end]).strip()
    if not section:
        raise SystemExit(f"The section of {version} is empty.")
    return version, previous, section


def main(changelog_path, notes_path):
    with open(changelog_path, encoding="utf-8") as handle:
        version, previous, section = latest_release(handle.read())
    notes = section
    if previous:
        notes += f"\n\n**Full changelog**: {REPOSITORY}/compare/v{previous}...v{version}"
    with open(notes_path, "w", encoding="utf-8") as handle:
        handle.write(notes + "\n")
    print(f"tag=v{version}")
    print(f"previous={'v' + previous if previous else ''}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2])
