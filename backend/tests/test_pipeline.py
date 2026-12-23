from backend.pipeline import run_pipeline


def test_syntax_error_marks_every_dependent_module_not_evaluated():
    _, results = run_pipeline("def f(:\n", "", None, True)
    by_name = {r.module: r for r in results}
    assert set(by_name) == {"static", "dependencies", "tests", "mutation"}
    for name in ("dependencies", "tests", "mutation"):
        assert by_name[name].status == "NOT_EVALUATED"
        assert "syntaxe" in by_name[name].error
