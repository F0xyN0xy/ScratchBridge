"""Export Scratch projects as organized Python source bundles."""
from __future__ import annotations

import json
import keyword
import re
from pathlib import Path
from typing import Any

from scratchbridge.sb3.graph import BlockGraph
from scratchbridge.sb3.loader import SB3Project
from scratchbridge.transpilers.python import UnsupportedBlockError, transpile_target_to_python


def _slug(value: Any, fallback: str) -> str:
    text = re.sub(r"\W|^(?=\d)", "_", str(value or ""), flags=re.UNICODE) or fallback
    return f"_{text}" if keyword.iskeyword(text) else text


def _asset_name(item: dict[str, Any]) -> str | None:
    filename = item.get("md5ext")
    if isinstance(filename, str) and filename:
        return Path(filename).name
    asset_id, data_format = item.get("assetId"), item.get("dataFormat")
    if isinstance(asset_id, str) and isinstance(data_format, str):
        return f"{asset_id}.{data_format.lstrip('.')}"
    return None


def _copy_assets(project: SB3Project, target: dict[str, Any], slug: str,
                 output: Path, info: dict[str, Any]) -> set[str]:
    used: set[str] = set()
    category = "stage" if target.get("isStage") else "sprites"
    for field, folder in (("costumes", "backdrops" if target.get("isStage") else "costumes"), ("sounds", "sounds")):
        exported = []
        for index, item in enumerate(target.get(field, []) or []):
            if not isinstance(item, dict):
                continue
            archive_name = _asset_name(item)
            if not archive_name or archive_name not in project.assets:
                continue
            used.add(archive_name)
            asset_slug = _slug(item.get("name"), f"{folder}_{index + 1}")
            suffix = Path(archive_name).suffix or "." + _slug(item.get("dataFormat"), "bin")
            filename = f"{asset_slug}{suffix}"
            if target.get("isStage"):
                relative = (Path("assets") / "backdrops" / filename) if field == "costumes" else (Path("assets") / "sounds" / "stage" / filename)
            else:
                relative = Path("assets") / "sprites" / slug / folder / filename
            destination = output / relative
            if destination.exists():
                relative = relative.with_name(f"{index + 1}_{filename}")
                destination = output / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(project.assets[archive_name])
            exported.append({"name": str(item.get("name") or asset_slug), "path": relative.as_posix()})
        info[field] = exported
    return used


def export_python_project(project: SB3Project, output_dir: str | Path) -> Path:
    """Create one source module per sprite, categorized assets and a manifest."""
    output = Path(output_dir)
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f"Output directory {output} is not empty; choose another directory.")
    output.mkdir(parents=True, exist_ok=True)

    targets = project.targets
    stages = [target for target in targets if target.get("isStage")]
    sprites = [target for target in targets if not target.get("isStage")]
    if not sprites:
        raise ValueError("The Scratch project does not contain any sprites.")
    if any(BlockGraph(stage).top_level_scripts() for stage in stages):
        raise UnsupportedBlockError("Stage scripts are not supported yet.")

    stage_variables = stages[0].get("variables", {}) if stages else {}
    translated_sources: dict[int, str] = {}
    for index, target in enumerate(sprites):
        if BlockGraph(target).top_level_scripts():
            translated_sources[index] = transpile_target_to_python(target, stage_variables)

    game_dir = output / "game"
    sprite_dir = game_dir / "sprites"
    source_dir = output / "source"
    sprite_dir.mkdir(parents=True, exist_ok=True)
    source_dir.mkdir(parents=True, exist_ok=True)

    manifest: dict[str, Any] = {
        "format": "scratchbridge-python-source-bundle",
        "version": 1,
        "source_file": project.source.name,
        "stage": None,
        "sprites": [],
        "unmapped_assets": [],
        "limitations": [
            "This is organized translated source, not a playable Scratch runtime.",
            "Each sprite currently supports at most one green-flag script.",
            "Sprite scripts are exposed separately and are not scheduled concurrently.",
            "Unsupported Scratch opcodes cause export to fail rather than being silently omitted.",
        ],
    }
    used_assets: set[str] = set()
    if stages:
        stage_info: dict[str, Any] = {"name": str(stages[0].get("name") or "Stage")}
        used_assets |= _copy_assets(project, stages[0], "stage", output, stage_info)
        manifest["stage"] = stage_info

    imports: list[str] = []
    registry: list[str] = []
    used_slugs: set[str] = set()
    for index, target in enumerate(sprites):
        name = str(target.get("name") or f"Sprite {index + 1}")
        base = _slug(name, f"sprite_{index + 1}").lower()
        slug, suffix = base, 2
        while slug in used_slugs:
            slug, suffix = f"{base}_{suffix}", suffix + 1
        used_slugs.add(slug)

        scripts = BlockGraph(target).top_level_scripts()
        info: dict[str, Any] = {
            "name": name,
            "module": f"game/sprites/{slug}.py" if scripts else None,
            "entry_function": "when_green_flag_clicked" if scripts else None,
        }
        used_assets |= _copy_assets(project, target, slug, output, info)
        if scripts:
            generated = f"# Translated source for sprite: {name!r}\n\n"
            generated += translated_sources[index]
            (sprite_dir / f"{slug}.py").write_text(generated, encoding="utf-8")
            imports.append(
                f"from game.sprites.{slug} import when_green_flag_clicked as {slug}_when_green_flag_clicked"
            )
            registry.append(f"    {name!r}: {slug}_when_green_flag_clicked,")
        manifest["sprites"].append(info)

    (game_dir / "__init__.py").write_text('"""Generated game source package."""\n', encoding="utf-8")
    (sprite_dir / "__init__.py").write_text('"""One translated module per Scratch sprite."""\n', encoding="utf-8")
    main = (
        '"""Entry point for the generated source bundle.\n\n'
        'Sprite scripts are not run automatically because Scratch concurrency is not implemented.\n'
        '"""\n\n'
        + ("\n".join(imports) + "\n\n" if imports else "")
        + "SPRITE_SCRIPTS = {\n" + ("\n".join(registry) + "\n" if registry else "")
        + "}\n\nif __name__ == \"__main__\":\n"
        + '    print("ScratchBridge source bundle; not a playable runtime yet.")\n'
        + '    print("Translated sprites:", ", ".join(SPRITE_SCRIPTS) or "none")\n'
    )
    (output / "main.py").write_text(main, encoding="utf-8")

    for archive_name, data in project.assets.items():
        if archive_name not in used_assets:
            relative = Path("assets") / "unmapped" / Path(archive_name).name
            destination = output / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
            manifest["unmapped_assets"].append(
                {"archive_name": archive_name, "path": relative.as_posix()}
            )

    (source_dir / "project.json").write_text(
        json.dumps(project.project, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    readme = (
        "# Generated ScratchBridge project\n\n"
        "Organized translated source and copied assets. This is not a playable game yet.\n\n"
        "## Layout\n\n"
        "- main.py: registry of translated sprite entry points.\n"
        "- game/sprites/: one Python module per sprite with supported scripts.\n"
        "- assets/: costumes, backdrops, sounds and unclassified archive assets.\n"
        "- source/project.json: preserved Scratch project data.\n"
        "- manifest.json: exported sprites, assets and limitations.\n\n"
        "Scripts are not automatically run because Scratch scheduling is not implemented.\n"
    )
    (output / "README.md").write_text(readme, encoding="utf-8")
    return output
