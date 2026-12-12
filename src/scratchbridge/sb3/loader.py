"""Safe, non-extracting loader for Scratch 3 (.sb3) archives."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any
from zipfile import BadZipFile, ZipFile

MAX_PROJECT_JSON = 32 * 1024 * 1024
MAX_ARCHIVE_UNCOMPRESSED = 256 * 1024 * 1024


class SB3LoadError(ValueError):
    """Raised when an .sb3 archive is invalid or unsupported."""


@dataclass(frozen=True)
class SB3Project:
    project: dict[str, Any]
    assets: dict[str, bytes]
    source: Path

    @property
    def targets(self) -> list[dict[str, Any]]:
        return self.project.get("targets", [])


def load_sb3(path: str | Path) -> SB3Project:
    """Read project.json and assets without extracting untrusted ZIP paths."""
    source = Path(path)
    if source.suffix.lower() != ".sb3":
        raise SB3LoadError("Expected a file with the .sb3 extension.")

    try:
        with ZipFile(source) as archive:
            entries = archive.infolist()
            total_size = sum(entry.file_size for entry in entries)
            if total_size > MAX_ARCHIVE_UNCOMPRESSED:
                raise SB3LoadError("Archive exceeds the 256 MiB uncompressed size limit.")
            try:
                info = archive.getinfo("project.json")
            except KeyError as exc:
                raise SB3LoadError("The archive does not contain project.json.") from exc
            if info.file_size > MAX_PROJECT_JSON:
                raise SB3LoadError("project.json exceeds the 32 MiB size limit.")
            try:
                project = json.loads(archive.read(info).decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise SB3LoadError(f"project.json is not valid UTF-8 JSON: {exc}") from exc
            if not isinstance(project, dict) or not isinstance(project.get("targets"), list):
                raise SB3LoadError("project.json must contain a targets array.")
            assets = {
                entry.filename: archive.read(entry)
                for entry in entries
                if not entry.is_dir() and entry.filename != "project.json"
            }
            return SB3Project(project=project, assets=assets, source=source)
    except BadZipFile as exc:
        raise SB3LoadError("The input file is not a valid ZIP/.sb3 archive.") from exc
    except OSError as exc:
        raise SB3LoadError(f"Could not read {source}: {exc}") from exc
