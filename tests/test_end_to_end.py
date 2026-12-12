import json
from zipfile import ZipFile

from scratchbridge.sb3.loader import load_sb3
from scratchbridge.transpilers.python import transpile_target_to_python


def test_tiny_sb3_to_python_vertical_slice(tmp_path):
    project = {
        "targets": [{
            "name": "Sprite1",
            "isStage": False,
            "blocks": {
                "hat": {"id": "hat", "opcode": "event_whenflagclicked", "next": "move", "topLevel": True},
                "move": {"id": "move", "opcode": "motion_movesteps", "next": "say", "inputs": {"STEPS": [1, [4, "10"]]}},
                "say": {"id": "say", "opcode": "looks_say", "next": None, "inputs": {"MESSAGE": [1, [10, "Hi"]]}},
            },
        }]
    }
    archive_path = tmp_path / "vertical-slice.sb3"
    with ZipFile(archive_path, "w") as archive:
        archive.writestr("project.json", json.dumps(project))

    loaded = load_sb3(archive_path)
    generated = transpile_target_to_python(loaded.targets[0])
    assert "move(10)" in generated
    assert 'say("Hi")' in generated
