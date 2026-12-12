"""Small Pygame runtime used by generated ScratchBridge projects.

Install with: python -m pip install pygame
The runtime intentionally implements only the documented ScratchBridge subset.
"""
from __future__ import annotations

import json
import math
import threading
import time
import traceback
from pathlib import Path
from typing import Any


def _number(value: Any, default: float) -> float:
    try:
        number = float(value)
        return number if math.isfinite(number) else default
    except (TypeError, ValueError):
        return default


class ScriptStop(Exception):
    """Internal signal used to stop one script or all scripts."""

class RuntimeSprite:
    def __init__(
        self, name: str, info: dict[str, Any], root: Path, pygame: Any,
        errors: list[dict[str, str]], shared_stage_variables: dict[str, Any],
        shared_variable_lock: threading.RLock, stop_event: threading.Event,
    ):
        self.name = name
        self.info = info
        self.root = root
        self.pygame = pygame
        self.errors = errors
        self.shared_stage_variables = shared_stage_variables
        self.shared_variable_lock = shared_variable_lock
        self.stop_event = stop_event
        self.local_variables = dict(info.get("variables", {}))
        self.x = _number(info.get("x", 0), 0)
        self.y = _number(info.get("y", 0), 0)
        self.direction = _number(info.get("direction", 90), 90)
        self.size = max(0.01, min(5.0, _number(info.get("size", 100), 100) / 100))
        self.visible = bool(info.get("visible", True))
        self.say_text = ""
        self.costumes: list[Any] = []
        self.costume_names: list[str] = []
        self.costume_index = 0
        self.others: list["RuntimeSprite"] = []
        self.lock = threading.RLock()
        self._reported_unsupported: set[str] = set()
        for item in info.get("costumes", []):
            path = root / item.get("path", "")
            try:
                if path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".bmp", ".gif"}:
                    raise ValueError(f"Unsupported costume image format: {path.suffix or '(unknown)'}")
                self.costumes.append(pygame.image.load(str(path)).convert_alpha())
                self.costume_names.append(str(item.get("name") or path.stem))
            except Exception as exc:
                errors.append({"source": "asset", "sprite": name, "message": f"{path}: {exc}"})

    def move(self, steps: Any) -> None:
        try:
            distance = _number(steps, 0)
            angle = math.radians(self.direction)
            with self.lock:
                self.x += math.sin(angle) * distance
                self.y -= math.cos(angle) * distance
        except (TypeError, ValueError) as exc:
            self.report_error(f"move(): {exc}")
        time.sleep(1 / 120)

    def turn(self, degrees: Any) -> None:
        try:
            with self.lock:
                self.direction = (self.direction + _number(degrees, 0)) % 360
        except (TypeError, ValueError) as exc:
            self.report_error(f"turn(): {exc}")
        time.sleep(1 / 120)

    def say(self, message: Any) -> None:
        with self.lock:
            self.say_text = str(message)
        time.sleep(1 / 120)

    def go_to(self, x: Any, y: Any) -> None:
        with self.lock:
            self.x = _number(x, self.x)
            self.y = _number(y, self.y)
        self.yield_frame()

    def go_to_sprite(self, name: Any) -> None:
        requested = str(name).casefold()
        for other in self.others:
            if other is self or other.name.casefold() != requested:
                continue
            with other.lock:
                target_x, target_y = other.x, other.y
            self.go_to(target_x, target_y)
            return
        self.report_error(f"motion_goto target not found: {name}")

    def change_x(self, amount: Any) -> None:
        with self.lock:
            self.x += _number(amount, 0)
        self.yield_frame()

    def change_y(self, amount: Any) -> None:
        with self.lock:
            self.y += _number(amount, 0)
        self.yield_frame()

    def set_size(self, value: Any) -> None:
        with self.lock:
            self.size = max(0.01, min(5.0, _number(value, 100) / 100))
        self.yield_frame()

    def change_size(self, value: Any) -> None:
        with self.lock:
            self.size = max(0.01, min(5.0, self.size + _number(value, 0) / 100))
        self.yield_frame()

    def switch_costume(self, name: Any) -> None:
        requested = str(name).casefold()
        with self.lock:
            for index, costume_name in enumerate(self.costume_names):
                if costume_name.casefold() == requested:
                    self.costume_index = index
                    break
        self.yield_frame()

    def hide(self) -> None:
        with self.lock:
            self.visible = False

    def show(self) -> None:
        with self.lock:
            self.visible = True

    def clear_effects(self) -> None:
        # Graphic effects are not rendered by the current runtime.
        self.yield_frame()

    def wait(self, seconds: Any) -> None:
        if self.stop_event.wait(max(0.0, min(60.0, _number(seconds, 0)))):
            raise ScriptStop()

    def stop_script(self) -> None:
        raise ScriptStop()

    def stop_all(self) -> None:
        self.stop_event.set()
        raise ScriptStop()

    def key_pressed(self, name: Any) -> bool:
        keys = self.pygame.key.get_pressed()
        key_name = str(name).casefold()
        aliases = {
            "space": self.pygame.K_SPACE,
            "up arrow": self.pygame.K_UP,
            "down arrow": self.pygame.K_DOWN,
            "left arrow": self.pygame.K_LEFT,
            "right arrow": self.pygame.K_RIGHT,
            "enter": self.pygame.K_RETURN,
            "any": None,
        }
        if key_name == "any":
            return any(keys)
        key_code = aliases.get(key_name)
        if key_code is None:
            key_code = getattr(self.pygame, f"K_{key_name}", None)
        return bool(keys[key_code]) if key_code is not None else False

    def touching(self, name: Any) -> bool:
        requested = str(name).casefold()
        if requested in {"_edge_", "edge"}:
            return abs(self.x) >= 240 or abs(self.y) >= 180
        for other in self.others:
            if other is self or other.name.casefold() != requested:
                continue
            with self.lock:
                own_x, own_y = self.x, self.y
                own_radius = self._collision_radius()
            with other.lock:
                other_x, other_y = other.x, other.y
                other_radius = other._collision_radius()
            dx, dy = own_x - other_x, own_y - other_y
            return dx * dx + dy * dy <= (own_radius + other_radius) ** 2
        return False

    def _collision_radius(self) -> float:
        if self.costumes and self.costume_index < len(self.costumes):
            image = self.costumes[self.costume_index]
            return max(image.get_width(), image.get_height()) * self.size * 0.4
        return 18 * self.size

    def get_stage_variable(self, name: str) -> Any:
        with self.shared_variable_lock:
            return self.shared_stage_variables.get(name, 0)

    def set_stage_variable(self, name: str, value: Any) -> None:
        with self.shared_variable_lock:
            self.shared_stage_variables[name] = value

    def change_stage_variable(self, name: str, amount: Any) -> None:
        with self.shared_variable_lock:
            current = _number(self.shared_stage_variables.get(name, 0), 0)
            self.shared_stage_variables[name] = current + _number(amount, 0)

    def get_sprite_variable(self, name: str) -> Any:
        with self.lock:
            return self.local_variables.get(name, 0)

    def set_sprite_variable(self, name: str, value: Any) -> None:
        with self.lock:
            self.local_variables[name] = value

    def change_sprite_variable(self, name: str, amount: Any) -> None:
        with self.lock:
            current = _number(self.local_variables.get(name, 0), 0)
            self.local_variables[name] = current + _number(amount, 0)

    def yield_frame(self) -> None:
        if self.stop_event.is_set():
            raise ScriptStop()
        time.sleep(1 / 120)

    def unsupported(self, opcode: str, block_id: str) -> None:
        key = block_id or opcode
        with self.lock:
            if key in self._reported_unsupported:
                return
            self._reported_unsupported.add(key)
        self.report_error(f"Unsupported block skipped: {opcode} (block {block_id or 'unknown'})")

    def unsupported_value(self, opcode: str, block_id: str) -> int:
        self.unsupported(opcode, block_id)
        return 0

    def report_error(self, message: str) -> None:
        self.errors.append({"source": "script", "sprite": self.name, "message": message})

    def draw(self, surface: Any) -> None:
        with self.lock:
            if not self.visible:
                return
            image = self.costumes[self.costume_index] if self.costumes else None
            x, y, direction, size, say_text = self.x, self.y, self.direction, self.size, self.say_text
        if image is not None:
            width = max(1, int(image.get_width() * size))
            height = max(1, int(image.get_height() * size))
            scaled = self.pygame.transform.smoothscale(image, (width, height))
            rotated = self.pygame.transform.rotate(scaled, direction - 90)
            rect = rotated.get_rect(center=(int(surface.get_width() / 2 + x), int(surface.get_height() / 2 - y)))
            surface.blit(rotated, rect)
        else:
            center = (int(surface.get_width() / 2 + x), int(surface.get_height() / 2 - y))
            self.pygame.draw.circle(surface, (90, 150, 230), center, max(8, int(18 * size)))
        if say_text:
            font = self.pygame.font.Font(None, 24)
            bubble = font.render(say_text[:80], True, (25, 25, 25))
            surface.blit(bubble, (int(surface.get_width() / 2 + x + 20), int(surface.get_height() / 2 - y - 35)))


def run_game(sprite_scripts: dict[str, Any], manifest_path: str = "manifest.json") -> int:
    try:
        import pygame
    except ImportError as exc:
        raise RuntimeError(
            "Pygame is not installed. Run: python -m pip install pygame"
        ) from exc

    root = Path(__file__).resolve().parent.parent
    manifest_file = root / manifest_path
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    errors: list[dict[str, str]] = []
    stage = manifest.get("stage") or {}
    width, height = 480, 360
    pygame.init()
    screen = pygame.display.set_mode((width, height))
    pygame.display.set_caption("ScratchBridge — converted project")
    clock = pygame.time.Clock()
    background = (245, 245, 245)
    backdrop = None
    backdrops = stage.get("costumes", [])
    if backdrops:
        path = root / backdrops[0].get("path", "")
        try:
            if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".bmp", ".gif"}:
                backdrop = pygame.image.load(str(path)).convert()
        except Exception as exc:
            errors.append({"source": "asset", "sprite": "Stage", "message": f"{path}: {exc}"})

    sprites: list[RuntimeSprite] = []
    threads: list[threading.Thread] = []
    shared_stage_variables = dict(stage.get("variables", {}))
    shared_variable_lock = threading.RLock()
    stop_event = threading.Event()
    for item in manifest.get("sprites", []):
        sprite = RuntimeSprite(
            item.get("name", "Sprite"), item, root, pygame, errors,
            shared_stage_variables, shared_variable_lock, stop_event,
        )
        sprites.append(sprite)

    # Resolve cross-sprite references before any script thread can run.
    for sprite in sprites:
        sprite.others = sprites

    for sprite in sprites:
        functions = sprite_scripts.get(sprite.name, [])
        if callable(functions):
            functions = [functions]
        for script_index, function in enumerate(functions):
            thread = threading.Thread(
                target=_run_script,
                args=(function, sprite, errors),
                name=f"scratch-script-{sprite.name}-{script_index + 1}",
                daemon=True,
            )
            thread.start()
            threads.append(thread)

    running = True
    error_font = pygame.font.Font(None, 20)
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
        if backdrop is not None:
            screen.blit(pygame.transform.smoothscale(backdrop, (width, height)), (0, 0))
        else:
            screen.fill(background)
        for sprite in sprites:
            sprite.draw(screen)
        if errors:
            label = error_font.render(f"ScratchBridge warnings/errors: {len(errors)} (see runtime-errors.log)", True, (150, 35, 25))
            screen.blit(label, (8, 8))
        pygame.display.flip()
        clock.tick(60)

    pygame.quit()
    if errors:
        (root / "runtime-errors.log").write_text(
            "\n".join(f"[{e.get('source')}] {e.get('sprite', '')}: {e.get('message')}" for e in errors) + "\n",
            encoding="utf-8",
        )
    return 0


def _run_script(function: Any, sprite: RuntimeSprite, errors: list[dict[str, str]]) -> None:
    try:
        function(sprite)
    except ScriptStop:
        return
    except Exception as exc:
        errors.append({
            "source": "script",
            "sprite": sprite.name,
            "message": f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}",
        })
