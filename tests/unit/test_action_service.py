"""
Tests unitarios para src/services/action_service.py
"""

import pytest
from unittest.mock import MagicMock, patch
from src.services.action_service import ActionService


@pytest.fixture
def mock_app_scanner():
    scanner = MagicMock()
    scanner.ejecutar_programa.return_value = "Abriendo Spotify."
    scanner.escanear_aplicaciones.return_value = {"App1": "path1", "App2": "path2"}
    return scanner


@pytest.mark.unit
def test_action_service_abrir_aplicacion(mock_app_scanner):
    service = ActionService(app_scanner=mock_app_scanner)
    
    config = {"intent": "abrir_aplicacion", "target": "spotify"}
    res = service.execute(config)
    
    assert res == "Abriendo Spotify."
    mock_app_scanner.ejecutar_programa.assert_called_once_with("spotify")


@pytest.mark.unit
def test_action_service_actualizar_programas(mock_app_scanner):
    service = ActionService(app_scanner=mock_app_scanner)
    
    config = {"intent": "actualizar_programas"}
    res = service.execute(config)
    
    assert "Catálogo actualizado" in res
    assert "2 programas" in res
    mock_app_scanner.escanear_aplicaciones.assert_called_once()


@pytest.mark.unit
def test_action_service_sin_target():
    service = ActionService()
    res = service._abrir_aplicacion("")
    assert "Sin aplicación destino" in res


@pytest.mark.unit
def test_action_service_blocks_shell_injection(mock_app_scanner):
    service = ActionService(app_scanner=mock_app_scanner)
    res = service._abrir_aplicacion("notepad && dir")
    assert "Acceso denegado" in res
    mock_app_scanner.ejecutar_programa.assert_not_called()
