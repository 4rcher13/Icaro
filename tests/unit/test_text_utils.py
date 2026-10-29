"""
Tests unitarios para src/utils/text_utils.py
"""

import pytest
from src.utils.text_utils import normalize_text


@pytest.mark.unit
def test_normalize_text_empty():
    assert normalize_text("") == ""
    assert normalize_text(None) == ""


@pytest.mark.unit
def test_normalize_text_accents_and_case():
    assert normalize_text("Ícaro") == "icaro"
    assert normalize_text("Canción Épica") == "cancion epica"
    assert normalize_text("  ÁÉÍÓÚ  ") == "aeiou"


@pytest.mark.unit
def test_normalize_text_punctuation_and_spaces():
    assert normalize_text("¿Qué hora es?") == "¿que hora es?"
    assert normalize_text("  sube   volumen  ") == "sube   volumen"
