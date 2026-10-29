"""
Tests unitarios para src/services/execution_service.py
"""

import pytest
from unittest.mock import MagicMock
from src.services.execution_service import ExecutionService


@pytest.mark.unit
def test_execution_service_empty_plan():
    svc = ExecutionService(action_service=MagicMock())
    result = svc.execute_plan([])
    assert "No se pudo generar un plan" in result


@pytest.mark.unit
def test_execution_service_single_step():
    mock_action = MagicMock()
    mock_action.execute.return_value = "Son las 10:00 AM"

    svc = ExecutionService(action_service=mock_action)
    plan = [{"intent": "dar_hora_fecha", "target": "hora"}]

    res = svc.execute_plan(plan)
    assert res == "Son las 10:00 AM"
    mock_action.execute.assert_called_once_with({"intent": "dar_hora_fecha", "target": "hora"})


@pytest.mark.unit
def test_execution_service_multiple_steps():
    mock_action = MagicMock()
    mock_action.execute.side_effect = ["Buscando en Google.", "Abriendo Notepad."]

    svc = ExecutionService(action_service=mock_action)
    plan = [
        {"intent": "buscar_google", "target": "python"},
        {"intent": "abrir_aplicacion", "target": "notepad"}
    ]

    res = svc.execute_plan(plan)
    assert "He completado las tareas solicitadas" in res
    assert "Buscando en Google." in res
    assert "Abriendo Notepad." in res


@pytest.mark.unit
def test_execution_service_handles_action_error():
    mock_action = MagicMock()
    mock_action.execute.side_effect = Exception("Fallo de proceso")

    svc = ExecutionService(action_service=mock_action)
    plan = [{"intent": "abrir_aplicacion", "target": "forbidden"}]

    res = svc.execute_plan(plan)
    assert "Error ejecutando paso" in res
