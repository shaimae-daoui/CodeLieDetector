from backend.modules.sandbox_runner import run_in_sandbox


def test_ok():
    r = run_in_sandbox(["python", "a.py"], {"a.py": "print('hi')"})
    assert r.stdout.strip() == "hi" and r.exit_code == 0 and not r.timeout


def test_timeout():
    r = run_in_sandbox(["python", "a.py"], {"a.py": "while True: pass"}, timeout_sec=5)
    assert r.timeout


def test_no_network():
    code = "import urllib.request as u\nu.urlopen('http://1.1.1.1', timeout=3)"
    r = run_in_sandbox(["python", "a.py"], {"a.py": code})
    assert r.exit_code != 0
