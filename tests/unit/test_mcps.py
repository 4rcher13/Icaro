"""
Tests unitarios para los MCPs en src/mcps/
"""

import pytest
from unittest.mock import MagicMock, patch
from src.mcps.sequential_thinking import SequentialThinkingMCP
from src.mcps.cybersecurity_mcp import CybersecurityMCP
from src.mcps.obsidian_mcp import ObsidianMCP
from src.mcps.github_mcp import GitHubMCP
from src.mcps.gemini_mcp import GeminiMCP


@pytest.mark.unit
def test_sequential_thinking_mcp():
    mcp = SequentialThinkingMCP()
    mcp.record_step("Paso 1: Analizar", 1, 3)

    assert mcp.step_count == 1
    cot = mcp.get_chain_of_thought()
    assert "Paso 1: Analizar" in cot

    mcp.clear()
    assert mcp.step_count == 0


@pytest.mark.unit
def test_cybersecurity_mcp_owasp():
    mcp = CybersecurityMCP()
    res = mcp.get_security_best_practice("cómo prevenir inyeccion sql")
    assert res is not None
    assert "Usa consultas parametrizadas" in res

    assert mcp.get_security_best_practice("pregunta completamente irrelevante") is None


@pytest.mark.unit
@patch("requests.get")
def test_cybersecurity_mcp_search_cve(mock_get):
    mock_resp = MagicMock()
    mock_resp.ok = True
    mock_resp.json.return_value = {
        "vulnerabilities": [{
            "cve": {
                "descriptions": [{"lang": "en", "value": "Sample CVE description"}],
                "metrics": {"cvssMetricV31": [{"cvssData": {"baseScore": "9.8"}}]}
            }
        }]
    }
    mock_get.return_value = mock_resp

    mcp = CybersecurityMCP()
    mcp.enabled = True
    res = mcp.search_cve("CVE-2023-1234")
    assert "9.8" in res
    assert "Sample CVE description" in res


@pytest.mark.unit
def test_obsidian_mcp_local(tmp_path):
    vault = tmp_path / "vault"
    vault.mkdir()
    (vault / "note1.md").write_text("Contenido de nota 1 sobre ciberseguridad", encoding="utf-8")

    mcp = ObsidianMCP(vault_path=str(vault))
    assert mcp.enabled is True

    search_res = mcp.search_notes("ciberseguridad")
    assert search_res is not None
    assert "note1.md" in search_res or "Contenido de nota 1" in search_res

    created = mcp.create_or_append_note("nueva_nota", "contenido nuevo")
    assert created is True


@pytest.mark.unit
@patch("requests.Session.get")
def test_github_mcp_list_repos(mock_get):
    mock_resp = MagicMock()
    mock_resp.ok = True
    mock_resp.json.return_value = [{"full_name": "owner/repo"}]
    mock_get.return_value = mock_resp

    mcp = GitHubMCP(token="fake_token")
    repos = mcp.list_repos("owner")
    assert len(repos) == 1
    assert repos[0] == "owner/repo"


@pytest.mark.unit
def test_gemini_mcp_search_documentation():
    mcp = GeminiMCP()
    mcp.enabled = False
    assert mcp.search_documentation("generate_content") is None
