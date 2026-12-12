import pytest

from scratchbridge.transpilers.python import PythonTranspiler, UnsupportedBlockError, transpile_target_to_python


def test_non_strict_runtime_mode_marks_unsupported_blocks():
    from scratchbridge.transpilers.python import PythonTranspiler

    target = {
        "name": "Sprite1",
        "blocks": {
            "hat": {"id": "hat", "opcode": "event_whenflagclicked", "next": "mystery", "topLevel": True},
            "mystery": {"id": "mystery", "opcode": "looks_changeeffectby", "next": None},
        },
    }
    transpiler = PythonTranspiler(target, runtime_mode=True, strict=False)
    output = transpiler.emit()

    assert "sprite.unsupported('looks_changeeffectby', 'mystery')" in output
    assert transpiler.diagnostics[0]["code"] == "unsupported_statement"


def test_block_ids_are_recovered_from_block_dictionary_keys():
    target = {
        "name": "Sprite1",
        "blocks": {
            "hat-id": {"opcode": "event_whenflagclicked", "next": "bad-id", "topLevel": True},
            "bad-id": {"opcode": "looks_unknown", "next": None},
        },
    }
    transpiler = PythonTranspiler(target, runtime_mode=True, strict=False)
    output = transpiler.emit()

    assert "sprite.unsupported('looks_unknown', 'bad-id')" in output
    assert transpiler.diagnostics[0]["block_id"] == "bad-id"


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



def test_change_variable_by_coerces_numeric_text_to_number():
    target = {
        "name": "Sprite1",
        "variables": {"var-id": ["velocity", 0]},
        "blocks": {
            "hat": {"id": "hat", "opcode": "event_whenflagclicked", "next": "set", "topLevel": True},
            "set": {
                "id": "set", "opcode": "data_setvariableto", "next": "change",
                "fields": {"VARIABLE": ["velocity", "var-id"]},
                "inputs": {"VALUE": [1, [10, "0"]]},
            },
            "change": {
                "id": "change", "opcode": "data_changevariableby", "next": None,
                "fields": {"VARIABLE": ["velocity", "var-id"]},
                "inputs": {"VALUE": [1, [4, "-1.2"]]},
            },
        },
    }
    output = PythonTranspiler(target, runtime_mode=True, strict=False).emit()

    assert "sprite.change_sprite_variable('velocity', -1.2)" in output
    compile(output, "generated_sprite.py", "exec")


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
    assert "score = 2" in output
    assert "    global score" in output
    assert "    score = _scratchbridge_number(score) + _scratchbridge_number(3)" in output
    compile(output, "generated_variables.py", "exec")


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


def test_translates_motion_looks_wait_and_conditional_blocks():
    target = {
        "name": "Sprite1",
        "blocks": {
            "hat": {"id": "hat", "opcode": "event_whenflagclicked", "next": "go", "topLevel": True},
            "go": {"id": "go", "opcode": "motion_gotoxy", "next": "change", "inputs": {"X": [1, [4, "12"]], "Y": [1, [4, "-8"]]}},
            "change": {"id": "change", "opcode": "motion_changeyby", "next": "size", "inputs": {"DY": [1, [4, "3"]]}},
            "size": {"id": "size", "opcode": "looks_setsizeto", "next": "hide", "inputs": {"SIZE": [1, [4, "150"]]}},
            "hide": {"id": "hide", "opcode": "looks_hide", "next": "wait", "inputs": {}},
            "wait": {"id": "wait", "opcode": "control_wait", "next": "if", "inputs": {"DURATION": [1, [5, "0.1"]]}},
            "if": {"id": "if", "opcode": "control_if", "next": None, "inputs": {"CONDITION": [2, "gt"], "SUBSTACK": [2, "show"]}},
            "gt": {"id": "gt", "opcode": "operator_gt", "next": None, "inputs": {"OPERAND1": [1, [4, "2"]], "OPERAND2": [1, [4, "1"]]}},
            "show": {"id": "show", "opcode": "looks_show", "next": None, "inputs": {}},
        },
    }
    output = PythonTranspiler(target, runtime_mode=True, strict=False).emit()
    assert "sprite.go_to(12, -8)" in output
    assert "sprite.change_y(3)" in output
    assert "sprite.set_size(150)" in output
    assert "sprite.hide()" in output
    assert "sprite.wait(0.1)" in output
    assert "if bool((_scratchbridge_number(2) > _scratchbridge_number(1))):" in output
    assert "sprite.show()" in output
    compile(output, "generated_motion_looks.py", "exec")


def test_translates_boolean_reporters_and_random():
    target = {
        "name": "Sprite1",
        "blocks": {
            "hat": {"id": "hat", "opcode": "event_whenflagclicked", "next": "if", "topLevel": True},
            "if": {"id": "if", "opcode": "control_if", "next": None, "inputs": {"CONDITION": [2, "and"], "SUBSTACK": [2, "move"]}},
            "and": {"id": "and", "opcode": "operator_and", "next": None, "inputs": {"OPERAND1": [2, "not"], "OPERAND2": [2, "gt"]}},
            "not": {"id": "not", "opcode": "operator_not", "next": None, "inputs": {"OPERAND": [2, "lt"]}},
            "lt": {"id": "lt", "opcode": "operator_lt", "next": None, "inputs": {"OPERAND1": [1, [4, "1"]], "OPERAND2": [1, [4, "2"]]}},
            "gt": {"id": "gt", "opcode": "operator_gt", "next": None, "inputs": {"OPERAND1": [1, [4, "4"]], "OPERAND2": [1, [4, "3"]]}},
            "move": {"id": "move", "opcode": "motion_movesteps", "next": None, "inputs": {"STEPS": [1, [4, "10"]]}},
        },
    }
    output = PythonTranspiler(target, runtime_mode=True, strict=False).emit()
    assert "import random" in output
    assert "(bool((not bool((_scratchbridge_number(1) < _scratchbridge_number(2))))) and bool((_scratchbridge_number(4) > _scratchbridge_number(3))))" in output
    compile(output, "generated_conditions.py", "exec")


def test_variable_primitive_inside_comparison_is_translated_as_variable_reference():
    target = {
        "name": "Sprite1",
        "blocks": {
            "hat": {"id": "hat", "opcode": "event_whenflagclicked", "next": "if", "topLevel": True},
            "if": {"id": "if", "opcode": "control_if", "next": None, "inputs": {"CONDITION": [2, "gt"], "SUBSTACK": [2, "move"]}},
            "gt": {"id": "gt", "opcode": "operator_gt", "next": None, "inputs": {"OPERAND1": [3, [12, "Score", "score-id"], [10, ""]], "OPERAND2": [1, [4, "49"]]}},
            "move": {"id": "move", "opcode": "motion_movesteps", "next": None, "inputs": {"STEPS": [1, [4, "10"]]}},
        },
    }
    output = PythonTranspiler(target, {"score-id": ["Score", 0]}, runtime_mode=True, strict=False).emit()
    assert "(_scratchbridge_number(sprite.get_stage_variable('Score')) > _scratchbridge_number(49))" in output
    compile(output, "generated_variable_condition.py", "exec")


def test_runtime_mode_emits_all_green_flag_scripts_for_concurrent_execution():
    target = {
        "name": "Sprite1",
        "variables": {"score-id": ["score", 0]},
        "blocks": {
            "hat1": {"id": "hat1", "opcode": "event_whenflagclicked", "next": "set", "topLevel": True},
            "set": {"id": "set", "opcode": "data_changevariableby", "next": None, "fields": {"VARIABLE": ["score", "score-id"]}, "inputs": {"VALUE": [1, [4, "1"]]}},
            "hat2": {"id": "hat2", "opcode": "event_whenflagclicked", "next": "move", "topLevel": True},
            "move": {"id": "move", "opcode": "motion_movesteps", "next": None, "inputs": {"STEPS": [1, [4, "10"]]}},
        },
    }
    output = PythonTranspiler(target, runtime_mode=True, strict=False).emit()
    assert "def when_green_flag_clicked(sprite):" in output
    assert "def when_green_flag_clicked_2(sprite):" in output
    assert "sprite.change_sprite_variable('score', 1)" in output
    compile(output, "generated_concurrent_scripts.py", "exec")


def test_translates_stop_all():
    target = {
        "name": "Sprite1",
        "blocks": {
            "hat": {"id": "hat", "opcode": "event_whenflagclicked", "next": "stop", "topLevel": True},
            "stop": {"id": "stop", "opcode": "control_stop", "next": None, "fields": {"STOP_OPTION": ["all", None]}},
        },
    }
    output = PythonTranspiler(target, runtime_mode=True, strict=False).emit()
    assert "sprite.stop_all()" in output
    compile(output, "generated_stop.py", "exec")


def test_translates_no_argument_custom_procedure_definition_and_call():
    target = {
        "name": "Sprite1",
        "blocks": {
            "hat": {"id": "hat", "opcode": "event_whenflagclicked", "next": "call", "topLevel": True},
            "call": {"id": "call", "opcode": "procedures_call", "next": None, "mutation": {"proccode": "Reset score"}, "inputs": {}},
            "definition": {"id": "definition", "opcode": "procedures_definition", "topLevel": True, "next": "say", "inputs": {"custom_block": [2, "prototype"]}},
            "prototype": {"id": "prototype", "opcode": "procedures_prototype", "mutation": {"proccode": "Reset score", "argumentids": "[]"}},
            "say": {"id": "say", "opcode": "looks_say", "next": None, "inputs": {"MESSAGE": [1, [10, "reset"]] }},
        },
    }
    output = PythonTranspiler(target, runtime_mode=True, strict=False).emit()
    assert "def _scratch_procedure_Reset_score(sprite):" in output
    assert "_scratch_procedure_Reset_score(sprite)" in output
    compile(output, "generated_procedure.py", "exec")
