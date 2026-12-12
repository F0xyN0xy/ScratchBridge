# Architecture

## Data flow

    .sb3 ZIP -> safe loader -> project JSON -> block graph -> Python generator -> game bundle/runtime
    Python source -> Python AST -> restricted preview representation -> scratchblocks text -> browser renderer

The two paths are intentionally separate. The reverse path ends at rendered blocks and has no archive writer.

## Current implementation boundary

The block graph is traversed directly through BlockGraph. A normalized, target-independent IR remains future work. The sb3-to-game exporter writes one translated Python module per sprite, categorized assets, the original project.json, a machine-readable diagnostics report and a small Pygame runtime.

## Runtime model

The current runtime creates one Pygame window and one RuntimeSprite instance per Scratch sprite. Every green-flag script on a sprite runs in its own daemon thread. RuntimeSprite methods synchronize sprite state and briefly yield so forever loops do not monopolize a CPU core. Wait blocks currently sleep inside their script thread; this is not yet a cooperative scheduler. Script exceptions are caught per script; asset and script failures are collected and written to runtime-errors.log when the window closes.

This is a pragmatic first runtime, not a faithful Scratch VM. It does not yet have stage-script execution, broadcasts, clones, clone-start scripts, sound playback, SVG rendering or full Scratch collision/timing semantics.

## Scratch graph traversal

Scratch stores blocks in a dictionary keyed by block ID. Statements are connected through next; C-block bodies are referenced through inputs.SUBSTACK; reporter inputs point to other blocks or primitive shadow values. A traversal must therefore resolve IDs and distinguish stack statements from reporter expressions.

## Correctness and failure policy

Strict translation remains the default for the standalone sb3-to-python command: unsupported blocks raise UnsupportedBlockError.

The sb3-to-game exporter uses diagnostic mode. Unsupported statements are emitted as explicit runtime calls, unsupported reporter values use a safe placeholder, and limitations are recorded in diagnostics.json and manifest.json. The runtime logs skipped blocks and catches exceptions per script. Diagnostic mode allows partial experimentation; it does not claim semantic equivalence.

## Future runtime

A fuller interpreter should model each Scratch script as a cooperative task/fiber. Waits yield to a scheduler; broadcasts enqueue receiver scripts; clones create target instances with copied local state. Avoid modelling forever as a blocking Python loop in a graphical runtime.

## Planned 2D and 3D engine backends

Do not make Scratch block translation depend permanently on Pygame. The next architectural milestone is a normalized, engine-neutral intermediate representation (IR) for scripts, variables, sprites, assets, events and drawing commands. Keep Scratch graph parsing and semantic analysis separate from execution/rendering.

The first backend can remain the current Pygame 2D runtime. A future 3D backend can implement the same runtime-facing operations where semantics match, while adding camera, transforms, meshes, materials, lighting and 3D collision. Python 3D engine candidates should be evaluated separately before choosing one (Panda3D is a reasonable Python-first candidate).

Scratch Pen is a 2D drawing API. Translate its commands first into a vector/line-drawing layer; a 3D backend could optionally place those strokes on a plane or represent them as 3D line geometry. Do not silently interpret ordinary 2D pen strokes as 3D geometry.
