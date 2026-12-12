"""Translate a safe Python AST subset into scratchblocks text (never execute it)."""

from __future__ import annotations

import ast


class PreviewError(ValueError):
    pass


class PythonToScratch:
    def convert(self, source: str) -> str:
        try:
            tree = ast.parse(source)
        except SyntaxError as exc:
            raise PreviewError(f"Python syntax error on line {exc.lineno}: {exc.msg}") from exc
        lines: list[str] = []
        for node in tree.body:
            if isinstance(node, ast.FunctionDef):
                has_arguments = any((
                    node.args.args, node.args.posonlyargs, node.args.kwonlyargs,
                    node.args.vararg, node.args.kwarg,
                ))
                if node.name not in {"when_green_flag_clicked", "main"} or has_arguments or node.decorator_list:
                    raise PreviewError("Only undecorated, zero-argument main() and when_green_flag_clicked() functions are supported.")
                lines.append("when flag clicked")
                lines.extend(self._statements(node.body, 1))
            else:
                lines.extend(self._statements([node], 0))
        return "\n".join(lines) + ("\n" if lines else "")

    def _statements(self, nodes: list[ast.stmt], depth: int) -> list[str]:
        result: list[str] = []
        for node in nodes:
            prefix = "    " * depth
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
                call = node.value
                if call.keywords:
                    raise PreviewError("Keyword arguments are not supported in preview calls.")
                if isinstance(call.func, ast.Name) and call.func.id == "move" and len(call.args) == 1:
                    result.append(prefix + f"move ({self._expr(call.args[0])}) steps")
                elif isinstance(call.func, ast.Name) and call.func.id == "turn" and len(call.args) == 1:
                    result.append(prefix + f"turn cw ({self._expr(call.args[0])}) degrees")
                elif isinstance(call.func, ast.Name) and call.func.id in {"say", "print"} and len(call.args) == 1:
                    result.append(prefix + f"say ({self._expr(call.args[0])})")
                else:
                    raise PreviewError("Only move(), turn(), say(), and print() calls are supported.")
            elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                result.append(prefix + f"set [{node.targets[0].id}] to ({self._expr(node.value)})")
            elif isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name) and isinstance(node.op, ast.Add):
                result.append(prefix + f"change [{node.target.id}] by ({self._expr(node.value)})")
            elif (
                isinstance(node, ast.For) and isinstance(node.target, ast.Name) and node.target.id == "_"
                and isinstance(node.iter, ast.Call) and isinstance(node.iter.func, ast.Name)
                and node.iter.func.id == "range" and len(node.iter.args) == 1
                and not node.iter.keywords and not node.orelse
            ):
                result.append(prefix + f"repeat ({self._expr(node.iter.args[0])})")
                result.extend(self._statements(node.body, depth + 1))
            elif isinstance(node, ast.While) and isinstance(node.test, ast.Constant) and node.test.value is True and not node.orelse:
                result.append(prefix + "forever")
                result.extend(self._statements(node.body, depth + 1))
            else:
                raise PreviewError(f"Unsupported Python statement: {type(node).__name__}.")
        return result

    def _expr(self, node: ast.expr) -> str:
        if isinstance(node, ast.Constant) and isinstance(node.value, (str, int, float)) and not isinstance(node.value, bool):
            return str(node.value).replace("\n", " ")
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.BinOp):
            ops = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/"}
            symbol = ops.get(type(node.op))
            if symbol:
                return f"{self._expr(node.left)} {symbol} {self._expr(node.right)}"
        raise PreviewError(f"Unsupported expression: {type(node).__name__}.")
