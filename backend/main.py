import ast
import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend import db
from backend.modules.dependencies import check_dependencies
from backend.modules.dynamic_tests import run_dynamic_tests
from backend.modules.parser import parse_code
from backend.modules.static_analyzer import analyze_static
from backend.schemas import ModuleResult, ModuleStatus

DB_PATH = os.environ.get("CLD_DB", db.DEFAULT_DB)
PY_HINTS = ("def ", "class ", "import ", "=", "return", "print(", "for ", "if ")

app = FastAPI(title="CodeLieDetector")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"],
                   allow_methods=["*"], allow_headers=["*"])
db.init_db(DB_PATH)


class AnalysisIn(BaseModel):
    code: str
    requirement: str = ""
    test_code: str = ""
    overrides: dict[str, str] = {}


def validate_input(code):
    if not code.strip():
        return "Entree vide"
    try:
        ast.parse(code)
    except SyntaxError:
        if not any(h in code for h in PY_HINTS):
            return "Le texte fourni n'est pas du code Python"
    return None


def _safe(name, fn, *args):
    try:
        return fn(*args)
    except Exception as e:
        return ModuleResult(module=name, status=ModuleStatus.FAILED, error=str(e))


def _not_evaluated(name, reason):
    return ModuleResult(module=name, status=ModuleStatus.NOT_EVALUATED, error=reason)


def _payload(analysis_id):
    a = db.get_analysis(analysis_id, DB_PATH)
    if a is None:
        raise HTTPException(status_code=404, detail="Analyse introuvable")
    results = db.get_module_results(analysis_id, DB_PATH)
    return {"id": a["id"], "status": a["status"],
            "results": [r.model_dump(mode="json") for r in results]}


@app.post("/analyses", status_code=201)
def create_analysis(body: AnalysisIn):
    err = validate_input(body.code)
    if err:
        raise HTTPException(status_code=422, detail=err)
    aid = db.create_analysis(body.code, body.requirement, DB_PATH)
    db.set_status(aid, "RUNNING", DB_PATH)
    parsed = parse_code(body.code)
    results = [_safe("static", analyze_static, body.code)]
    if parsed.status == "syntax_error":
        reason = "Erreur de syntaxe ligne " + str(parsed.error_line)
        results.append(_not_evaluated("dependencies", reason))
        results.append(_not_evaluated("tests", reason))
    else:
        results.append(_safe("dependencies", check_dependencies,
                             parsed.imports, body.overrides))
        results.append(_safe("tests", run_dynamic_tests, body.code, body.test_code))
    for r in results:
        db.save_module_result(aid, r, DB_PATH)
    db.set_status(aid, "DONE", DB_PATH)
    return _payload(aid)


@app.get("/analyses/{analysis_id}")
def get_analysis(analysis_id: int):
    return _payload(analysis_id)
