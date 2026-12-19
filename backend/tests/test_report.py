"""Tests du générateur de rapport PDF (BF11)."""
import re
import zlib
from datetime import date

from backend.report import generate_report
from backend.schemas import Evidence, ModuleResult, ModuleStatus, Severity
from backend.scoring import compute_score


def _ev(type_="NONEXISTENT_DEPENDENCY", severity=Severity.CRITICAL, **kw):
    base = {"line": None, "type": type_, "severity": severity, "input": "import fakepkg",
                "expected": "Le paquet existe sur PyPI", "actual": "Introuvable",
                "command": "pip index versions fakepkg", "fix": "Supprimer la dépendance"}
    base.update(kw)
    return Evidence(**base)


def _text(pdf):
    """Extrait le texte des chaînes (...) Tj du PDF, toutes pages confondues."""
    out = []
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", pdf, re.DOTALL):
        try:
            data = zlib.decompress(m.group(1))
        except zlib.error:
            continue
        for s in re.findall(rb"\((.*?)(?<!\\)\)\s*Tj", data, re.DOTALL):
            out.append(s.replace(b"\\(", b"(").replace(b"\\)", b")")
                        .replace(b"\\\\", b"\\").decode("cp1252", "replace"))
    return "\n".join(out)


def _pages(pdf):
    return len(re.findall(rb"/Type\s*/Page\b", pdf))


def _full_results():
    return [
        ModuleResult(module="static", status=ModuleStatus.OK,
                     metrics={"mccabe_max": 4, "halstead_volume": 120}),
        ModuleResult(module="dependencies", status=ModuleStatus.OK,
                     evidences=[_ev()],
                     metrics={"imports_checked": 2, "imports_verified": 1,
                              "imports_unverified": 0, "imports_ambiguous": 0}),
        ModuleResult(module="tests", status=ModuleStatus.OK,
                     metrics={"tests_total": 4, "tests_passed": 3}),
    ]


def test_pdf_has_header_and_trailer():
    pdf = generate_report(_full_results(), compute_score(_full_results()))
    assert pdf.startswith(b"%PDF-")
    assert pdf.rstrip().endswith(b"%%EOF")
    assert _pages(pdf) >= 1


def test_shows_score_cap_and_alert():
    results = _full_results()
    text = _text(generate_report(results, compute_score(results)))
    assert "Trust Score" in text
    assert "Plafond de 30" in text
    assert "fakepkg" in text


def test_insufficient_evidence_replaces_score():
    results = [ModuleResult(module="static", status=ModuleStatus.NOT_EVALUATED, error="x")]
    score = compute_score(results)
    text = _text(generate_report(results, score))
    assert score.trust_score is None
    assert "Insufficient evidence" in text


def test_evidence_has_reproduction_command():
    results = _full_results()
    text = _text(generate_report(results, compute_score(results)))
    assert "pip index versions fakepkg" in text
    assert "Reproduire" in text


def test_accents_are_kept():
    results = _full_results()
    text = _text(generate_report(results, compute_score(results),
                                 requirement="Vérifier la fiabilité d'un code généré"))
    assert "Vérifier la fiabilité" in text
    assert "Détail par critère" in text


def test_requirement_and_code_annex():
    results = _full_results()
    text = _text(generate_report(results, compute_score(results),
                                 code="def f(x):\n    return x + 1\n",
                                 requirement="La fonction f ajoute 1."))
    assert "La fonction f ajoute 1." in text
    assert "return x + 1" in text


def test_long_code_makes_several_pages_and_is_truncated():
    results = _full_results()
    code = "\n".join(f"x{i} = {i}" for i in range(400))
    pdf = generate_report(results, compute_score(results), code=code)
    text = _text(pdf)
    assert _pages(pdf) >= 3
    assert "x0 = 0" in text
    assert "x399 = 399" not in text


def test_very_long_word_does_not_crash():
    results = _full_results()
    results[1].evidences[0].input = "import " + "a" * 400
    pdf = generate_report(results, compute_score(results))
    assert pdf.startswith(b"%PDF-")


def test_parentheses_and_backslashes_are_escaped():
    results = _full_results()
    results[1].evidences[0].input = r"print('(a)') \ C:\temp"
    pdf = generate_report(results, compute_score(results))
    assert r"C:\temp" in _text(pdf)


def test_non_latin_characters_do_not_crash():
    results = _full_results()
    results[1].evidences[0].input = "x = '你好 😀'"
    assert generate_report(results, compute_score(results)).startswith(b"%PDF-")


def test_empty_results_list():
    pdf = generate_report([], compute_score([]))
    assert pdf.startswith(b"%PDF-")
    assert "Insufficient evidence" in _text(pdf)


def test_failed_module_is_listed_in_limits():
    results = _full_results()
    results.append(ModuleResult(module="mutation", status=ModuleStatus.FAILED, error="délai dépassé"))
    text = _text(generate_report(results, compute_score(results)))
    assert "mutation" in text
    assert "FAILED" in text


def test_page_numbers_present():
    results = _full_results()
    text = _text(generate_report(results, compute_score(results)))
    assert "Page 1 /" in text


def test_report_is_deterministic_for_a_fixed_date():
    results = _full_results()
    score = compute_score(results)
    a = generate_report(results, score, generated_at="17/12/2026")
    b = generate_report(results, score, generated_at="17/12/2026")
    assert a == b


def test_very_long_table_cell_is_truncated_and_stays_on_few_pages():
    results = _full_results()
    results.append(ModuleResult(module="mutation", status=ModuleStatus.FAILED, error="x" * 5000))
    pdf = generate_report(results, compute_score(results))
    text = _text(pdf)
    assert _pages(pdf) <= 4
    assert "x" * 5000 not in text
    assert "…" in text


def test_generated_at_accepts_a_string_or_a_date():
    results = _full_results()
    score = compute_score(results)
    assert "17/12/2026" in _text(generate_report(results, score, generated_at="17/12/2026"))
    assert "05/01/2027" in _text(generate_report(results, score, generated_at=date(2027, 1, 5)))


def test_limits_mention_the_pdf_character_limit():
    results = _full_results()
    text = _text(generate_report(results, compute_score(results)))
    assert "point d'interrogation" in text