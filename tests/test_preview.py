import pytest

from scratchbridge.preview.python_parser import PreviewError, PythonToScratch


def test_python_to_scratchblocks_text():
    source = 'def when_green_flag_clicked():\n    move(10)\n    say("Hello")\n    for _ in range(3):\n        turn(15)\n'
    result = PythonToScratch().convert(source)
    assert "when flag clicked" in result
    assert "move (10) steps" in result
    assert "repeat (3)" in result
    assert "turn cw (15) degrees" in result


def test_rejects_unsupported_python():
    with pytest.raises(PreviewError, match="Unsupported Python statement"):
        PythonToScratch().convert("import os\nos.system('whoami')\n")
