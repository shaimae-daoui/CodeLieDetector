from backend.modules.sandbox_runner import run_in_sandbox


def run_pytest(code, test_code, timeout_sec=30):
    files = {"solution.py": code, "test_user.py": test_code}
    cmd = ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider", "--hypothesis-seed=0", "--hypothesis-seed=0", "test_user.py"]
    return run_in_sandbox(cmd, files, timeout_sec)


