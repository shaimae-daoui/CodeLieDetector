from types import SimpleNamespace

import pytest
import requests

from backend.modules import dependencies, dynamic_tests, parser, static_analyzer
from backend.modules.parser import parse_code
from backend.modules.sandbox_runner import SandboxResult
from backend.modules.static_analyzer import analyze_static

TEST_OK = "def test_a():\n    pass\n"


def _boom(*args, **kwargs):
    raise RuntimeError("panne simulee")


@pytest.mark.parametrize("exc", [ValueError("x"), RecursionError("y")])
def test_parser_handles_ast_errors(monkeypatch, exc):
    def raiser(*args, **kwargs):
        raise exc

    monkeypatch.setattr(parser.ast, "parse", raiser)
    r = parse_code("x = 1")
    assert r.status == "syntax_error" and r.error_message


def test_static_reports_complex_function():
    body = "".join(f"    if x == {i}:\n        return {i}\n" for i in range(11))
    r = analyze_static("def f(x):\n" + body + "    return -1\n")
    assert any(e.type == "radon:complexity" for e in r.evidences)


def test_static_failure_is_reported(monkeypatch):
    monkeypatch.setattr(static_analyzer, "_tool", _boom)
    r = analyze_static("x = 1\n")
    assert r.status == "FAILED" and "panne" in r.error


def test_dynamic_sandbox_exception(monkeypatch):
    monkeypatch.setattr(dynamic_tests, "run_pytest", _boom)
    r = dynamic_tests.run_dynamic_tests("x = 1\n", TEST_OK)
    assert r.status == "FAILED" and "panne" in r.error


def test_dynamic_timeout(monkeypatch):
    monkeypatch.setattr(dynamic_tests, "run_pytest",
                        lambda code, tests: SandboxResult("", "timeout", -1, True))
    r = dynamic_tests.run_dynamic_tests("x = 1\n", TEST_OK)
    assert r.status == "FAILED" and "Delai" in r.error


@pytest.mark.parametrize("status,expected", [(200, True), (404, False), (500, None)])
def test_pypi_exists_status_codes(monkeypatch, status, expected):
    monkeypatch.setattr(dependencies.requests, "get",
                        lambda *a, **k: SimpleNamespace(status_code=status))
    assert dependencies.pypi_exists("numpy") is expected


def test_pypi_exists_network_error(monkeypatch):
    def offline(*args, **kwargs):
        raise requests.RequestException("hors ligne")

    monkeypatch.setattr(dependencies.requests, "get", offline)
    assert dependencies.pypi_exists("numpy") is None
