"""Entry point for the generated source bundle.

Sprite scripts are not run automatically because Scratch concurrency is not implemented.
"""

from game.sprites.sprite1 import when_green_flag_clicked as sprite1_when_green_flag_clicked

SPRITE_SCRIPTS = {
    'Sprite1': sprite1_when_green_flag_clicked,
}

if __name__ == "__main__":
    print("ScratchBridge source bundle; not a playable runtime yet.")
    print("Translated sprites:", ", ".join(SPRITE_SCRIPTS) or "none")
