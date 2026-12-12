"""Export Scratch projects as organized Python source bundles with a small 2D runtime."""
from __future__ import annotations

import json
import keyword
import re
import shutil
from pathlib import Path
from typing import Any

from scratchbridge.sb3.graph import BlockGraph
from scratchbridge.sb3.loader import SB3Project
from scratchbridge.transpilers.python import PythonTranspiler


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


def _target_diagnostics(target: dict[str, Any], reason: str) -> list[dict[str, str]]:
    return [{
        "code": reason,
        "message": f"Script hat {block.get('opcode')} is not run by the current runtime.",
        "block_id": str(block.get("id", "")),
        "opcode": str(block.get("opcode", "")),
        "target": str(target.get("name") or "Stage"),
    } for block in BlockGraph(target).top_level_scripts()
        if reason == "unsupported_stage_script" or block.get("opcode") != "event_whenflagclicked"]


def _unhandled_top_level_diagnostics(target: dict[str, Any]) -> list[dict[str, str]]:
    blocks = target.get("blocks", {}) or {}
    diagnostics = []
    for block_id, block in blocks.items():
        if not isinstance(block, dict) or not block.get("topLevel"):
            continue
        opcode = str(block.get("opcode") or "")
        if opcode.startswith("event_"):
            continue
        if opcode == "procedures_definition":
            custom_block = (block.get("inputs") or {}).get("custom_block", [])
            prototype_id = custom_block[1] if isinstance(custom_block, list) and len(custom_block) > 1 else None
            prototype = blocks.get(prototype_id) if isinstance(prototype_id, str) else None
            mutation = (prototype or {}).get("mutation") or {}
            try:
                argument_ids = json.loads(mutation.get("argumentids", "[]"))
            except (TypeError, json.JSONDecodeError):
                argument_ids = ["invalid"]
            if mutation.get("proccode") and not argument_ids:
                continue
        diagnostics.append({
            "code": "unhandled_top_level_block",
            "message": f"Top-level block {opcode or '(missing opcode)'} is not translated.",
            "block_id": str(block.get("id") or block_id),
            "opcode": opcode,
            "target": str(target.get("name") or "Stage"),
        })
    return diagnostics


def export_python_project(project: SB3Project, output_dir: str | Path) -> Path:
    """Create one Python module per sprite, categorized assets, diagnostics and runtime."""
    output = Path(output_dir)
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f"Output directory {output} is not empty; choose another directory.")
    output.mkdir(parents=True, exist_ok=True)

    targets = project.targets
    stages = [target for target in targets if target.get("isStage")]
    sprites = [target for target in targets if not target.get("isStage")]
    if not sprites:
        raise ValueError("The Scratch project does not contain any sprites.")

    stage_variables = stages[0].get("variables", {}) if stages else {}
    manifest: dict[str, Any] = {
        "format": "scratchbridge-python-game",
        "version": 3,
        "source_file": project.source.name,
        "runtime": {"engine": "pygame", "stage_width": 480, "stage_height": 360},
        "stage": None,
        "sprites": [],
        "unmapped_assets": [],
        "diagnostics": [],
        "limitations": [
            "This is an early playable runtime, not a complete Scratch VM.",
            "All green-flag scripts per sprite run concurrently; non-green-flag hats are reported.",
            "Supported runtime blocks include basic motion/position changes, size and visibility, costume selection, say, waits, stop, no-argument custom procedures, shared stage variables, sprite-local variables, arithmetic/comparison/boolean/random reporters, keyboard sensing, approximate sprite collision, repeat/forever/repeat-until and if/if-else.",
            "Costume rendering currently supports PNG, JPG, JPEG, BMP and GIF images; SVG costumes are preserved but not rendered.",
            "Sound playback, clones, clone-start scripts, broadcasts, custom procedures with arguments, graphic effects, mouse sensing and Scratch-accurate pixel collision/timing are not implemented.",
            "Unsupported statements are marked in generated code and logged at runtime instead of being silently omitted.",
        ],
    }
    used_assets: set[str] = set()
    if stages:
        stage_info: dict[str, Any] = {
            "name": str(stages[0].get("name") or "Stage"),
            "costumes": [],
            "sounds": [],
            "variables": dict(PythonTranspiler._read_variables(stages[0].get("variables", {}))),
        }
        used_assets |= _copy_assets(project, stages[0], "stage", output, stage_info)
        manifest["stage"] = stage_info
        manifest["diagnostics"].extend(_target_diagnostics(stages[0], "unsupported_stage_script"))
        manifest["diagnostics"].extend(_unhandled_top_level_diagnostics(stages[0]))

    game_dir = output / "game"
    sprite_dir = game_dir / "sprites"
    source_dir = output / "source"
    sprite_dir.mkdir(parents=True, exist_ok=True)
    source_dir.mkdir(parents=True, exist_ok=True)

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
        green_flags = [b for b in scripts if b.get("opcode") == "event_whenflagclicked"]
        info: dict[str, Any] = {
            "name": name,
            "module": f"game/sprites/{slug}.py" if green_flags else None,
            "entry_function": (
                ["when_green_flag_clicked" if i == 0 else f"when_green_flag_clicked_{i + 1}" for i in range(len(green_flags))]
                if green_flags else None
            ),
            "x": target.get("x", 0),
            "y": target.get("y", 0),
            "direction": target.get("direction", 90),
            "size": target.get("size", 100),
            "visible": target.get("visible", True),
            "variables": dict(PythonTranspiler._read_variables(target.get("variables", {}))),
        }
        used_assets |= _copy_assets(project, target, slug, output, info)
        manifest["diagnostics"].extend(_unhandled_top_level_diagnostics(target))

        if scripts and green_flags:
            transpiler = PythonTranspiler(
                target, stage_variables, runtime_mode=True, strict=False
            )
            generated = transpiler.emit()
            (sprite_dir / f"{slug}.py").write_text(
                f"# Translated source for sprite: {name!r}\n\n{generated}",
                encoding="utf-8",
            )
            manifest["diagnostics"].extend(
                {**item, "target": name} for item in transpiler.diagnostics
            )
            script_aliases = []
            for script_index in range(len(green_flags)):
                function_name = "when_green_flag_clicked" if script_index == 0 else f"when_green_flag_clicked_{script_index + 1}"
                alias = f"{slug}_script_{script_index + 1}"
                imports.append(
                    f"from game.sprites.{slug} import {function_name} as {alias}"
                )
                script_aliases.append(alias)
            registry.append(f"    {name!r}: [{', '.join(script_aliases)}],")
        elif scripts:
            manifest["diagnostics"].extend(
                {**d, "target": name}
                for d in _target_diagnostics(target, "unsupported_event_hat")
            )
            manifest["diagnostics"].append({
                "code": "no_supported_green_flag",
                "message": "No green-flag script was found for this sprite.",
                "block_id": "",
                "opcode": "",
                "target": name,
            })
        manifest["sprites"].append(info)

    for archive_name, data in project.assets.items():
        if archive_name not in used_assets:
            relative = Path("assets") / "unmapped" / Path(archive_name).name
            destination = output / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
            manifest["unmapped_assets"].append(
                {"archive_name": archive_name, "path": relative.as_posix()}
            )

    (game_dir / "__init__.py").write_text('"""Generated ScratchBridge game package."""\n', encoding="utf-8")
    (sprite_dir / "__init__.py").write_text('"""Translated sprite scripts."""\n', encoding="utf-8")
    runtime_source = Path(__file__).with_name("runtime.py")
    shutil.copyfile(runtime_source, game_dir / "runtime.py")

    main = (
        '"""Run the generated ScratchBridge game."""\n\n'
        + "from game.runtime import run_game\n"
        + ("\n".join(imports) + "\n\n" if imports else "\n")
        + "SPRITE_SCRIPTS = {\n" + ("\n".join(registry) + "\n" if registry else "")
        + "}\n\nif __name__ == \"__main__\":\n"
        + "    run_game(SPRITE_SCRIPTS)\n"
    )
    (output / "main.py").write_text(main, encoding="utf-8")

    (source_dir / "project.json").write_text(
        json.dumps(project.project, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (output / "diagnostics.json").write_text(
        json.dumps(manifest["diagnostics"], ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    readme = (
        "# Generated ScratchBridge game\n\n"
        "## Run\n\n"
        "Install the runtime dependency with: python -m pip install pygame\n"
        "Then run: python main.py\n\n"
        "## Project layout\n\n"
        "- main.py: starts the game and registers sprite scripts.\n"
        "- game/runtime.py: small Pygame runtime and error catcher.\n"
        "- game/sprites/: translated Python module per sprite.\n"
        "- assets/: copied costumes, backdrops, sounds and unclassified assets.\n"
        "- source/project.json: preserved original Scratch project data.\n"
        "- manifest.json: project metadata, limitations and diagnostics.\n"
        "- diagnostics.json: translation limitations detected during export.\n\n"
        "Unsupported blocks are reported; they are not silently translated. "
        "Check diagnostics.json before treating the conversion as complete.\n"
    )
    (output / "README.md").write_text(readme, encoding="utf-8")
    return output
