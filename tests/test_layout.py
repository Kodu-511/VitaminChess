from pathlib import Path

import pytest

PACKAGE = Path(__file__).resolve().parent.parent / "chess" / "vitaminchess"


@pytest.mark.parametrize("layer", ["core", "engines", "eval", "arena"])
def test_game_logic_does_not_depend_on_the_ui(layer):
    for source in (PACKAGE / layer).glob("*.py"):
        text = source.read_text(encoding="utf-8")
        assert "pygame" not in text, source.name
        assert "vitaminchess.ui" not in text, source.name


def test_rules_do_not_depend_on_search_or_evaluation():
    for source in (PACKAGE / "core").glob("*.py"):
        text = source.read_text(encoding="utf-8")
        assert "vitaminchess.engines" not in text and "vitaminchess.eval" not in text, source.name
