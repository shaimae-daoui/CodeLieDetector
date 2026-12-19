"""API FastAPI : creation, consultation et re-test des analyses (BF10)."""
import ast
import os

from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend import db
from backend.modules.dynamic_tests import run_dynamic_tests
from backend.pipeline import run_pipeline
from backend.report import generate_report
from backend.schemas import ModuleStatus
from backend.scoring import compute_score

DB_PATH = os.environ.get("CLD_DB", db.DEFAULT_DB)
PY_HINTS = ("def ", "class ", "import ", "=", "return", "print(", "for ", "if ")

app = FastAPI(title="CodeLieDetector")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"],
                   allow_methods=["*"], allow_headers=["*"])
db.init_db(DB_PATH)


class AnalysisIn(BaseModel):
    """Corps de la requete d'analyse : code, exigence, tests et paquets choisis."""
    code: str
    requirement: str = ""
    test_code: str = ""
    overrides: dict[str, str] = {}
    with_mutation: bool = False


def validate_input(code):
    """Retourne un message d'erreur si l'entree est vide ou n'est pas du Python, sinon None (BF01)."""
    if not code.strip():
        return "Entree vide"
    try:
        ast.parse(code)
    except SyntaxError:
        if not any(h in code for h in PY_HINTS):
            return "Le texte fourni n'est pas du code Python"
    return None


def _payload(analysis_id):
    a = db.get_analysis(analysis_id, DB_PATH)
    if a is None:
        raise HTTPException(status_code=404, detail="Analyse introuvable")
    results = db.get_module_results(analysis_id, DB_PATH)
    scored = [r for r in results if r.module != "retest"]
    return {"id": a["id"], "status": a["status"],
            "results": [r.model_dump(mode="json") for r in results],
            "score": compute_score(scored).model_dump(mode="json")}


@app.post("/analyses", status_code=201)
def create_analysis(body: AnalysisIn):
    """Valide l'entree, lance le pipeline et enregistre les resultats de chaque module."""
    err = validate_input(body.code)
    if err:
        raise HTTPException(status_code=422, detail=err)
    aid = db.create_analysis(body.code, body.requirement, DB_PATH)
    db.set_status(aid, "RUNNING", DB_PATH)
    _, results = run_pipeline(body.code, body.test_code, body.overrides, body.with_mutation)
    for r in results:
        db.save_module_result(aid, r, DB_PATH)
    db.set_status(aid, "DONE", DB_PATH)
    return _payload(aid)


@app.get("/analyses/{analysis_id}")
def get_analysis(analysis_id: int):
    """Retourne une analyse et les resultats de ses modules."""
    return _payload(analysis_id)



class RetestIn(BaseModel):
    """Corps de la requete de re-test : code corrige et tests."""
    fixed_code: str
    test_code: str


@app.post("/analyses/{analysis_id}/retest")
def retest(analysis_id: int, body: RetestIn):
    """Re-teste un correctif : il est valide seulement si les tests reussissent (BF09)."""
    if db.get_analysis(analysis_id, DB_PATH) is None:
        raise HTTPException(status_code=404, detail="Analyse introuvable")
    err = validate_input(body.fixed_code)
    if err:
        raise HTTPException(status_code=422, detail=err)
    if not body.test_code.strip():
        raise HTTPException(status_code=422, detail="Des tests sont necessaires pour valider un correctif")
    res = run_dynamic_tests(body.fixed_code, body.test_code)
    validated = res.status == ModuleStatus.OK and not res.evidences
    res = res.model_copy(update={"module": "retest"})
    db.save_module_result(analysis_id, res, DB_PATH)
    return {"validated": validated, "result": res.model_dump(mode="json")}



@app.get("/analyses/{analysis_id}/report.pdf")
def get_report(analysis_id: int):
    """Telecharge le rapport PDF d'une analyse (BF11)."""
    a = db.get_analysis(analysis_id, DB_PATH)
    if a is None:
        raise HTTPException(status_code=404, detail="Analyse introuvable")
    results = [r for r in db.get_module_results(analysis_id, DB_PATH) if r.module != "retest"]
    pdf = generate_report(results, compute_score(results), a["code"], a["requirement"])
    return Response(content=pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="rapport_{analysis_id}.pdf"'})
