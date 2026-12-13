from backend.modules.sandbox_runner import run_in_sandbox


def test_fork_bomb():
    code = "import os\nwhile True:\n    os.fork()"
    r = run_in_sandbox(["python", "a.py"], {"a.py": code}, timeout_sec=15)
    assert r.timeout or r.exit_code != 0


def test_tmp_limit():
    code = "open('/tmp/x','wb').write(b'a'*(100*1024*1024))"
    r = run_in_sandbox(["python", "a.py"], {"a.py": code})
    assert r.exit_code != 0


def test_non_root():
    r = run_in_sandbox(["id", "-u"], {})
    assert r.stdout.strip() == "1000"


def test_workdir_readonly():
    code = "open('/work/y','w')"
    r = run_in_sandbox(["python", "a.py"], {"a.py": code})
    assert r.exit_code != 0
