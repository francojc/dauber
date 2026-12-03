"""Shared CLI helpers for reading content bodies from files."""

from __future__ import annotations

from pathlib import Path

import typer


def read_body(
    inline: str | None,
    path: Path | None,
    *,
    inline_flag: str,
    file_flag: str,
) -> str | None:
    """Return the body from an inline option or a UTF-8 file (verbatim).

    Raises ``typer.BadParameter`` (exit 2) when both are given or the file
    cannot be read as UTF-8.
    """
    if path is None:
        return inline
    if inline is not None:
        raise typer.BadParameter(f"Use either {inline_flag} or {file_flag}, not both.")
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise typer.BadParameter(
            f"{file_flag}: cannot read {path}: {exc.strerror}"
        ) from exc
    except UnicodeDecodeError as exc:
        raise typer.BadParameter(f"{file_flag}: {path} is not valid UTF-8.") from exc
