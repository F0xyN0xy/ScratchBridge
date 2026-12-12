# Architecture

## Data flow

    .sb3 ZIP -> safe loader -> project JSON -> block graph -> Python generator
    Python source -> Python AST -> restricted preview representation -> scratchblocks text -> browser renderer

The two paths are intentionally separate. The reverse path ends at rendered blocks and has no archive writer.

## Current implementation boundary

The first slice traverses the Scratch block graph directly through BlockGraph. A normalized, target-independent IR is a planned next step, not yet implemented. The sb3-to-game exporter writes one translated Python module per sprite, categorizes copied assets, preserves project.json, and writes a manifest. This is a source bundle, not a playable game runtime.

## Scratch graph traversal

Scratch stores blocks in a dictionary keyed by block ID. Statements are connected through next; C-block bodies are referenced through inputs.SUBSTACK; reporter inputs point to other blocks or primitive shadow values. A traversal must therefore resolve IDs and distinguish stack statements from reporter expressions.

## Correctness policy

An unsupported opcode raises UnsupportedBlockError. This is preferable to silently dropping behavior. The current generator supports one green-flag script per sprite, plus declared stage/sprite scalar variables. The bundle exporter can package multiple sprites, but it does not schedule their scripts concurrently.

## Future runtime

A future interpreter should model each Scratch script as a cooperative task/fiber. Waits yield to a scheduler; broadcasts enqueue receiver scripts; clones create target instances with copied local state. Do not model forever as a blocking Python loop in a graphical runtime.
