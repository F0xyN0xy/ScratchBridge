# ScratchBridge

A Scratch 3 (.sb3) translator with a Python-to-Scratch visual preview and an early playable 2D runtime.

The two directions have different contracts:

- `.sb3` to Python/game exports a documented subset into organized Python source and assets.
- Python to Scratch preview parses a restricted Python grammar and renders Scratch-style blocks in HTML. It does not export .sb3 files.

## Quick start

Requires Python 3.11 or newer.

    py -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -e ".[dev,runtime]"
    pytest

Create a tiny sample project and translate it:

    python examples/scratch/make_tiny_sb3.py
    scratchbridge sb3-to-python examples/scratch/tiny.sb3 --out output.py

Export a playable starter project:

    scratchbridge sb3-to-game examples/scratch/tiny.sb3
    cd imported-games\tiny
    python main.py

The game window requires Pygame. If you installed only the development dependencies, install it with:

    python -m pip install pygame

Preview Python as Scratch blocks:

    scratchbridge python-to-preview examples/python/demo.py --out blocks-preview.html
    Start-Process .\blocks-preview.html

If the CLI is not installed yet, use python -m scratchbridge.cli after installing the package.

## Architecture

- src/scratchbridge/sb3/loader.py reads ZIP metadata and assets without extracting archive paths.
- src/scratchbridge/sb3/graph.py resolves Scratch block IDs, next pointers, input tuples and substacks.
- src/scratchbridge/transpilers/python.py generates Python for the supported opcode subset.
- src/scratchbridge/exporter.py creates the game bundle, sprite modules, copied assets and diagnostics.
- src/scratchbridge/runtime.py provides the small Pygame runtime and runtime error catcher.
- src/scratchbridge/preview/python_parser.py uses Python's AST; it never evaluates submitted source.
- web/preview-template.html renders generated scratchblocks syntax using scratchblocks.

## Current playable subset

| Scratch feature | Runtime behavior |
| --- | --- |
| event_whenflagclicked | Starts every green-flag script for a sprite concurrently |
| motion_movesteps, motion_turnright, motion_turnleft | Movement and rotation |
| motion_gotoxy, motion_goto, motion_changexby, motion_changeyby | Position changes and following a named sprite |
| motion_xposition, motion_yposition | Position reporters |
| looks_say | Displays a simple speech label |
| looks_setsizeto, looks_changesizeby | Changes rendered sprite size |
| looks_switchcostumeto | Selects a loaded costume by name |
| looks_hide, looks_show | Visibility |
| control_wait | Pauses a script |
| control_repeat, control_forever, control_repeat_until | Loop execution with frame yields |
| control_if, control_if_else | Conditional execution |
| control_stop | Stops one script or all scripts |
| procedures_call / procedures_definition | No-argument custom procedures |
| data_setvariableto, data_changevariableby, data_variable | Declared scalar variables |
| arithmetic, comparison, boolean and random reporters | Basic expression evaluation |
| sensing_keypressed | Keyboard polling |
| sensing_touchingobject | Approximate circular collision between named sprites |

The runtime opens a 480×360 Pygame window, draws copied raster costumes, uses a simple circle if a costume cannot be loaded, and draws the first stage backdrop when it is a supported raster format.

## Failure catcher and diagnostics

The exporter does not silently discard unsupported statements:

- Every detected translation limitation is written to diagnostics.json and manifest.json.
- Unsupported statements remain as explicit sprite.unsupported(...) calls in generated source.
- Unsupported reporter values use a safe placeholder and are recorded in diagnostics.
- Runtime script exceptions are caught per script so one failed script does not close the game window.
- Asset loading errors and script errors are shown as a warning count and written to runtime-errors.log when the game closes.

Check diagnostics.json before relying on a converted project. A successful export means the bundle was generated, not that every Scratch behavior was translated.

## Limitations

This is an early runtime, not a complete Scratch VM:

- All green-flag scripts on each sprite run concurrently. Non-green-flag hats, including clone-start scripts, are not run.
- Stage scripts are reported but not run.
- PNG, JPG, JPEG, BMP and GIF costumes/backdrops are supported for basic rendering. SVG costumes are preserved but not rendered; costume switching only selects successfully loaded costumes.
- Sounds are copied but not played. Clones, clone-start scripts, broadcasts, lists, custom procedures with arguments, extensions, mouse sensing, graphic effects and Scratch-accurate pixel collision/timing are not implemented.
- Stage variables are shared across sprites; local variables are kept per sprite. Full Scratch variable/list semantics are not implemented.
- The Python-to-block preview is a visualization grammar, not a general Python-to-Scratch compiler.
- Scratchblocks is loaded from a pinned CDN version in the generated preview; an internet connection is needed.

## Generated project layout

The sb3-to-game command writes each imported project to `imported-games/<project-name>/` by default. This local folder is gitignored. Each bundle contains main.py, game/runtime.py, game/sprites/, assets/, source/project.json, manifest.json, diagnostics.json and a generated README. It refuses to overwrite a non-empty output directory. Use --out-dir to choose a different location.

## Prior art

- Py2SB3 is a bidirectional Python/Scratch transpiler and a useful reference for Python-facing Scratch APIs and round-trip goals: [Py2SB3](https://github.com/Samuelicjones/Py2SB3)
- Brickwright / sb3-creator demonstrates a shared intermediate representation, multiple generators/readers and explicit unsupported-feature reporting: [sb3-creator](https://github.com/CrispStrobe/sb3-creator)
- scratchblocks renders text-based Scratch syntax in the browser: [scratchblocks](https://github.com/scratchblocks/scratchblocks)

These projects are references, not copied implementation code. Review their licenses and current behavior before adopting source code.

## Roadmap

1. Introduce a normalized intermediate representation and opcode registry.
2. Add clone creation/deletion and clone-start scripts.
3. Add sound playback, SVG rendering, broadcasts and argument-taking custom procedures.
4. Evaluate a cooperative scheduler and a JavaScript runtime backend.
