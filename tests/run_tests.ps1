# Script para ejecutar tests con opciones
param(
    [ValidateSet("all", "unit", "integration", "security", "performance", "coverage")]
    [string]$Type = "all"
)

$rootDir = Split-Path -Parent $PSScriptRoot
$venvPython = Join-Path $rootDir ".venv\Scripts\python.exe"
if (Test-Path $venvPython) {
    $pythonCmd = $venvPython
} else {
    $pythonCmd = "python"
}

Write-Host "🧪 Ejecutando tests ($Type) usando: $pythonCmd" -ForegroundColor Cyan

switch ($Type) {
    "all" {
        & $pythonCmd -m pytest tests/ -v --tb=short
    }
    "unit" {
        & $pythonCmd -m pytest tests/unit/ -v
    }
    "integration" {
        & $pythonCmd -m pytest tests/integration/ -v
    }
    "security" {
        & $pythonCmd -m pytest tests/security/ -v
    }
    "performance" {
        & $pythonCmd -m pytest tests/performance/ -v
    }
    "coverage" {
        & $pythonCmd -m pytest tests/ --cov=src --cov-report=html --cov-report=term-missing
        Write-Host "`n📊 Abrir: htmlcov/index.html" -ForegroundColor Green
    }
}


