"""Batch-clear personal metadata from DOCX and PDF files in the repository."""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

try:
    import docx  # type: ignore
except ImportError:
    docx = None

try:
    from PyPDF2 import PdfReader, PdfWriter  # type: ignore
except ImportError:
    PdfReader = None
    PdfWriter = None

DOCX_TEXT_PROPS = (
    "author",
    "category",
    "comments",
    "content_status",
    "identifier",
    "keywords",
    "language",
    "last_modified_by",
    "subject",
    "title",
    "version",
)


def make_backup(path: Path) -> Path:
    """Create a .bak copy next to the original file."""
    backup_path = path.with_name(f"{path.name}.bak")
    shutil.copy2(path, backup_path)
    return backup_path


def sanitize_docx(path: Path, dry_run: bool) -> bool:
    """Clear core metadata properties in a .docx file. Returns True if metadata existed."""
    if docx is None:
        print(f"[SKIP] {path} (python-docx not installed)")
        return False

    document = docx.Document(str(path))
    props = document.core_properties
    dirty_fields = [
        name for name in DOCX_TEXT_PROPS if getattr(props, name, None)
    ]
    if not dirty_fields:
        return False

    if dry_run:
        print(f"[DRY-RUN][DOCX] {path} -> fields: {', '.join(dirty_fields)}")
        return True

    make_backup(path)
    for name in dirty_fields:
        setattr(props, name, "")
    document.save(str(path))
    print(f"[CLEANED][DOCX] {path} -> cleared: {', '.join(dirty_fields)}")
    return True


def sanitize_pdf(path: Path, dry_run: bool) -> bool:
    """Strip document info metadata from a .pdf file. Returns True if metadata existed."""
    if PdfReader is None or PdfWriter is None:
        print(f"[SKIP] {path} (PyPDF2 not installed)")
        return False

    reader = PdfReader(str(path))
    metadata = reader.metadata or {}
    dirty_keys = [str(k) for k, v in metadata.items() if v]
    if not dirty_keys:
        return False

    if dry_run:
        print(f"[DRY-RUN][PDF]  {path} -> fields: {', '.join(dirty_keys)}")
        return True

    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    writer.add_metadata({})

    make_backup(path)
    with path.open("wb") as fp:
        writer.write(fp)
    print(f"[CLEANED][PDF]  {path} -> cleared: {', '.join(dirty_keys)}")
    return True


def iter_target_files(root: Path):
    """Yield .docx and .pdf files under root, skipping .git directories."""
    for path in sorted(root.rglob("*")):
        if ".git" in path.parts or not path.is_file():
            continue
        suffix = path.suffix.lower()
        if suffix in {".docx", ".pdf"}:
            yield path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Sanitize personal metadata from DOCX and PDF files."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path("."),
        help="Root directory to scan (default: current directory).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="List files with metadata without modifying them.",
    )
    args = parser.parse_args()

    root = args.root.resolve()
    if not root.exists():
        print(f"Error: root path does not exist: {root}", file=sys.stderr)
        return 1

    affected = 0
    for file_path in iter_target_files(root):
        try:
            suffix = file_path.suffix.lower()
            if suffix == ".docx":
                changed = sanitize_docx(file_path, args.dry_run)
            else:
                changed = sanitize_pdf(file_path, args.dry_run)
            if changed:
                affected += 1
        except Exception as exc:  # noqa: BLE001
            print(f"[ERROR] {file_path}: {exc}", file=sys.stderr)

    mode = "Dry-run complete" if args.dry_run else "Sanitization complete"
    print(f"{mode}. Files with metadata found: {affected}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
