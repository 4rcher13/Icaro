"""
Tests unitarios para src/core/planner.py
"""

import pytest
from unittest.mock import MagicMock
from src.core.planner import TaskPlanner


@pytest.mark.unit
def test_task_planner_disabled_ai():
    mock_ai = MagicMock()
    mock_ai.ia_habilitada = False
    mock_ai.client = None

    planner = TaskPlanner(mock_ai)
    plan = planner.create_plan("busca python y abre vscode")

    assert plan == []


@pytest.mark.unit
def test_task_planner_valid_plan():
    mock_ai = MagicMock()
    mock_ai.ia_habilitada = True
    mock_ai.INTENTS_VALIDOS = ["buscar_google", "abrir_aplicacion", "plan_task"]

    mock_response = MagicMock()
    mock_response.text = '{"steps": [{"intent": "buscar_google", "target": "python"}, {"intent": "abrir_aplicacion", "target": "vscode"}]}'

    mock_ai.client.models.generate_content.return_value = mock_response
    mock_ai._extraer_json.return_value = {
        "steps": [
            {"intent": "buscar_google", "target": "python"},
            {"intent": "abrir_aplicacion", "target": "vscode"}
        ]
    }

    planner = TaskPlanner(mock_ai)
    plan = planner.create_plan("busca python y abre vscode")

    assert len(plan) == 2
    assert plan[0]["intent"] == "buscar_google"
    assert plan[1]["target"] == "vscode"


@pytest.mark.unit
def test_task_planner_error_handling():
    mock_ai = MagicMock()
    mock_ai.ia_habilitada = True
    mock_ai.INTENTS_VALIDOS = ["buscar_google"]
    mock_ai.client.models.generate_content.side_effect = RuntimeError("API error")

    planner = TaskPlanner(mock_ai)
    plan = planner.create_plan("hacer algo")

    assert plan == []
