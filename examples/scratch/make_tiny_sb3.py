"""Create a tiny, valid-shape Scratch 3 archive for local smoke testing."""

import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

project = {
    "targets": [
        {
            "isStage": False,
            "name": "Sprite1",
            "variables": {},
            "lists": {},
            "broadcasts": {},
            "blocks": {
                "hat": {
                    "opcode": "event_whenflagclicked", "next": "move",
                    "parent": None, "inputs": {}, "fields": {},
                    "shadow": False, "topLevel": True, "x": 100, "y": 100,
                },
                "move": {
                    "opcode": "motion_movesteps", "next": "say",
                    "parent": "hat", "inputs": {"STEPS": [1, [4, "10"]]},
                    "fields": {}, "shadow": False, "topLevel": False,
                },
                "say": {
                    "opcode": "looks_say", "next": None,
                    "parent": "move", "inputs": {"MESSAGE": [1, [10, "Hello from Scratch!"]]},
                    "fields": {}, "shadow": False, "topLevel": False,
                },
            },
            "costumes": [],
            "sounds": [],
            "volume": 100,
            "layerOrder": 1,
            "visible": True,
            "x": 0,
            "y": 0,
            "size": 100,
            "direction": 90,
            "draggable": False,
            "rotationStyle": "all around",
        },
        {
            "isStage": True,
            "name": "Stage",
            "variables": {},
            "lists": {},
            "broadcasts": {},
            "blocks": {},
            "costumes": [],
            "sounds": [],
            "volume": 100,
            "layerOrder": 0,
            "tempo": 60,
            "videoTransparency": 50,
            "videoState": "on",
            "textToSpeechLanguage": None,
        },
    ],
    "monitors": [],
    "extensions": [],
    "meta": {"semver": "3.0.0", "vm": "0.2.0", "agent": "ScratchBridge fixture"},
}

destination = Path(__file__).with_name("tiny.sb3")
with ZipFile(destination, "w", ZIP_DEFLATED) as archive:
    archive.writestr("project.json", json.dumps(project, separators=(",", ":")))
print(f"Created {destination}")
