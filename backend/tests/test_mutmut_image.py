from backend.modules.sandbox_runner import run_in_sandbox


def test_mutmut_pinned_in_image():
    r = run_in_sandbox(["pip", "show", "mutmut"], {})
    assert r.exit_code == 0 and "Version: 3.10.0" in r.stdout
