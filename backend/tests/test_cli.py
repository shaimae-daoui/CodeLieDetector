import json

from backend.cli import main


def write(tmp_path, text, name="code.py"):
    f = tmp_path / name
    f.write_text(text, encoding="utf-8")
    return str(f)


def test_empty_file_is_refused(tmp_path):
    assert main(["analyze", write(tmp_path, "  \n")]) == 1


def test_non_python_file_is_refused(tmp_path):
    assert main(["analyze", write(tmp_path, "hello", "notes.txt")]) == 1


def test_missing_file_is_refused(tmp_path):
    assert main(["analyze", str(tmp_path / "absent.py")]) == 1


def test_syntax_error_reports_line(tmp_path, capsys):
    code = main(["analyze", write(tmp_path, "x = 1\ndef f(:\n    pass\n")])
    assert code == 2
    assert "ligne 2" in capsys.readouterr().out


def test_valid_code_returns_zero(tmp_path):
    path = write(tmp_path, "import os\nimport numpy\n")
    assert main(["analyze", path], exists=lambda n: True) == 0


def test_nonexistent_dependency_returns_three_and_json(tmp_path, capsys):
    path = write(tmp_path, "import fakepkg\n")
    code = main(["analyze", path, "--json"], exists=lambda n: False)
    out = json.loads(capsys.readouterr().out)
    assert code == 3
    assert out["modules"][0]["evidences"][0]["severity"] == "CRITICAL"


def test_package_option_resolves_ambiguity(tmp_path):
    path = write(tmp_path, "import cv2\n")
    calls = []
    main(["analyze", path, "--package", "cv2=opencv-python"],
         exists=lambda n: calls.append(n) or True)
    assert calls == ["opencv-python"]


def test_bad_package_option_is_refused(tmp_path):
    assert main(["analyze", write(tmp_path, "import cv2\n"), "--package", "cv2"]) == 1


def test_uppercase_extension_is_accepted(tmp_path):
    path = write(tmp_path, "import os\n", "CODE.PY")
    assert main(["analyze", path], exists=lambda n: True) == 0    