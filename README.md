# ScratchBridge

A small, extensible Scratch 3 (.sb3) translator and code-to-Scratch visual preview.

The two directions have different contracts:
- .sb3 to Python reads the archive and translates a documented subset.
- Python to Scratch preview parses Python syntax and renders scratchblocks in HTML. It deliberately does not export .sb3.

## Quick start

Requires Python 3.11 or newer.

    py -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -e ".[dev]"
    pytest

Create a tiny sample project and translate it:

    python examples/scratch/make_tiny_sb3.py
    scratchbridge sb3-to-python examples/scratch/tiny.sb3 --out output.py

Export an organized source bundle with separate sprite modules and asset folders:

    scratchbridge sb3-to-game examples/scratch/tiny.sb3 --out-dir converted-game

Preview Python as Scratch blocks:

    scratchbridge python-to-preview examples/python/demo.py --out blocks-preview.html
    Start-Process .\blocks-preview.html

If the CLI is not installed yet, use python -m scratchbridge.cli after installing the package.

## Architecture

- src/scratchbridge/sb3/loader.py reads ZIP metadata and assets without extracting archive paths.
- src/scratchbridge/sb3/graph.py resolves Scratch block IDs, next pointers, input tuples and substacks.
- src/scratchbridge/transpilers/python.py generates readable Python for supported opcodes.
- src/scratchbridge/preview/python_parser.py uses Python's AST; it never evaluates submitted source.
- web/preview-template.html renders generated scratchblocks syntax using scratchblocks.

## First supported subset

| Scratch feature | Current behavior |
|---|---|
| event_whenflagclicked | Python entry function |
| motion_movesteps | move(steps) |
| motion_turnright / motion_turnleft | turn(degrees) |
| looks_say | say(message), currently console output |
| control_repeat | Python for loop |
| control_forever | Python while True |
| data_setvariableto / data_changevariableby | Python assignments |
| arithmetic and comparison reporters | Python expressions |

Generated helper functions print logical actions. They do not move a graphical sprite. This is not yet a Scratch VM.

## Limitations

- Only one green-flag script per sprite is supported; multiple scripts require Scratch concurrency.
- Unsupported event hats and opcodes fail loudly rather than being silently dropped.
- Broadcasts, waits, clones, custom procedures, lists, sounds, costumes, extensions and Scratch concurrency are not implemented yet.
- The reverse preview supports only the grammar documented by its parser. It is not a general Python-to-Scratch compiler.
- Scratchblocks is loaded from a pinned CDN version in the generated preview; an internet connection is needed.
- The source-bundle exporter copies costumes, backdrops and sounds into categorized asset folders and preserves project.json under source/.
- The source-bundle exporter creates one Python module per sprite, but scripts are not scheduled concurrently and the bundle is not playable yet.

## Generated source bundle\n\nThe sb3-to-game command creates a project layout with main.py, game/sprites/, assets/, source/project.json, manifest.json and a generated README. It refuses to overwrite a non-empty output directory. This is an organized source export, not a game engine; Scratch concurrency and graphical rendering remain future work.\n\n## Prior art

- Py2SB3 is a bidirectional Python/Scratch transpiler and a useful reference for Python-facing Scratch APIs and round-trip goals: https://github.com/Samuelicjones/Py2SB3
- Brickwright / sb3-creator demonstrates a shared intermediate representation, multiple generators/readers and explicit unsupported-feature reporting: https://github.com/CrispStrobe/sb3-creator
- scratchblocks renders text-based Scratch syntax in the browser: https://github.com/scratchblocks/scratchblocks

These projects are references, not copied implementation code. Review their licenses and current behavior before adopting source code.

## Roadmap

1. Add comprehensive graph/IR tests and an opcode registry.
2. Add events, variables, lists, broadcasts and custom procedures.
3. Add cooperative scheduling and a sprite runtime.
4. Add JavaScript generation and a local web application.
5. Add explicit diagnostics and a machine-readable support matrix.
