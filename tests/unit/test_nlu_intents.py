"""
Tests unitarios para src/core/nlu/intents.py
"""

import pytest
from src.core.nlu.intents import local_fallback


@pytest.mark.unit
def test_local_fallback_hora_fecha():
    res_hora = local_fallback("dame la hora")
    assert res_hora is not None
    assert res_hora["intent"] == "dar_hora_fecha"
    assert res_hora["target"] == "hora"

    res_fecha = local_fallback("qué día es hoy")
    assert res_fecha is not None
    assert res_fecha["intent"] == "dar_hora_fecha"
    assert res_fecha["target"] == "fecha"


@pytest.mark.unit
def test_local_fallback_volumen():
    res_subir = local_fallback("sube el volumen")
    assert res_subir["intent"] == "control_volumen"
    assert res_subir["target"] == "subir"

    res_bajar = local_fallback("baja volumen")
    assert res_bajar["intent"] == "control_volumen"
    assert res_bajar["target"] == "bajar"

    res_silencio = local_fallback("silencio")
    assert res_silencio["intent"] == "control_volumen"
    assert res_silencio["target"] == "silenciar"


@pytest.mark.unit
def test_local_fallback_aplicaciones():
    res_calc = local_fallback("abre la calculadora")
    assert res_calc["intent"] == "abrir_aplicacion"
    assert res_calc["target"] == "calculadora"

    res_note = local_fallback("bloc de notas")
    assert res_note["intent"] == "abrir_aplicacion"
    assert res_note["target"] == "notepad"

    res_inicia = local_fallback("inicia spotify")
    assert res_inicia["intent"] == "abrir_aplicacion"
    assert res_inicia["target"] == "spotify"


@pytest.mark.unit
def test_local_fallback_actualizar_programas():
    res_actualiza = local_fallback("actualizar programas")
    assert res_actualiza is not None
    assert res_actualiza["intent"] == "actualizar_programas"


@pytest.mark.unit
def test_local_fallback_dynamic_youtube_and_google():
    res_yt = local_fallback("pon musica de queen")
    assert res_yt["intent"] == "reproducir_youtube"
    assert "queen" in res_yt["target"]

    res_g = local_fallback("busca en google tutorial de python")
    assert res_g["intent"] == "buscar_google"
    assert "python" in res_g["target"]


@pytest.mark.unit
def test_local_fallback_unknown():
    res = local_fallback("explícame la física cuántica")
    assert res is None


@pytest.mark.unit
def test_local_fallback_word_boundaries_and_clean_extraction():
    # "ahora" no debe coincidir con "hora"; "ciclismo" no debe coincidir con "clic"
    assert local_fallback("ahora mismo no se") is None
    assert local_fallback("me gusta el ciclismo") is None

    # "lanzar excel" no debe truncarse a "r excel"
    res_lanzar = local_fallback("lanzar excel")
    assert res_lanzar is not None
    assert res_lanzar["intent"] == "abrir_aplicacion"
    assert res_lanzar["target"] == "excel"

    # "en" no debe corromper palabras como "tren"
    res_yt = local_fallback("pon tren en youtube")
    assert res_yt is not None
    assert res_yt["intent"] == "reproducir_youtube"
    assert res_yt["target"] == "tren"


@pytest.mark.unit
def test_local_fallback_cache_immutability():
    first = local_fallback("dame la hora")
    assert first is not None
    first["target"] = "mutado"
    second = local_fallback("dame la hora")
    assert second is not None
    assert second["target"] == "hora"
