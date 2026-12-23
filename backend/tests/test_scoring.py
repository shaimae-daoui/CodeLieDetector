from hypothesis import given
from hypothesis import strategies as st

from backend.schemas import Evidence, ModuleResult, ModuleStatus, Severity
from backend.scoring import compute_score


def module(name, status=ModuleStatus.OK, evidences=(), **metrics):
    return ModuleResult(module=name, status=status, evidences=list(evidences),
                        metrics=metrics)


def missing(name):
    return module(name, ModuleStatus.NOT_EVALUATED)


def evidence(kind, severity, text="x"):
    return Evidence(type=kind, severity=severity, input=text)


def good_static():
    return module("static", mccabe_max=3, halstead_volume=100)


def good_tests():
    return module("tests", tests_total=10, tests_passed=10,
                  properties_total=5, properties_passed=5)


def good_deps():
    return module("dependencies", imports_checked=2, imports_verified=2,
                  imports_unverified=0, imports_ambiguous=0)


def good_mutation():
    return module("mutation", mutants_total=10, mutants_killed=8)


def full():
    return [good_static(), good_deps(), good_tests(), good_mutation()]


def by_name(result):
    return {c.name: c for c in result.criteria}


def test_everything_verified_gives_weighted_score():
    r = compute_score(full())
    assert r.coverage == 100.0
    assert r.trust_score == 98.0          # (35+20+20+15) * 100 + 10 * 80, sur 100
    assert not r.insufficient_evidence and not r.capped


def test_weights_follow_the_cahier():
    weights = {c.name: c.weight for c in compute_score(full()).criteria}
    assert weights == {"exactitude": 35, "fiabilite": 20, "integrite": 20,
                       "maintenabilite": 15, "testabilite": 10}


def test_not_evaluated_criterion_is_excluded_not_zero():
    r = compute_score([good_static(), good_deps(), good_tests(), missing("mutation")])
    assert by_name(r)["testabilite"].score is None
    assert r.trust_score == 100.0          # sans la Testabilité, jamais comptée comme 0
    assert r.coverage == 90.0              # elle compte dans la couverture manquante


def test_coverage_below_fifty_gives_insufficient_evidence():
    r = compute_score([good_static(), good_deps(), missing("tests"), missing("mutation")])
    assert r.coverage == 35.0
    assert r.insufficient_evidence and r.trust_score is None


def test_coverage_of_exactly_fifty_still_shows_the_score():
    # Exactitude 35 + Testabilité 10 + Intégrité à 5 (un import sur deux vérifié)
    deps = module("dependencies", imports_checked=2, imports_verified=1,
                  imports_unverified=1)
    tests = module("tests", tests_total=4, tests_passed=4)
    r = compute_score([tests, deps, good_mutation()])
    assert r.coverage == 50.0
    assert not r.insufficient_evidence and r.trust_score is not None


def test_coverage_just_below_fifty_hides_the_score():
    # Exactitude 35 + Intégrité 10 (tous les imports vérifiés, sans analyse statique)
    r = compute_score([module("tests", tests_total=4, tests_passed=4), good_deps()])
    assert r.coverage == 45.0
    assert r.insufficient_evidence and r.trust_score is None


def test_nonexistent_dependency_caps_the_score_at_thirty():
    deps = module("dependencies", evidences=[
        evidence("NONEXISTENT_DEPENDENCY", Severity.CRITICAL, "import fakepkg")],
        imports_checked=1, imports_verified=0, imports_unverified=0)
    r = compute_score([good_static(), deps, good_tests(), good_mutation()])
    assert r.capped and r.cap_reason == "dépendance inexistante"
    assert r.trust_score == 30.0 and r.score_before_cap > 30.0
    assert r.alerts == ["Dépendance inexistante : import fakepkg"]


def test_alert_is_shown_even_when_coverage_is_insufficient():
    deps = module("dependencies", evidences=[
        evidence("NONEXISTENT_DEPENDENCY", Severity.CRITICAL, "import fakepkg")],
        imports_checked=1)
    r = compute_score([deps, missing("tests"), missing("static")])
    assert r.insufficient_evidence and r.trust_score is None
    assert r.capped and r.alerts


def test_critical_flaw_from_static_analysis_also_caps():
    static = module("static", evidences=[evidence("bandit:B602", Severity.CRITICAL, "eval")],
                    mccabe_max=3, halstead_volume=100)
    r = compute_score([static, good_deps(), good_tests(), good_mutation()])
    assert r.trust_score == 30.0 and r.cap_reason == "faille critique"


def test_unverified_dependency_lowers_coverage_not_score():
    deps = module("dependencies", evidences=[
        evidence("UNVERIFIED_DEPENDENCY", Severity.LOW, "import numpy")],
        imports_checked=2, imports_verified=1, imports_unverified=1)
    c = by_name(compute_score([good_static(), deps, good_tests(), good_mutation()]))["integrite"]
    assert c.score == 100.0 and c.verified < 1.0


def test_ambiguous_package_lowers_coverage_not_score():
    deps = module("dependencies", evidences=[
        evidence("AMBIGUOUS_PACKAGE", Severity.MEDIUM, "import cv2")],
        imports_checked=1, imports_verified=1, imports_unverified=0, imports_ambiguous=1)
    c = by_name(compute_score([good_static(), deps, good_tests(), good_mutation()]))["integrite"]
    assert c.score == 100.0 and c.verified == 0.75


def test_failed_tests_use_the_pass_ratio():
    tests = module("tests", tests_total=10, tests_passed=7)
    assert by_name(compute_score([tests]))["exactitude"].score == 70.0


def test_failing_tests_without_counts_give_zero_exactitude():
    tests = module("tests", evidences=[evidence("test_failure", Severity.HIGH)])
    assert by_name(compute_score([tests]))["exactitude"].score == 0.0


def test_tests_without_counts_and_without_failure_pass():
    assert by_name(compute_score([module("tests")]))["exactitude"].score == 100.0


def test_no_property_test_leaves_reliability_not_evaluated():
    c = by_name(compute_score([module("tests", tests_total=3, tests_passed=3)]))
    assert c["fiabilite"].evaluated is False and c["exactitude"].evaluated is True


def test_complex_code_lowers_maintainability():
    static = module("static", mccabe_max=30, halstead_volume=100)
    c = by_name(compute_score([static]))["maintenabilite"]
    assert c.score == 62.5                 # McCabe 30 donne 25, Halstead 100 donne 100


def test_mutation_score_from_killed_mutants():
    c = by_name(compute_score([module("mutation", mutants_total=4, mutants_killed=1)]))
    assert c["testabilite"].score == 25.0


def test_mutation_without_mutants_is_not_evaluated():
    c = by_name(compute_score([module("mutation", mutants_total=0)]))
    assert c["testabilite"].evaluated is False


def test_failed_module_is_not_evaluated():
    r = compute_score([module("tests", ModuleStatus.FAILED), good_static()])
    assert by_name(r)["exactitude"].evaluated is False


def test_empty_results_give_insufficient_evidence():
    r = compute_score([])
    assert r.trust_score is None and r.coverage == 0.0 and r.insufficient_evidence


statuses = st.sampled_from(list(ModuleStatus))


@st.composite
def random_results(draw):
    out = []
    for name in ("static", "dependencies", "tests", "mutation"):
        if draw(st.booleans()):
            out.append(module(
                name, draw(statuses),
                mccabe_max=draw(st.integers(0, 80)),
                halstead_volume=draw(st.floats(0, 20000)),
                tests_total=draw(st.integers(0, 20)),
                tests_passed=draw(st.integers(0, 20)),
                properties_total=draw(st.integers(0, 10)),
                properties_passed=draw(st.integers(0, 10)),
                mutants_total=draw(st.integers(0, 30)),
                mutants_killed=draw(st.integers(0, 30)),
                imports_checked=draw(st.integers(0, 10)),
                imports_unverified=draw(st.integers(0, 10))))
    return out


@given(random_results())
def test_values_stay_in_range(results):
    r = compute_score(results)
    assert 0.0 <= r.coverage <= 100.0
    assert r.trust_score is None or 0.0 <= r.trust_score <= 100.0
    assert all(c.score is None or 0.0 <= c.score <= 100.0 for c in r.criteria)


@given(random_results())
def test_trust_score_hidden_exactly_when_coverage_is_low(results):
    r = compute_score(results)
    assert (r.trust_score is None) == r.insufficient_evidence
    if r.coverage < 50:
        assert r.insufficient_evidence


@given(random_results())
def test_a_missing_criterion_never_counts_as_zero(results):
    r = compute_score(results)
    assert all(c.score is not None for c in r.criteria if c.evaluated)
    assert all(c.score is None for c in r.criteria if not c.evaluated)


@given(random_results())
def test_score_does_not_depend_on_module_order(results):
    assert compute_score(results) == compute_score(list(reversed(results)))


def test_failed_module_error_message_is_explained():
    tests = ModuleResult(module="tests", status=ModuleStatus.FAILED, error="délai dépassé")
    c = by_name(compute_score([good_static(), good_deps(), tests]))["exactitude"]
    assert not c.evaluated
    assert "délai dépassé" in c.detail


def test_moderate_complexity_lowers_maintainability_gradually():
    moderate = module("static", mccabe_max=15, halstead_volume=100)
    simple = by_name(compute_score([good_static()]))["maintenabilite"].score
    c = by_name(compute_score([moderate]))["maintenabilite"].score
    very_complex = by_name(compute_score([module("static", mccabe_max=30, halstead_volume=100)]))["maintenabilite"].score
    assert very_complex < c < simple


def test_mutation_percent_is_used_when_counts_are_missing():
    c = by_name(compute_score([module("mutation", mutation_score=60.0)]))["testabilite"]
    assert c.evaluated
    assert c.score == 60.0
    assert "60" in c.detail


def syntax_error_static():
    """Module static tel que le produit A : OK, mais arrêté sur une erreur de syntaxe."""
    return ModuleResult(module="static", status=ModuleStatus.OK, evidences=[
        Evidence(type="syntax_error", severity=Severity.HIGH, input="def f(:")])


def not_evaluated(name):
    return ModuleResult(module=name, status=ModuleStatus.NOT_EVALUATED, error="Erreur de syntaxe ligne 1")


def test_syntax_error_leaves_integrity_unverified():
    results = [syntax_error_static(), not_evaluated("dependencies"), not_evaluated("tests")]
    score = compute_score(results)
    integrite = by_name(score)["integrite"]
    assert not integrite.evaluated
    assert integrite.verified == 0
    assert "erreur de syntaxe" in integrite.detail
    assert score.coverage == 0
    assert score.insufficient_evidence


def test_syntax_error_gives_a_clear_maintainability_message():
    results = [syntax_error_static(), not_evaluated("dependencies"), not_evaluated("tests")]
    maintenabilite = by_name(compute_score(results))["maintenabilite"]
    assert not maintenabilite.evaluated
    assert "code non analysable (erreur de syntaxe)" in maintenabilite.detail
    assert "McCabe" not in maintenabilite.detail


def test_static_without_syntax_error_still_counts_for_integrity():
    results = [good_static(), good_deps()]
    integrite = by_name(compute_score(results))["integrite"]
    assert integrite.evaluated
    assert integrite.verified == 1.0


def test_mutation_not_requested_is_said_plainly():
    testabilite = by_name(compute_score([good_static(), good_deps()]))["testabilite"]
    assert not testabilite.evaluated
    assert testabilite.detail == "non évalué : mutation non demandée"


def test_failed_mutation_keeps_its_own_message():
    mutation = ModuleResult(module="mutation", status=ModuleStatus.FAILED, error="délai dépassé")
    testabilite = by_name(compute_score([mutation]))["testabilite"]
    assert "délai dépassé" in testabilite.detail