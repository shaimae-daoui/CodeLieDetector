import keyword

from hypothesis import given
from hypothesis import strategies as st

from backend.modules.dependencies import check_dependencies
from backend.modules.parser import parse_code
from backend.schemas import Severity

module_names = st.from_regex(r"[A-Za-z_][A-Za-z0-9_]{0,12}", fullmatch=True).filter(
    lambda n: not keyword.iskeyword(n))


@given(st.lists(module_names, min_size=1))
def test_parser_finds_every_import(names):
    code = "\n".join(f"import {n}" for n in names)
    assert parse_code(code).imports == sorted(set(names))


@given(st.text())
def test_parser_is_deterministic(source):
    assert parse_code(source) == parse_code(source)


@given(st.text())
def test_error_line_is_inside_the_source(source):
    r = parse_code(source)
    if r.status == "syntax_error" and r.error_line is not None:
        assert 1 <= r.error_line <= len(source.splitlines()) + 1


@given(st.lists(module_names))
def test_dependency_order_does_not_matter(names):
    exists = lambda n: len(n) % 2 == 0
    a = check_dependencies(names, exists=exists)
    b = check_dependencies(list(reversed(names)), exists=exists)
    assert a == b


@given(st.lists(module_names))
def test_metrics_are_consistent(names):
    exists = lambda n: [True, False, None][len(n) % 3]
    r = check_dependencies(names, exists=exists)
    nonexistent = sum(e.type == "NONEXISTENT_DEPENDENCY" for e in r.evidences)
    m = r.metrics
    assert m["imports_checked"] == m["imports_verified"] + m["imports_unverified"] + nonexistent


@given(st.lists(module_names))
def test_critical_only_when_package_is_missing(names):
    r = check_dependencies(names, exists=lambda n: True)
    assert not any(e.severity == Severity.CRITICAL for e in r.evidences)