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
