"""Helpers for traversing Scratch's linked block graph."""

from __future__ import annotations

from typing import Any
import math


class BlockGraph:
    def __init__(self, target: dict[str, Any]):
        self.target = target
        raw_blocks = target.get("blocks", {}) or {}
        # Scratch stores each block ID as the dictionary key; the block object
        # itself does not necessarily contain an "id" property.
        self.blocks: dict[str, dict[str, Any]] = {
            str(block_id): ({**block, "id": str(block.get("id") or block_id)})
            for block_id, block in raw_blocks.items()
            if isinstance(block, dict)
        }

    def field(self, block: dict[str, Any], name: str, default: Any = None) -> Any:
        value = block.get("fields", {}).get(name)
        if isinstance(value, list) and value:
            return value[0]
        return default

    def input_value(self, block: dict[str, Any], name: str) -> Any:
        raw = block.get("inputs", {}).get(name)
        if not isinstance(raw, list) or len(raw) < 2:
            return None
        kind, primary = raw[0], raw[1]
        if kind == 3 and len(raw) > 2:
            if isinstance(primary, str) and primary in self.blocks:
                return primary
            return primary if primary is not None else raw[2]
        return primary

    def reporter(self, block: dict[str, Any], name: str, default: Any = None) -> Any:
        value = self.input_value(block, name)
        if isinstance(value, str) and value in self.blocks:
            return self.blocks[value]
        if value is None:
            return default
        if isinstance(value, list) and len(value) >= 2:
            primitive_type, primitive_value = value[0], value[1]
            if primitive_type in {4, 5, 6, 7, 8}:
                try:
                    number = float(primitive_value)
                    return (int(number) if number.is_integer() else number) if math.isfinite(number) else 0
                except (TypeError, ValueError):
                    return 0
            if primitive_type == 12:
                variable_id = value[2] if len(value) > 2 else None
                return {
                    "opcode": "data_variable",
                    "id": str(variable_id or ""),
                    "fields": {"VARIABLE": [primitive_value, variable_id]},
                }
            return primitive_value
        return value

    def next_block(self, block: dict[str, Any]) -> dict[str, Any] | None:
        block_id = block.get("next")
        return self.blocks.get(block_id) if block_id else None

    def substack(self, block: dict[str, Any], name: str = "SUBSTACK") -> dict[str, Any] | None:
        value = self.input_value(block, name)
        return self.blocks.get(value) if isinstance(value, str) else None

    def top_level_scripts(self) -> list[dict[str, Any]]:
        return [
            block for block in self.blocks.values()
            if block.get("topLevel") and block.get("opcode", "").startswith("event_")
        ]

    def target_name(self) -> str:
        return str(self.target.get("name") or "Sprite")
