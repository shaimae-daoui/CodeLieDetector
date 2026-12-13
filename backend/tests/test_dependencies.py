from hypothesis import given
from hypothesis import strategies as st

from backend.modules.dependencies import check_dependencies
from backend.modules.parser import parse_code
from backend.schemas import ModuleStatus, Severity


def always(value):
    return lambda name: value


def test_stdlib_is_ignored():
    calls = []
    check_dependencies(["os", "json"], exists=lambda n: calls.append(n) or True)
    assert calls == []


def test_nonexistent_package_is_critical():
    r = check_dependencies(["fastjsonvalidator"], exists=always(False))
    assert r.status == ModuleStatus.OK
    assert r.evidences[0].type == "NONEXISTENT_DEPENDENCY"
    assert r.evidences[0].severity == Severity.CRITICAL


def test_import_name_is_mapped_to_package():
    calls = []
    check_dependencies(["PIL", "sklearn"], exists=lambda n: calls.append(n) or True)
    assert set(calls) == {"Pillow", "scikit-learn"}

def test_cv2_is_ambiguous_until_user_chooses():
    calls = []
    r = check_dependencies(["cv2"], exists=lambda n: calls.append(n) or True)
    assert r.evidences[0].type == "AMBIGUOUS_PACKAGE"
    assert calls == []
    r = check_dependencies(["cv2"], overrides={"cv2": "opencv-python"},
                           exists=lambda n: calls.append(n) or True)
    assert r.evidences == [] and calls == ["opencv-python"]


def test_pypi_unreachable_gives_not_evaluated():
    r = check_dependencies(["numpy", "pandas"], exists=always(None))
    assert r.status == ModuleStatus.NOT_EVALUATED
    assert all(e.type == "UNVERIFIED_DEPENDENCY" for e in r.evidences)


def test_with_parser_output():
    parsed = parse_code("import os\nimport numpy\nfrom fakepkg import x\n")
    r = check_dependencies(parsed.imports, exists=lambda n: n == "numpy")
    assert [e.input for e in r.evidences] == ["import fakepkg"]


@given(st.lists(st.from_regex(r"[A-Za-z_][A-Za-z0-9_]{0,15}", fullmatch=True)))
def test_existing_packages_never_give_critical(names):
    r = check_dependencies(names, exists=always(True))
    assert all(e.severity != Severity.CRITICAL for e in r.evidences)