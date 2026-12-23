"""Trust Score et Verification Coverage (BF08).

Règles du cahier des charges (section 5) :

* Trust Score = somme(w_i * s_i) / somme(w_i), sur les critères évalués ;
* Coverage = somme(w_i * c_i), avec c_i entre 0 et 1 (la somme des poids vaut 100) ;
* couverture inférieure à 50 % : « Insufficient evidence » à la place du score ;
* dépendance inexistante ou faille critique : score plafonné à 30, alerte
  affichée même si la couverture est insuffisante ;
* un critère non évalué est exclu du score et compte dans la couverture
  manquante : il ne vaut jamais 0.

Les seuils ci-dessous sont des hypothèses de travail, à justifier dans le rapport.
"""
from pydantic import BaseModel

COVERAGE_MIN = 50.0   # en dessous : Insufficient evidence
CAP = 30.0            # plafond du score (dépendance inexistante, faille critique)

# Facteurs McCall et poids du cahier (total 100)
CRITERIA = (
    ("exactitude", "Exactitude", 35),
    ("fiabilite", "Fiabilité", 20),
    ("integrite", "Intégrité", 20),
    ("maintenabilite", "Maintenabilité", 15),
    ("testabilite", "Testabilité", 10),
)

# Pénalité par preuve de sécurité ou de dépendance, selon la sévérité (sur 100)
PENALTY = {"CRITICAL": 100, "HIGH": 40, "MEDIUM": 20, "LOW": 5}
# Ces preuves signalent un manque de vérification, pas un défaut : elles
# baissent la couverture, pas le score.
NOT_A_DEFECT = {"UNVERIFIED_DEPENDENCY", "AMBIGUOUS_PACKAGE"}

MCCABE_GOOD, MCCABE_HIGH, MCCABE_BAD = 10, 20, 40   # seuils de McCabe
HALSTEAD_GOOD, HALSTEAD_BAD = 1000.0, 8000.0         # volume de Halstead


class CriterionScore(BaseModel):
    """Résultat d'un critère McCall."""
    name: str
    label: str
    weight: int
    score: float | None = None    # note sur 100, None si non évalué
    verified: float = 0.0         # part vérifiée c_i, entre 0 et 1
    evaluated: bool = False
    source: str = ""              # module(s) d'où vient la note
    detail: str = ""              # explication affichable


class ScoreResult(BaseModel):
    """Résultat global renvoyé par `compute_score`."""
    trust_score: float | None     # None si Insufficient evidence
    coverage: float               # Verification Coverage, en %
    insufficient_evidence: bool
    capped: bool = False
    cap_reason: str | None = None
    score_before_cap: float | None = None
    alerts: list[str] = []
    criteria: list[CriterionScore] = []


def _val(x):
    return getattr(x, "value", x)


def _find(results, name):
    return next((m for m in results if m.module == name), None)


def _ok(module):
    return module is not None and _val(module.status) == "OK"


def _metric(module, key):
    value = module.metrics.get(key) if module is not None else None
    return None if value is None else float(value)


def _reason(module, name):
    """Explique pourquoi un module n'a pas pu être évalué."""
    if module is None:
        return f"module « {name} » absent"
    if module.error:
        return f"module « {name} » : {module.error}"
    return f"module « {name} » : {_val(module.status)}"


def _syntax_error(static):
    """Vrai si l'analyse statique s'est arrêtée sur une erreur de syntaxe (bandit n'a pas tourné)."""
    return static is not None and any("syntax" in e.type.lower() for e in static.evidences)


def _static_reason(static):
    """Explique pourquoi l'analyse statique ne permet pas d'évaluer un critère."""
    if _syntax_error(static):
        return "code non analysable (erreur de syntaxe)"
    return _reason(static, "static")


def _ratio(done, total):
    return 100.0 * min(done, total) / total


def _clamp(x):
    return max(0.0, min(100.0, x))


def _unevaluated(source, detail):
    return None, 0.0, source, detail


# ---------------------------------------------------------------- critères

def _exactitude(results):
    tests = _find(results, "tests")
    if not _ok(tests):
        return _unevaluated("tests", "non évalué : " + _reason(tests, "tests"))
    total, passed = _metric(tests, "tests_total"), _metric(tests, "tests_passed")
    if total and passed is not None:
        return (_ratio(passed, total), 1.0, "tests",
                f"{int(passed)} test(s) réussi(s) sur {int(total)}")
    failed = any(e.type in ("test_failure", "test_error") for e in tests.evidences)
    if failed:
        return 0.0, 1.0, "tests", "échec des tests (nombre de tests non fourni)"
    return 100.0, 1.0, "tests", "tous les tests réussissent"


def _fiabilite(results):
    tests = _find(results, "tests")
    if not _ok(tests):
        return _unevaluated("tests", "non évalué : " + _reason(tests, "tests"))
    total = _metric(tests, "properties_total")
    passed = _metric(tests, "properties_passed")
    if not total or passed is None:
        return _unevaluated("tests", "non évalué : aucun test de propriété "
                            "(Hypothesis) exécuté sur les cas limites")
    return (_ratio(passed, total), 1.0, "tests",
            f"{int(passed)} propriété(s) vérifiée(s) sur {int(total)}")


def _dependency_share(deps):
    """Part des imports dont l'existence est confirmée ou infirmée sur PyPI."""
    if not _ok(deps):
        return 0.0
    checked = _metric(deps, "imports_checked") or 0.0
    unverified = _metric(deps, "imports_unverified") or 0.0
    ambiguous = _metric(deps, "imports_ambiguous") or 0.0
    total = checked + ambiguous
    return 1.0 if total == 0 else max(0.0, (checked - unverified) / total)


def _integrity_defects(deps, static, secure):
    """Preuves qui pénalisent l'Intégrité : dépendances et alertes bandit."""
    evidences = []
    if _ok(deps):
        evidences += [e for e in deps.evidences if e.type not in NOT_A_DEFECT]
    if secure:
        evidences += [e for e in static.evidences if e.type.startswith("bandit:")]
    return evidences


def _integrite(results):
    deps, static = _find(results, "dependencies"), _find(results, "static")
    dep_share = _dependency_share(deps)
    secure = _ok(static) and not _syntax_error(static)
    verified = (dep_share + (1.0 if secure else 0.0)) / 2
    if verified == 0:
        return _unevaluated("dependencies, static",
                            "non évalué : " + _reason(deps, "dependencies")
                            + " ; " + _static_reason(static))
    evidences = _integrity_defects(deps, static, secure)
    penalty = sum(PENALTY.get(_val(e.severity), 0) for e in evidences)
    detail = f"{len(evidences)} problème(s) de sécurité ou de dépendance ; " \
             f"{round(dep_share * 100)} % des imports vérifiés sur PyPI"
    return _clamp(100.0 - penalty), verified, "dependencies, static", detail


def _mccabe_score(c):
    if c <= MCCABE_GOOD:
        return 100.0
    if c <= MCCABE_HIGH:
        return 100.0 - (c - MCCABE_GOOD) * 5
    if c <= MCCABE_BAD:
        return 50.0 - (c - MCCABE_HIGH) * 2.5
    return 0.0


def _halstead_score(v):
    if v <= HALSTEAD_GOOD:
        return 100.0
    if v >= HALSTEAD_BAD:
        return 0.0
    return 100.0 * (HALSTEAD_BAD - v) / (HALSTEAD_BAD - HALSTEAD_GOOD)


def _maintenabilite(results):
    static = _find(results, "static")
    mccabe, halstead = _metric(static, "mccabe_max"), _metric(static, "halstead_volume")
    if _syntax_error(static):
        return _unevaluated("static", "non évalué : " + _static_reason(static))
    if not _ok(static) or (mccabe is None and halstead is None):
        return _unevaluated("static", "non évalué : " + _reason(static, "static")
                            + " (aucune mesure McCabe ou Halstead)")
    parts, notes = [], []
    if mccabe is not None:
        parts.append(_mccabe_score(mccabe))
        notes.append(f"McCabe max {mccabe:g}")
    if halstead is not None:
        parts.append(_halstead_score(halstead))
        notes.append(f"volume de Halstead {halstead:g}")
    return sum(parts) / len(parts), 1.0, "static", ", ".join(notes)


def _testabilite(results):
    mutation = _find(results, "mutation")
    if mutation is None:
        return _unevaluated("mutation", "non évalué : mutation non demandée")
    if not _ok(mutation):
        return _unevaluated("mutation", "non évalué : " + _reason(mutation, "mutation"))
    total, killed = _metric(mutation, "mutants_total"), _metric(mutation, "mutants_killed")
    if total and killed is not None:
        return (_ratio(killed, total), 1.0, "mutation",
                f"{int(killed)} mutant(s) tué(s) sur {int(total)}")
    percent = _metric(mutation, "mutation_score")
    if percent is not None and total != 0:
        return _clamp(percent), 1.0, "mutation", f"score de mutation {percent:g} %"
    return _unevaluated("mutation", "non évalué : aucun mutant testé")


_COMPUTE = {
    "exactitude": _exactitude, "fiabilite": _fiabilite, "integrite": _integrite,
    "maintenabilite": _maintenabilite, "testabilite": _testabilite,
}


# ------------------------------------------------------------ plafond, alertes

def _critical_alerts(results):
    """Renvoie (alertes, raisons du plafond) : dépendance inexistante ou faille critique."""
    alerts, reasons = [], set()
    for module in results:
        for e in module.evidences:
            if e.type == "NONEXISTENT_DEPENDENCY":
                alerts.append(f"Dépendance inexistante : {e.input or e.type}")
                reasons.add("dépendance inexistante")
            elif _val(e.severity) == "CRITICAL":
                alerts.append(f"Faille critique : {e.type} ({e.input or module.module})")
                reasons.add("faille critique")
    return list(dict.fromkeys(alerts)), sorted(reasons)


def _round(x):
    return None if x is None else round(x, 1)


def _criterion(results, name, label, weight):
    score, verified, source, detail = _COMPUTE[name](results)
    return CriterionScore(
        name=name, label=label, weight=weight, score=_round(score),
        verified=round(verified, 3), evaluated=score is not None,
        source=source, detail=detail)


def _totals(criteria):
    """Renvoie (couverture en %, score brut sur les critères évalués ou None)."""
    evaluated = [c for c in criteria if c.evaluated]
    coverage = sum(c.weight * c.verified for c in criteria)
    weights = sum(c.weight for c in evaluated)
    raw = sum(c.weight * c.score for c in evaluated) / weights if weights else None
    return coverage, raw


def compute_score(results):
    """Calcule le Trust Score et la Verification Coverage.

    `results` est la liste des `ModuleResult` (modules static, dependencies,
    tests et mutation). Un module absent, FAILED ou NOT_EVALUATED laisse ses
    critères non évalués. Renvoie un `ScoreResult`.
    """
    criteria = [_criterion(results, *c) for c in CRITERIA]
    coverage, raw = _totals(criteria)
    alerts, reasons = _critical_alerts(results)
    insufficient = raw is None or coverage < COVERAGE_MIN

    trust = None
    if not insufficient:
        trust = min(raw, CAP) if reasons else raw
    return ScoreResult(
        trust_score=_round(trust), coverage=round(coverage, 1),
        insufficient_evidence=insufficient, capped=bool(reasons),
        cap_reason=" et ".join(reasons) or None,
        score_before_cap=None if insufficient else _round(raw),
        alerts=alerts, criteria=criteria)