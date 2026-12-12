# Supported blocks and limitations

## Scratch to Python

| Opcode | Support |
|---|---|
| event_whenflagclicked | Supported as script entry |
| motion_movesteps | Supported |
| motion_turnright | Supported |
| motion_turnleft | Supported |
| looks_say | Supported as console output |
| control_repeat | Supported |
| control_forever | Supported |
| data_setvariableto | Supported for declared sprite/stage variables |
| data_changevariableby | Supported for declared sprite/stage variables |
| data_variable | Supported for declared sprite/stage variables |
| operator_add, operator_subtract, operator_multiply, operator_divide | Supported as reporters |
| Other blocks/reporters | Explicitly unsupported |

## Python to block preview

Supported: move(number), turn(number), say(value), print(value), simple variable assignments, +=, for _ in range(number), and while True. Only top-level main and when_green_flag_clicked functions are accepted.

This is a visualization grammar, not arbitrary Python compilation.
