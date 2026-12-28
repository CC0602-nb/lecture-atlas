"""Install the bundled Lecture Atlas skill locally, without network access."""
import argparse
import os
import stat
import sys
from contextlib import suppress
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = "course-review"

# Copy only release files, even if someone has used the checkout for coursework.
# Write SKILL.md last so Codex cannot discover a partially installed skill.
FILES = (
    "agents/openai.yaml",
    "assets/review.css",
    "assets/review.js",
    "references/audio-and-coverage.md",
    "references/evidence-and-delivery.md",
    "references/exam-questions.md",
    "references/execution-workflow.md",
    "references/local-environment.md",
    "references/teaching-standard.md",
    "scripts/browser_session.cjs",
    "scripts/build_review.py",
    "scripts/cleanup_review.py",
    "scripts/extract_media.py",
    "scripts/gap_manifest.py",
    "scripts/index_sources.py",
    "scripts/media_io.py",
    "scripts/ocr_batch.ps1",
    "scripts/ocr_images.ps1",
    "scripts/probe_environment.py",
    "scripts/transcribe_audio.py",
    "scripts/validate_review.cjs",
    "SKILL.md",
)


def read_source():
    """Validate the entire release before creating a destination."""
    source = ROOT / "skills" / SKILL
    payload = {}
    for name in FILES:
        path = ROOT
        for part in (source / name).relative_to(ROOT).parts:
            path /= part
            info = path.lstat()
            flags = getattr(info, "st_file_attributes", 0)
            if stat.S_ISLNK(info.st_mode) or flags & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
                raise OSError(f"Refusing to follow a linked source at {path}")
        if not stat.S_ISREG(info.st_mode):
            raise OSError(f"Expected a regular file at {path}")
        payload[name] = path.read_bytes()
    return payload


def install(target, payload):
    # Reserve the name exclusively, including when two installers run at once.
    target.mkdir(parents=True, exist_ok=False)
    created = [target]
    try:
        for name, content in payload.items():
            path = target / name
            if path.parent not in created:
                path.parent.mkdir()
                created.append(path.parent)
            with path.open("xb") as handle:
                created.append(path)
                handle.write(content)
    except BaseException:
        # Never remove a directory recursively or touch unrelated files.
        for path in reversed(created):
            with suppress(OSError):
                if path.is_dir():
                    path.rmdir()
                else:
                    path.unlink()
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skills-dir", type=Path, metavar="DIR",
                        help="Parent directory for course-review (default $CODEX_HOME/skills or ~/.codex/skills)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Validate files and show the destination without writing anything")
    args = parser.parse_args()
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    directory = args.skills_dir or home / "skills"
    target = directory.expanduser().absolute() / SKILL
    if os.path.lexists(target):
        print(f"Already exists at {target}. Nothing changed.\n"
              "Compare your local version first, or choose another parent with --skills-dir DIR.",
              file=sys.stderr)
        return 1
    try:
        payload = read_source()
        if args.dry_run:
            print(f"Would install {len(payload)} files into {target}. Nothing changed.")
            return 0
        install(target, payload)
    except OSError as error:
        print(f"Installation stopped. {error}", file=sys.stderr)
        return 1
    print(f"Installed {len(payload)} files into {target}.\n"
          "Start a new Codex session and mention $course-review with your course materials.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
