"""Cas limites : réponses de PyPI simulées et erreurs internes de ast.parse."""
import ast

import pytest
import requests

from backend.modules import dependencies, parser
from backend.modules.dependencies import check_dependencies, pypi_exists
from backend.modules.parser import parse_code


class _Response:
    def __init__(self, status_code):
        self.status_code = status_code


def _fake_get(result):
    def get(url, timeout):
        if isinstance(result, Exception):
            raise result
        return _Response(result)
    return get


@pytest.mark.parametrize(("answer", "expected"), [
    (200, True),
    (404, False),
    (500, None),
    (503, None),
    (429, None),
    (requests.ConnectionError("réseau coupé"), None),
    (requests.Timeout("trop lent"), None),
])
def test_pypi_exists_with_simulated_answer(monkeypatch, answer, expected):
    monkeypatch.setattr(dependencies.requests, "get", _fake_get(answer))
    assert pypi_exists("whatever") is expected


def test_pypi_exists_builds_the_expected_url(monkeypatch):
    seen = {}

    def get(url, timeout):
        seen["url"] = url
        seen["timeout"] = timeout
        return _Response(200)

    monkeypatch.setattr(dependencies.requests, "get", get)
    pypi_exists("numpy", timeout=2.0)
    assert seen == {"url": "https://pypi.org/pypi/numpy/json", "timeout": 2.0}


def test_network_failure_gives_unverified_not_critical(monkeypatch):
    monkeypatch.setattr(dependencies.requests, "get",
                        _fake_get(requests.ConnectionError("hors ligne")))
    result = check_dependencies(["numpy"])
    types = {e.type for e in result.evidences}
    assert "NONEXISTENT_DEPENDENCY" not in types
    assert "UNVERIFIED_DEPENDENCY" in types


@pytest.mark.parametrize("error", [
    ValueError("source code string cannot contain null bytes"),
    RecursionError("maximum recursion depth exceeded during compilation"),
])
def test_internal_ast_errors_become_syntax_error(monkeypatch, error):
    def boom(code):
        raise error

    monkeypatch.setattr(parser.ast, "parse", boom)
    result = parse_code("x = 1\n")
    assert result.status == "syntax_error"
    assert str(error) in result.error_message


def test_real_ast_still_works_after_patching_is_undone():
    assert parse_code("import os\n").status == "ok"
    assert ast.parse("x = 1") is not None