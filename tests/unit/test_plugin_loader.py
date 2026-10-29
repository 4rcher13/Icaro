"""
Tests unitarios para src/core/plugin_loader.py
"""

import os
import pytest
from src.core.plugin_loader import PluginLoader, BasePlugin


class DummyPlugin(BasePlugin):
    name = "TestDummy"
    def initialize(self):
        self.initialized = True
    def execute(self, context):
        return f"OK: {context.get('msg', '')}"


@pytest.mark.unit
def test_base_plugin_defaults():
    plugin = BasePlugin()
    assert plugin.name == "UnnamedPlugin"
    assert plugin.execute({}) == ""


@pytest.mark.unit
def test_plugin_loader_load_markdown(tmp_path):
    skills_dir = tmp_path / "skills"
    skills_dir.mkdir()

    md_file = skills_dir / "my_skill.md"
    md_file.write_text("Conocimiento de prueba para el asistente", encoding="utf-8")

    loader = PluginLoader(skills_dir=str(skills_dir))
    loader.skills_dir = str(skills_dir)
    loader.load_all()

    context = loader.get_context_injection()
    assert "Conocimiento de prueba" in context
    assert len(loader.semantic_knowledge) == 1


@pytest.mark.unit
def test_plugin_loader_load_python(tmp_path):
    skills_dir = tmp_path / "skills"
    skills_dir.mkdir()

    py_file = skills_dir / "custom_plugin.py"
    py_code = """\
from src.core.plugin_loader import BasePlugin

class CustomTestPlugin(BasePlugin):
    name = "CustomTest"
    def initialize(self):
        self.active = True
"""
    py_file.write_text(py_code, encoding="utf-8")

    loader = PluginLoader(skills_dir=str(skills_dir))
    loader.skills_dir = str(skills_dir)
    loader.load_all()

    assert "CustomTest" in loader.plugins
    assert loader.plugins["CustomTest"].active is True
