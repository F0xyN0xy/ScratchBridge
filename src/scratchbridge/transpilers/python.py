"""Readable Python generator for a deliberately small Scratch block subset."""

from __future__ import annotations

import json
from typing import Any

from scratchbridge.sb3.graph import BlockGraph


class UnsupportedBlockError(ValueError):
    pass


def _literal(value: Any) -> str:
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if value is None:
        return "None"
    if isinstance(value, bool):
        return "True" if value else "False"
    return str(value)


def _runtime_helpers() -> str:
    return (
        "import random\n\n"
        "def _scratchbridge_number(value):\n"
        "    try:\n"
        "        number = float(value)\n"
        "        return int(number) if number.is_integer() else number\n"
        "    except (TypeError, ValueError):\n"
        "        return 0\n\n"
        "def _scratchbridge_equals(left, right):\n"
        "    try:\n"
        "        return float(left) == float(right)\n"
        "    except (TypeError, ValueError):\n"
        "        return str(left).casefold() == str(right).casefold()\n\n"
    )


class PythonTranspiler:
    def __init__(
        self,
        target: dict[str, Any],
        stage_variables: dict[str, Any] | None = None,
        *,
        runtime_mode: bool = False,
        strict: bool = True,
    ):
        self.graph = BlockGraph(target)
        self.indent = 0
        self.runtime_mode = runtime_mode
        self.strict = strict
        self.diagnostics: list[dict[str, str]] = []
        self._nesting = 0
        self.global_variables = self._read_variables(stage_variables or {})
        self.local_variables = self._read_variables(target.get("variables", {}))
        global_names = {name for name, _ in self.global_variables}
        local_names = {name for name, _ in self.local_variables}
        collision = global_names & local_names
        if collision:
            self._problem("variable_scope_collision", ", ".join(sorted(collision)), None)
        self.known_variables = global_names | local_names
        self.unsupported_variable_name = "_scratchbridge_unsupported_variable"
        suffix = 2
        while self.unsupported_variable_name in self.known_variables:
            self.unsupported_variable_name = f"_scratchbridge_unsupported_variable_{suffix}"
            suffix += 1
        self.procedure_functions: dict[str, str] = {}
        self.procedure_definitions: list[tuple[dict[str, Any], str]] = []
        for definition in self.graph.blocks.values():
            if definition.get("opcode") != "procedures_definition":
                continue
            prototype_id = self.graph.input_value(definition, "custom_block")
            prototype = self.graph.blocks.get(prototype_id) if isinstance(prototype_id, str) else None
            mutation = (prototype or {}).get("mutation") or {}
            proccode = str(mutation.get("proccode") or "")
            try:
                argument_ids = json.loads(mutation.get("argumentids", "[]"))
            except (TypeError, json.JSONDecodeError):
                argument_ids = ["invalid"]
            if not proccode or argument_ids:
                self._problem(
                    "unsupported_procedure_definition",
                    "Only custom procedures without arguments are supported.",
                    definition,
                )
                continue
            function_name = "_scratch_procedure_" + self._identifier(proccode)
            self.procedure_functions[proccode] = function_name
            self.procedure_definitions.append((definition, function_name))

    @staticmethod
    def _read_variables(raw: dict[str, Any]) -> list[tuple[str, Any]]:
        variables: list[tuple[str, Any]] = []
        for value in raw.values():
            if not isinstance(value, list) or len(value) < 2:
                continue
            name, initial = value[0], value[1]
            variables.append((PythonTranspiler._identifier(name), initial))
        return variables

    def _problem(self, code: str, message: str, block: dict[str, Any] | None) -> None:
        item = {
            "code": code,
            "message": message,
            "block_id": str(block.get("id", "")) if block else "",
            "opcode": str(block.get("opcode", "")) if block else "",
        }
        self.diagnostics.append(item)
        if self.strict:
            raise UnsupportedBlockError(message)

    def _require_variable(self, name: Any, block: dict[str, Any] | None = None) -> str:
        identifier = self._identifier(name)
        if identifier not in self.known_variables:
            self._problem("unknown_variable", f"Variable {name!r} is not declared in this sprite or the stage.", block)
            return self.unsupported_variable_name if self.runtime_mode else "unsupported_variable"
        return identifier

    def _variable_scope(self, identifier: str) -> str:
        return "stage" if identifier in {name for name, _ in self.global_variables} else "sprite"

    def _variable_get(self, identifier: str) -> str:
        if not self.runtime_mode:
            return identifier
        scope = self._variable_scope(identifier)
        return f"sprite.get_{scope}_variable({identifier!r})"

    def _variable_set(self, identifier: str, value: str, *, change: bool = False) -> str:
        if not self.runtime_mode:
            if change:
                return f"{identifier} = _scratchbridge_number({identifier}) + _scratchbridge_number({value})"
            return f"{identifier} = {value}"
        scope = self._variable_scope(identifier)
        action = "change" if change else "set"
        return f"sprite.{action}_{scope}_variable({identifier!r}, {value})"

    def emit(self) -> str:
        hats = self.graph.top_level_scripts()
        supported_hats = [hat for hat in hats if hat.get("opcode") == "event_whenflagclicked"]
        for hat in hats:
            if hat.get("opcode") != "event_whenflagclicked":
                self._problem("unsupported_event_hat", f"Unsupported event hat: {hat.get('opcode')}", hat)
        if len(supported_hats) > 1 and self.strict:
            self._problem(
                "multiple_green_flag_scripts",
                "Multiple green-flag scripts require concurrency and are rejected in strict source-only translation.",
                supported_hats[1],
            )
        if not supported_hats:
            return "# No supported green-flag scripts were found.\n"

        variable_names = (
            [name for name, _ in self.global_variables + self.local_variables]
            if not self.runtime_mode else []
        )
        module_variables = (
            list(self.global_variables) + list(self.local_variables)
            if not self.runtime_mode else []
        )

        scripts: list[str] = []
        for definition, function_name in self.procedure_definitions:
            self.indent = 1
            procedure_body = self._emit_chain(self.graph.next_block(definition))
            signature = (
                f"def {function_name}(sprite):"
                if self.runtime_mode else f"def {function_name}():"
            )
            scripts.append(signature + "\n" + "\n".join(procedure_body or [self._line("pass")]))
        for index, hat in enumerate(supported_hats):
            self.indent = 1
            body: list[str] = []
            if variable_names:
                body.append(self._line("global " + ", ".join(variable_names)))
            body.extend(self._emit_chain(self.graph.next_block(hat)))
            function_name = "when_green_flag_clicked" if index == 0 else f"when_green_flag_clicked_{index + 1}"
            signature = (
                f"def {function_name}(sprite):"
                if self.runtime_mode
                else f"def {function_name}():"
            )
            scripts.append(signature + "\n" + "\n".join(body or [self._line("pass")]))

        if self.runtime_mode:
            header = '"""Generated by ScratchBridge. Runs inside the ScratchBridge runtime adapter."""\n\n'
        else:
            header = (
                '"""Generated by ScratchBridge. This is a logical translation, '
                'not a full Scratch runtime."""\n\n'
                "def move(steps):\n"
                '    print(f"move {steps} steps")\n\n'
                "def turn(degrees):\n"
                '    print(f"turn {degrees} degrees")\n\n'
                "def say(message):\n"
                "    print(message)\n\n"
                "def go_to(x, y): pass\n"
            "def go_to_sprite(name): pass\n"
                "def change_x(value): pass\n"
                "def change_y(value): pass\n"
                "def set_size(value): pass\n"
                "def change_size(value): pass\n"
                "def switch_costume(value): pass\n"
                "def hide(): pass\n"
                "def show(): pass\n"
                "def clear_effects(): pass\n"
                "def wait(seconds): pass\n"
            "def stop_all(): pass\n"
            "def stop_script(): pass\n"
                "def get_x(): return 0\n"
                "def get_y(): return 0\n"
                "def key_pressed(key): return False\n"
                "def touching(name): return False\n\n"
            )

        globals_source = "\n".join(
            f"{name} = {_literal(initial)}" for name, initial in module_variables
        )
        if globals_source:
            globals_source += "\n\n"
        result = header + _runtime_helpers() + globals_source + "\n\n".join(scripts) + "\n"
        if not self.runtime_mode:
            result += "\nif __name__ == \"__main__\":\n    when_green_flag_clicked()\n"
        return result

    def _emit_chain(self, block: dict[str, Any] | None) -> list[str]:
        if self._nesting >= 100:
            self._problem(
                "block_nesting_limit",
                "Block nesting exceeds the safety limit of 100 levels.",
                block,
            )
            return []
        self._nesting += 1
        try:
            lines: list[str] = []
            visited: set[str] = set()
            while block is not None:
                block_id = block.get("id")
                if block_id and block_id in visited:
                    self._problem("block_cycle", f"Cycle detected in next-chain at block {block_id}.", block)
                    break
                if block_id:
                    visited.add(block_id)
                lines.extend(self._emit_statement(block))
                block = self.graph.next_block(block)
            return lines
        finally:
            self._nesting -= 1

    def _unsupported_statement(self, block: dict[str, Any], op: str) -> list[str]:
        self._problem("unsupported_statement", f"Unsupported Scratch statement: {op or '<missing opcode>'}", block)
        if not self.runtime_mode:
            return [self._line(f"# UNSUPPORTED: {op}")]
        return [self._line(f"sprite.unsupported({op!r}, {str(block.get('id', ''))!r})")]

    def _emit_statement(self, block: dict[str, Any]) -> list[str]:
        op = block.get("opcode", "")
        if op == "motion_movesteps":
            expr = self._expr(self.graph.reporter(block, "STEPS", 10), block)
            return [self._line(f"sprite.move({expr})" if self.runtime_mode else f"move({expr})")]
        if op in {"motion_turnright", "motion_turnleft"}:
            expr = self._expr(self.graph.reporter(block, "DEGREES", 15), block)
            sign = "" if op.endswith("right") else "-"
            return [self._line(f"sprite.turn({sign}{expr})" if self.runtime_mode else f"turn({sign}{expr})")]
        if op == "motion_gotoxy":
            x = self._expr(self.graph.reporter(block, "X", 0), block)
            y = self._expr(self.graph.reporter(block, "Y", 0), block)
            return [self._line(f"sprite.go_to({x}, {y})" if self.runtime_mode else f"go_to({x}, {y})")]
        if op == "motion_goto":
            menu = self.graph.reporter(block, "TO", None)
            target = self.graph.field(menu, "TO", "_mouse_") if isinstance(menu, dict) else "_mouse_"
            return [self._line(f"sprite.go_to_sprite({_literal(target)})" if self.runtime_mode else f"go_to_sprite({_literal(target)})")]
        if op in {"motion_changexby", "motion_changeyby"}:
            axis = "x" if op.endswith("xby") else "y"
            field = "DX" if axis == "x" else "DY"
            amount = self._expr(self.graph.reporter(block, field, 10), block)
            return [self._line(f"sprite.change_{axis}({amount})" if self.runtime_mode else f"change_{axis}({amount})")]
        if op == "looks_say":
            expr = self._expr(self.graph.reporter(block, "MESSAGE", ""), block)
            return [self._line(f"sprite.say({expr})" if self.runtime_mode else f"say({expr})")]
        if op == "looks_setsizeto":
            size = self._expr(self.graph.reporter(block, "SIZE", 100), block)
            return [self._line(f"sprite.set_size({size})" if self.runtime_mode else f"set_size({size})")]
        if op == "looks_changesizeby":
            size = self._expr(self.graph.reporter(block, "CHANGE", 10), block)
            return [self._line(f"sprite.change_size({size})" if self.runtime_mode else f"change_size({size})")]
        if op == "looks_switchcostumeto":
            costume = self._expr(self.graph.reporter(block, "COSTUME", "costume1"), block)
            return [self._line(f"sprite.switch_costume({costume})" if self.runtime_mode else f"switch_costume({costume})")]
        if op == "looks_hide":
            return [self._line("sprite.hide()" if self.runtime_mode else "hide()")]
        if op == "looks_show":
            return [self._line("sprite.show()" if self.runtime_mode else "show()")]
        if op == "looks_cleargraphiceffects":
            return [self._line("sprite.clear_effects()" if self.runtime_mode else "clear_effects()")]
        if op == "control_wait":
            duration = self._expr(self.graph.reporter(block, "DURATION", 1), block)
            return [self._line(f"sprite.wait({duration})" if self.runtime_mode else f"wait({duration})")]
        if op == "control_stop":
            option = self.graph.field(block, "STOP_OPTION", "this script")
            if option == "all":
                return [self._line("sprite.stop_all()" if self.runtime_mode else "stop_all()")]
            if option == "this script":
                return [self._line("sprite.stop_script()" if self.runtime_mode else "stop_script()")]
            return self._unsupported_statement(block, op)
        if op == "procedures_call":
            proccode = str(block.get("mutation", {}).get("proccode") or "")
            function_name = self.procedure_functions.get(proccode)
            if function_name is None:
                return self._unsupported_statement(block, op)
            call = f"{function_name}(sprite)" if self.runtime_mode else f"{function_name}()"
            return [self._line(call)]
        if op == "data_setvariableto":
            name = self._require_variable(self.graph.field(block, "VARIABLE", "variable"), block)
            expr = self._expr(self.graph.reporter(block, "VALUE", 0), block)
            return [self._line(self._variable_set(name, expr))]
        if op == "data_changevariableby":
            name = self._require_variable(self.graph.field(block, "VARIABLE", "variable"), block)
            expr = self._expr(self.graph.reporter(block, "VALUE", 1), block)
            return [self._line(self._variable_set(name, expr, change=True))]
        if op in {"control_if", "control_if_else"}:
            condition = self._expr(self.graph.reporter(block, "CONDITION", False), block)
            body = [self._line(f"if bool({condition}):")]
            self.indent += 1
            nested = self._emit_chain(self.graph.substack(block, "SUBSTACK"))
            body.extend(nested or [self._line("pass")])
            self.indent -= 1
            if op == "control_if_else":
                body.append(self._line("else:"))
                self.indent += 1
                alternate = self._emit_chain(self.graph.substack(block, "SUBSTACK2"))
                body.extend(alternate or [self._line("pass")])
                self.indent -= 1
            return body
        if op in {"control_repeat", "control_forever", "control_repeat_until"}:
            if op == "control_repeat":
                count = self._expr(self.graph.reporter(block, "TIMES", 10), block)
                statement = f"for _ in range(int({count})):"
            elif op == "control_repeat_until":
                condition = self._expr(self.graph.reporter(block, "CONDITION", False), block)
                statement = f"while not bool({condition}):"
            else:
                statement = "while True:"
            body = [self._line(statement)]
            self.indent += 1
            nested = self._emit_chain(self.graph.substack(block))
            body.extend(nested or [self._line("pass")])
            if self.runtime_mode:
                body.append(self._line("sprite.yield_frame()"))
            self.indent -= 1
            return body
        return self._unsupported_statement(block, op)

    def _expr(self, value: Any, owner: dict[str, Any] | None = None) -> str:
        if isinstance(value, dict):
            op = value.get("opcode", "")
            binary_math = {
                "operator_add": "+", "operator_subtract": "-", "operator_multiply": "*",
                "operator_divide": "/", "operator_gt": ">", "operator_lt": "<",
            }
            if op in binary_math:
                is_math = op in {"operator_add", "operator_subtract", "operator_multiply", "operator_divide"}
                left_key, right_key = ("NUM1", "NUM2") if is_math else ("OPERAND1", "OPERAND2")
                left = self._expr(self.graph.reporter(value, left_key, 0), value)
                right = self._expr(self.graph.reporter(value, right_key, 0), value)
                symbol = binary_math[op]
                return f"(_scratchbridge_number({left}) {symbol} _scratchbridge_number({right}))"
            if op == "operator_equals":
                left = self._expr(self.graph.reporter(value, "OPERAND1", ""), value)
                right = self._expr(self.graph.reporter(value, "OPERAND2", ""), value)
                return f"_scratchbridge_equals({left}, {right})"
            if op in {"operator_and", "operator_or"}:
                left = self._expr(self.graph.reporter(value, "OPERAND1", False), value)
                right = self._expr(self.graph.reporter(value, "OPERAND2", False), value)
                symbol = "and" if op == "operator_and" else "or"
                return f"(bool({left}) {symbol} bool({right}))"
            if op == "operator_not":
                operand = self._expr(self.graph.reporter(value, "OPERAND", False), value)
                return f"(not bool({operand}))"
            if op == "operator_random":
                low = self._expr(self.graph.reporter(value, "FROM", 1), value)
                high = self._expr(self.graph.reporter(value, "TO", 10), value)
                return f"random.randint(int(_scratchbridge_number({low})), int(_scratchbridge_number({high})))"
            if op == "looks_costume":
                return _literal(self.graph.field(value, "COSTUME", "costume1"))
            if op == "data_variable":
                name = self._require_variable(self.graph.field(value, "VARIABLE", "variable"), value)
                return self._variable_get(name)
            if op in {"motion_xposition", "motion_yposition"}:
                axis = "x" if op.endswith("xposition") else "y"
                return f"sprite.{axis}" if self.runtime_mode else f"get_{axis}()"
            if op == "sensing_keypressed":
                menu = self.graph.reporter(value, "KEY_OPTION", None)
                key = self.graph.field(menu, "KEY_OPTION", "space") if isinstance(menu, dict) else "space"
                return f"sprite.key_pressed({_literal(key)})" if self.runtime_mode else f"key_pressed({_literal(key)})"
            if op == "sensing_touchingobject":
                menu = self.graph.reporter(value, "TOUCHINGOBJECTMENU", None)
                name = self.graph.field(menu, "TOUCHINGOBJECTMENU", "_mouse_") if isinstance(menu, dict) else "_mouse_"
                return f"sprite.touching({_literal(name)})" if self.runtime_mode else f"touching({_literal(name)})"
            self._problem("unsupported_reporter", f"Unsupported Scratch reporter: {op}", value)
            return f"sprite.unsupported_value({op!r}, {str(value.get('id', ''))!r})" if self.runtime_mode else "0"
        return _literal(value)

    def _line(self, text: str) -> str:
        return "    " * self.indent + text

    @staticmethod
    def _identifier(name: Any) -> str:
        import keyword
        import re
        candidate = re.sub(r"\W|^(?=\d)", "_", str(name), flags=re.UNICODE) or "variable"
        return f"_{candidate}" if keyword.iskeyword(candidate) else candidate


def transpile_target_to_python(
    target: dict[str, Any],
    stage_variables: dict[str, Any] | None = None,
    *,
    runtime_mode: bool = False,
    strict: bool = True,
) -> str:
    return PythonTranspiler(
        target, stage_variables, runtime_mode=runtime_mode, strict=strict
    ).emit()
