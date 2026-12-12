"""Command-line entry points for ScratchBridge."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from scratchbridge.exporter import export_python_project
from scratchbridge.preview.python_parser import PreviewError, PythonToScratch
from scratchbridge.sb3.graph import BlockGraph
from scratchbridge.sb3.loader import SB3LoadError, load_sb3
from scratchbridge.transpilers.python import UnsupportedBlockError, transpile_target_to_python


def _sb3_to_python(args: argparse.Namespace) -> int:
    project = load_sb3(args.input)
    targets = project.targets
    if args.sprite:
        targets = [target for target in targets if target.get("name") == args.sprite]
        if not targets:
            raise ValueError(f"Sprite {args.sprite!r} was not found.")

    stage_targets = [target for target in targets if target.get("isStage")]
    stage_scripts = [target for target in stage_targets if BlockGraph(target).top_level_scripts()]
    if stage_scripts:
        raise UnsupportedBlockError("Stage scripts are not supported yet; select a project with sprite-only scripts.")
    stage_variables = stage_targets[0].get("variables", {}) if stage_targets else {}

    script_targets = [
        target for target in targets
        if not target.get("isStage") and BlockGraph(target).top_level_scripts()
    ]
    if not script_targets:
        raise ValueError("No sprite event scripts were found.")
    if len(script_targets) > 1:
        names = ", ".join(str(target.get("name", "Sprite")) for target in script_targets)
        raise UnsupportedBlockError(
            f"Multiple sprites contain scripts ({names}); cross-sprite scheduling is not implemented. "
            "Use --sprite to translate one sprite at a time."
        )

    target = script_targets[0]
    output = f"# Sprite: {target.get('name', 'Sprite')}\n" + transpile_target_to_python(target, stage_variables)
    Path(args.out).write_text(output, encoding="utf-8")
    print(f"Wrote Python translation to {args.out}")
    return 0


def _sb3_to_game(args: argparse.Namespace) -> int:
    project = load_sb3(args.input)
    output_dir = args.out_dir or str(Path("imported-games") / Path(args.input).stem)
    output = export_python_project(project, output_dir)
    diagnostics = json.loads((output / "diagnostics.json").read_text(encoding="utf-8"))
    print(f"Wrote ScratchBridge game bundle to {output}")
    if diagnostics:
        print(f"Warning: {len(diagnostics)} translation diagnostic(s). Review {output / 'diagnostics.json'}")
        for item in diagnostics[:12]:
            target = f" [{item.get('target')}]" if item.get("target") else ""
            print(f"  - {item.get('code')}{target}: {item.get('message')}")
        if len(diagnostics) > 12:
            print(f"  ... and {len(diagnostics) - 12} more; see diagnostics.json")
    else:
        print("No unsupported blocks or script limitations were detected by the current checker.")
    print("Run the generated game with: python " + str(output / "main.py"))
    return 0


def _preview(args: argparse.Namespace) -> int:
    source = Path(args.input).read_text(encoding="utf-8")
    blocks = PythonToScratch().convert(source)
    repo_template = Path(__file__).resolve().parents[2] / "web" / "preview-template.html"
    packaged_template = Path(__file__).resolve().parent / "preview" / "preview-template.html"
    template = repo_template if repo_template.is_file() else packaged_template
    rendered = template.read_text(encoding="utf-8")
    escaped = blocks.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    Path(args.out).write_text(rendered.replace("<!-- SCRATCHBLOCKS_TEXT -->", escaped), encoding="utf-8")
    print(f"Wrote Scratch block preview to {args.out}")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(prog="scratchbridge", description="Translate Scratch 3 projects and preview Python as Scratch blocks.")
    sub = parser.add_subparsers(dest="command", required=True)
    convert = sub.add_parser("sb3-to-python", aliases=["sb3-to-code"], help="Translate supported blocks in an .sb3 project to Python.")
    convert.add_argument("input")
    convert.add_argument("--target", choices=["python"], default="python")
    convert.add_argument("--out", "-o", default="output.py")
    convert.add_argument("--sprite", help="Translate only the named sprite.")
    convert.set_defaults(func=_sb3_to_python)
    bundle = sub.add_parser("sb3-to-game", help="Export an .sb3 project into an organized Python source bundle.")
    bundle.add_argument("input")
    bundle.add_argument("--out-dir", help="Output directory (default: imported-games/<project-name>).")
    bundle.set_defaults(func=_sb3_to_game)
    preview = sub.add_parser("python-to-preview", aliases=["code-to-preview"], help="Render a supported Python subset as Scratch blocks.")
    preview.add_argument("input")
    preview.add_argument("--out", "--render", "-o", dest="out", default="blocks-preview.html")
    preview.set_defaults(func=_preview)
    args = parser.parse_args()
    try:
        raise SystemExit(args.func(args))
    except (SB3LoadError, UnsupportedBlockError, PreviewError, ValueError, OSError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc


if __name__ == "__main__":
    main()
