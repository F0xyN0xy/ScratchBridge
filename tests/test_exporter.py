import json
from pathlib import Path

import pytest

from scratchbridge.exporter import export_python_project
from scratchbridge.sb3.loader import SB3Project


def _sprite(name: str, costume_name: str, asset_name: str) -> dict:
    return {
        "name": name,
        "isStage": False,
        "variables": {},
        "costumes": [{
            "name": costume_name,
            "assetId": asset_name.split(".")[0],
            "dataFormat": asset_name.rsplit(".", 1)[-1],
            "md5ext": asset_name,
        }],
        "sounds": [],
        "blocks": {
            "hat": {
                "id": "hat", "opcode": "event_whenflagclicked",
                "next": "move", "topLevel": True,
            },
            "move": {
                "id": "move", "opcode": "motion_movesteps", "next": None,
                "inputs": {"STEPS": [1, [4, "10"]]},
            },
        },
    }


def test_exports_separate_sprite_modules_and_categorized_assets(tmp_path):
    project_data = {
        "targets": [
            {
                "name": "Stage", "isStage": True, "variables": {},
                "costumes": [], "sounds": [], "blocks": {},
            },
            _sprite("Player", "Player costume", "player.png"),
            _sprite("Enemy", "Enemy costume", "enemy.svg"),
        ],
        "monitors": [],
        "extensions": [],
        "meta": {"semver": "3.0.0"},
    }
    project = SB3Project(
        project=project_data,
        assets={"player.png": b"player-image", "enemy.svg": b"enemy-image", "extra.bin": b"extra"},
        source=Path("sample.sb3"),
    )

    output = export_python_project(project, tmp_path / "game-output")

    assert (output / "main.py").is_file()
    assert (output / "game" / "sprites" / "player.py").is_file()
    assert (output / "game" / "sprites" / "enemy.py").is_file()
    assert (output / "assets" / "sprites" / "player" / "costumes" / "Player_costume.png").read_bytes() == b"player-image"
    assert (output / "assets" / "sprites" / "enemy" / "costumes" / "Enemy_costume.svg").read_bytes() == b"enemy-image"
    assert (output / "assets" / "unmapped" / "extra.bin").read_bytes() == b"extra"
    assert json.loads((output / "manifest.json").read_text(encoding="utf-8"))["sprites"][0]["name"] == "Player"
    assert (output / "source" / "project.json").is_file()


def test_exports_playable_runtime_and_translation_diagnostics(tmp_path):
    target = _sprite("Player", "Costume", "player.png")
    target["blocks"]["move"]["next"] = "unknown"
    target["blocks"]["unknown"] = {
        "id": "unknown", "opcode": "looks_changeeffectby", "next": "procedure",
    }
    target["blocks"]["procedure"] = {
        "id": "procedure", "opcode": "procedures_definition", "topLevel": True,
    }
    project = SB3Project(
        project={"targets": [target]},
        assets={"player.png": b"not-a-real-image"},
        source=Path("sample.sb3"),
    )

    output = export_python_project(project, tmp_path / "runtime-output")
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    sprite_source = (output / "game" / "sprites" / "player.py").read_text(encoding="utf-8")

    assert (output / "game" / "runtime.py").is_file()
    assert (output / "diagnostics.json").is_file()
    assert manifest["runtime"]["engine"] == "pygame"
    assert any(item["code"] == "unsupported_statement" for item in manifest["diagnostics"])
    assert any(item["code"] == "unhandled_top_level_block" for item in manifest["diagnostics"])
    assert "sprite.unsupported('looks_changeeffectby', 'unknown')" in sprite_source
    compile((output / "main.py").read_text(encoding="utf-8"), "main.py", "exec")
    compile((output / "game" / "runtime.py").read_text(encoding="utf-8"), "runtime.py", "exec")
    compile(sprite_source, "player.py", "exec")


def test_refuses_to_overwrite_nonempty_output_directory(tmp_path):
    output = tmp_path / "existing"
    output.mkdir()
    (output / "keep.txt").write_text("keep", encoding="utf-8")
    project = SB3Project(
        project={"targets": [_sprite("Player", "Costume", "p.png")]},
        assets={"p.png": b"asset"},
        source=Path("sample.sb3"),
    )

    with pytest.raises(FileExistsError, match="not empty"):
        export_python_project(project, output)

    assert (output / "keep.txt").read_text(encoding="utf-8") == "keep"


def test_exports_all_green_flag_scripts_for_a_sprite(tmp_path):
    target = _sprite("Player", "Costume", "player.png")
    target["blocks"]["hat2"] = {
        "id": "hat2", "opcode": "event_whenflagclicked",
        "next": "say", "topLevel": True,
    }
    target["blocks"]["say"] = {
        "id": "say", "opcode": "looks_say", "next": None,
        "inputs": {"MESSAGE": [1, [10, "second script"]]},
    }
    project = SB3Project(
        project={"targets": [target]},
        assets={"player.png": b"not-a-real-image"},
        source=Path("sample.sb3"),
    )

    output = export_python_project(project, tmp_path / "multi-script-output")
    main_source = (output / "main.py").read_text(encoding="utf-8")
    sprite_source = (output / "game" / "sprites" / "player.py").read_text(encoding="utf-8")
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))

    assert "when_green_flag_clicked_2" in sprite_source
    assert "Player': [player_script_1, player_script_2]" in main_source
    assert manifest["sprites"][0]["entry_function"] == [
        "when_green_flag_clicked", "when_green_flag_clicked_2"
    ]
    assert not any(item["code"] == "multiple_green_flag_scripts" for item in manifest["diagnostics"])
    compile(main_source, "main.py", "exec")
    compile(sprite_source, "player.py", "exec")


def test_exports_stage_and_sprite_variables_for_runtime_state(tmp_path):
    target = _sprite("Player", "Costume", "player.png")
    target["variables"] = {"local-id": ["velocity", 0]}
    target["blocks"]["move"]["next"] = "change"
    target["blocks"]["change"] = {
        "id": "change", "opcode": "data_changevariableby", "next": None,
        "fields": {"VARIABLE": ["Score", "stage-id"]},
        "inputs": {"VALUE": [1, [4, "1"]]},
    }
    stage = {
        "name": "Stage", "isStage": True,
        "variables": {"stage-id": ["Score", 24]},
        "costumes": [], "sounds": [], "blocks": {},
    }
    project = SB3Project(
        project={"targets": [stage, target]},
        assets={"player.png": b"not-a-real-image"},
        source=Path("sample.sb3"),
    )

    output = export_python_project(project, tmp_path / "variable-state-output")
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    sprite_source = (output / "game" / "sprites" / "player.py").read_text(encoding="utf-8")

    assert manifest["stage"]["variables"] == {"Score": 24}
    assert manifest["sprites"][0]["variables"] == {"velocity": 0}
    assert "sprite.change_stage_variable('Score', 1)" in sprite_source
    compile(sprite_source, "player.py", "exec")
