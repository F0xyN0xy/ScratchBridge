# Adding an opcode

1. Identify the official Scratch opcode and its input/field names from a real project or Scratch VM block definition.
2. Decide whether it is a statement or reporter.
3. For statements, add a branch to PythonTranspiler._emit_statement. Use self.graph.reporter(block, INPUT_NAME, default) for inputs and self.graph.field(block, FIELD_NAME, default) for fields.
4. For reporters, add a branch to PythonTranspiler._expr.
5. Add a minimal fixture and tests for the primitive form, connected reporter form, and malformed/missing input.
6. Update docs/supported-blocks.md and state any semantic differences.

Do not silently skip unknown blocks. If a block requires runtime scheduling or sprite state, implement it in a runtime abstraction rather than emitting a misleading one-line Python equivalent.
