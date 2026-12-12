from pathlib import Path
import threading

import pytest

from scratchbridge.runtime import RuntimeSprite, ScriptStop


def _sprite(name, local_variables, stage_variables, stage_lock, stop_event):
    return RuntimeSprite(
        name=name,
        info={"name": name, "variables": local_variables, "costumes": []},
        root=Path("."),
        pygame=None,
        errors=[],
        shared_stage_variables=stage_variables,
        shared_variable_lock=stage_lock,
        stop_event=stop_event,
    )


def test_stage_variables_are_shared_but_sprite_variables_are_local():
    stage_variables = {"Score": 24}
    stage_lock = threading.RLock()
    stop_event = threading.Event()
    player = _sprite("Player", {"velocity": 0}, stage_variables, stage_lock, stop_event)
    spikes = _sprite("Spikes", {}, stage_variables, stage_lock, stop_event)

    spikes.change_stage_variable("Score", 1)
    player.set_sprite_variable("velocity", -3)

    assert player.get_stage_variable("Score") == 25
    assert spikes.get_stage_variable("Score") == 25
    assert player.get_sprite_variable("velocity") == -3
    assert spikes.get_sprite_variable("velocity") == 0


def test_stop_all_interrupts_waiting_scripts():
    stage_lock = threading.RLock()
    stop_event = threading.Event()
    sprite = _sprite("Player", {}, {}, stage_lock, stop_event)

    with pytest.raises(ScriptStop):
        sprite.stop_all()
    with pytest.raises(ScriptStop):
        sprite.wait(10)
