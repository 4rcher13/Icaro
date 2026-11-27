"""
Tests unitarios para src/services/app_scanner.py
"""

import os
import json
import pytest
from unittest.mock import patch, MagicMock
from pathlib import Path
from src.services.app_scanner import AppScannerService, SCAN_BLACKLIST_KEYWORDS


@pytest.fixture
def mock_apps_cache(tmp_path):
    cache_file = tmp_path / "test_apps_cache.json"
    dummy_apps = {
        "Bloc de notas": r"C:\Windows\System32\notepad.exe",
        "Calculadora": "shell:AppsFolder\\Microsoft.WindowsCalculator_8wekyb3d8bbwe!App",
        "Google Chrome": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        "Visual Studio Code": r"C:\Users\User\AppData\Local\Programs\Microsoft VS Code\Code.exe",
        "Spotify": "shell:AppsFolder\\SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify",
        "Arduino IDE": "shell:AppsFolder\\cc.arduino.IDE2"
    }
    with open(cache_file, "w", encoding="utf-8") as f:
        json.dump(dummy_apps, f)
    return cache_file


@pytest.mark.unit
def test_app_scanner_loads_from_cache(mock_apps_cache):
    scanner = AppScannerService(cache_file=mock_apps_cache)
    assert len(scanner.apps) == 6
    assert "Google Chrome" in scanner.apps
    assert "Calculadora" in scanner.apps


@pytest.mark.unit
def test_app_scanner_exact_match(mock_apps_cache):
    scanner = AppScannerService(cache_file=mock_apps_cache)
    res = scanner.buscar_programa("spotify")
    assert res is not None
    assert res[0] == "Spotify"


@pytest.mark.unit
def test_app_scanner_alias_resolution(mock_apps_cache):
    scanner = AppScannerService(cache_file=mock_apps_cache)
    
    # "calc" debería resolver a "Calculadora"
    res_calc = scanner.buscar_programa("calc")
    assert res_calc is not None
    assert res_calc[0] == "Calculadora"

    # "código" o "vscode" debería resolver a "Visual Studio Code"
    res_code = scanner.buscar_programa("código")
    assert res_code is not None
    assert res_code[0] == "Visual Studio Code"

    # "navegador" debería resolver a "Google Chrome"
    res_chrome = scanner.buscar_programa("navegador")
    assert res_chrome is not None
    assert res_chrome[0] == "Google Chrome"


@pytest.mark.unit
def test_app_scanner_fuzzy_matching_and_cleaning(mock_apps_cache):
    scanner = AppScannerService(cache_file=mock_apps_cache)
    
    # Con stopwords: "abre la calculadora por favor" (las stopwords comunes se limpian)
    res = scanner.buscar_programa("abre la calculadora")
    assert res is not None
    assert res[0] == "Calculadora"

    # Con typo ligero
    res_typo = scanner.buscar_programa("calcladora")
    assert res_typo is not None
    assert res_typo[0] == "Calculadora"


@pytest.mark.unit
def test_app_scanner_not_found(mock_apps_cache):
    scanner = AppScannerService(cache_file=mock_apps_cache)
    res = scanner.buscar_programa("programa_totalmente_inexistente_xyz_123")
    assert res is None


@pytest.mark.unit
def test_app_scanner_ejecutar_windows(mock_apps_cache):
    scanner = AppScannerService(cache_file=mock_apps_cache)
    
    with patch("platform.system", return_value="Windows"), \
         patch("os.startfile") as mock_startfile:
        resultado = scanner.ejecutar_programa("bloc de notas")
        assert "Abriendo Bloc de notas" in resultado
        mock_startfile.assert_called_once_with(r"C:\Windows\System32\notepad.exe")


@pytest.mark.unit
def test_app_scanner_blacklist_filter():
    assert "uninstall" in SCAN_BLACKLIST_KEYWORDS
    assert "desinstalar" in SCAN_BLACKLIST_KEYWORDS
    assert "ayuda" in SCAN_BLACKLIST_KEYWORDS
