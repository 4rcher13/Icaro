from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
from src.core.editor_context import clear_editor_context, update_editor_context

app = FastAPI()

# CORS restringido a clientes locales explícitos (sin origen "null")
_LOCAL_ORIGINS = [
    "http://127.0.0.1:8000",
    "http://localhost:8000",
    "vscode-webview://",
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_LOCAL_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)


def _dump_model(model: BaseModel) -> dict:
    """Serializa modelos Pydantic de forma compatible con v1 y v2."""
    if hasattr(model, "model_dump"):
        return model.model_dump()
    return model.dict()


class Selection(BaseModel):
    startLine: int
    startCharacter: int
    endLine: int
    endCharacter: int
    text: str


class Context(BaseModel):
    fileName: str
    language: str
    code: str
    selection: Optional[Selection] = None
    timestamp: str
    windowId: Optional[str] = None
    sequence: Optional[int] = None


@app.get("/status")
def get_status():
    """Endpoint de salud para que la extensión de VS Code verifique la conexión."""
    return {"status": "ok", "app": "Icaro Core Server"}


@app.post("/context")
def receive_context(ctx: Context):
    # Guardar en memoria de forma thread-safe evitando actualizaciones obsoletas
    payload = _dump_model(ctx)
    accepted = update_editor_context(
        payload,
        window_id=ctx.windowId,
        sequence=ctx.sequence,
    )
    return {
        "message": "Context received" if accepted else "Stale context ignored",
        "accepted": accepted,
        "file": ctx.fileName,
        "stats": {
            "language": ctx.language,
            "code_length": len(ctx.code),
            "has_selection": ctx.selection is not None and len(ctx.selection.text) > 0
        }
    }


@app.delete("/context")
def delete_context(
    windowId: Optional[str] = Query(default=None),
    sequence: Optional[int] = Query(default=None),
):
    """Limpia el contexto del editor cuando no hay archivo activo o es sensible."""
    cleared = clear_editor_context(window_id=windowId, sequence=sequence)
    return {
        "message": "Context cleared" if cleared else "Context not cleared",
        "cleared": cleared,
    }

