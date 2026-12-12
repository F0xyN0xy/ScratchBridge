import pytest

from scratchbridge.transpilers.python import UnsupportedBlockError, transpile_target_to_python


def test_translates_green_flag_and_motion():
    target = {
        "name": "Sprite1",
        "blocks": {
            "hat": {"id": "hat", "opcode": "event_whenflagclicked", "next": "move", "topLevel": True},
            "move": {"id": "move", "opcode": "motion_movesteps", "next": "say", "inputs": {"STEPS": [1, [4, "10"]]}},
            "say": {"id": "say", "opcode": "looks_say", "next": None, "inputs": {"MESSAGE": [1, [10, "Hello"]]}},
        },
    }
    output = transpile_target_to_python(target)
    assert "def when_green_flag_clicked():" in output
    assert "move(10)" in output
    assert 'say("Hello")' in output


def test_translates_repeat_substack_with_nested_indentation():
    target = {
        "name": "Sprite1",
        "blocks": {
            "hat": {"id": "hat", "opcode": "event_whenflagclicked", "next": "repeat", "topLevel": True},
            "repeat": {"id": "repeat", "opcode": "control_repeat", "next": None, "inputs": {"TIMES": [1, [4, "3"]], "SUBSTACK": [2, "move"]}},
            "move": {"id": "move", "opcode": "motion_movesteps", "next": None, "inputs": {"STEPS": [1, [4, "5"]]}},
        },
    }
    output = transpile_target_to_python(target)
    assert "for _ in range(int(3)):" in output
    assert "        move(5)" in output


def test_rejects_multiple_green_flag_scripts_instead_of_running_them_sequentially():
    blocks = {
        "hat1": {"id": "hat1", "opcode": "event_whenflagclicked", "next": None, "topLevel": True},
        "hat2": {"id": "hat2", "opcode": "event_whenflagclicked", "next": None, "topLevel": True},
    }
    with pytest.raises(UnsupportedBlockError, match="concurrency"):
        transpile_target_to_python({"name": "Sprite1", "blocks": blocks})


def test_rejects_unsupported_event_hat():
    blocks = {
        "hat": {"id": "hat", "opcode": "event_whenkeypressed", "next": None, "topLevel": True},
    }
    with pytest.raises(UnsupportedBlockError, match="event hat"):
        transpile_target_to_python({"name": "Sprite1", "blocks": blocks})



def test_initializes_sprite_variables_before_script():
    target = {
        "name": "Sprite1",
        "variables": {"var-id": ["score", 2]},
        "blocks": {
            "hat": {"id": "hat", "opcode": "event_whenflagclicked", "next": "change", "topLevel": True},
            "change": {
                "id": "change", "opcode": "data_changevariableby", "next": None,
                "fields": {"VARIABLE": ["score", "var-id"]},
                "inputs": {"VALUE": [1, [4, "3"]]},
            },
        },
    }
    output = transpile_target_to_python(target)
    assert "    score = 2" in output
    assert "    score += 3" in output


def test_initializes_stage_global_variables():
    target = {
        "name": "Sprite1",
        "blocks": {
            "hat": {"id": "hat", "opcode": "event_whenflagclicked", "next": None, "topLevel": True},
        },
    }
    output = transpile_target_to_python(target, {"global-id": ["lives", 3]})
    assert "lives = 3" in output
    assert "    global lives" in output
