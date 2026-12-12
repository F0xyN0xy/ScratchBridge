# Supported blocks and limitations

## Scratch to Python / runtime

| Opcode | Support |
| --- | --- |
| event_whenflagclicked | All green-flag scripts per sprite start concurrently |
| motion_movesteps, motion_turnright, motion_turnleft | Basic movement and rotation |
| motion_gotoxy, motion_goto, motion_changexby, motion_changeyby | Position changes and following a named sprite |
| motion_xposition, motion_yposition | Position reporters |
| looks_say | Displays a basic speech label |
| looks_setsizeto, looks_changesizeby | Changes rendered sprite size |
| looks_switchcostumeto | Selects a loaded costume by name |
| looks_hide, looks_show | Visibility |
| looks_cleargraphiceffects | No-op; graphic effects are not rendered |
| control_wait | Pauses the sprite script |
| control_repeat, control_forever, control_repeat_until | Supported with a small frame yield |
| control_if, control_if_else | Supported |
| control_stop | Stops one script or all scripts |
| procedures_call / procedures_definition | No-argument custom procedures |
| data_setvariableto, data_changevariableby, data_variable | Declared scalar variables |
| operator_add, operator_subtract, operator_multiply, operator_divide | Numeric reporters |
| operator_gt, operator_lt, operator_equals | Comparison reporters |
| operator_and, operator_or, operator_not | Boolean reporters |
| operator_random | Integer random reporter |
| sensing_keypressed | Keyboard polling |
| sensing_touchingobject | Approximate circular collision between named sprites |
| Other statements/reporters | Explicitly reported; statement becomes a runtime warning and reporter uses a placeholder |

## Runtime limitations

- Green-flag scripts on the same sprite run concurrently. Non-green-flag hats, including clone-start scripts, are still reported.
- Stage scripts are reported but not executed.
- Raster PNG, JPG, JPEG, BMP and GIF costumes/backdrops can be drawn. SVG assets are preserved but not rendered.
- Sounds are copied but not played.
- Clones, clone-start scripts, broadcasts, lists, custom procedures with arguments, extensions, mouse sensing, graphic effects and Scratch-accurate pixel collision/timing are not implemented.
- Stage scalar variables are shared across sprites; full list and monitor semantics are not implemented.

## Python to block preview

Supported: `move(number)`, `turn(number)`, `say(value)`, `print(value)`, simple variable assignments, `+=`, `for _ in range(number)`, and `while True`. Only top-level main and when_green_flag_clicked functions are accepted.

This is a visualization grammar, not arbitrary Python compilation.
