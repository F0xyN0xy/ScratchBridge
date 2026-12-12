import json
from zipfile import ZipFile

import pytest

from scratchbridge.sb3.loader import SB3LoadError, load_sb3


def test_loads_project_and_assets(tmp_path):
    path = tmp_path / "tiny.sb3"
    project = {"targets": [{"name": "Sprite1", "blocks": {}}]}
    with ZipFile(path, "w") as archive:
        archive.writestr("project.json", json.dumps(project))
        archive.writestr("costume.svg", "<svg/>")
    loaded = load_sb3(path)
    assert loaded.targets[0]["name"] == "Sprite1"
    assert loaded.assets["costume.svg"] == b"<svg/>"


def test_rejects_missing_project_json(tmp_path):
    path = tmp_path / "bad.sb3"
    with ZipFile(path, "w") as archive:
        archive.writestr("asset.svg", "<svg/>")
    with pytest.raises(SB3LoadError, match="project.json"):
        load_sb3(path)
