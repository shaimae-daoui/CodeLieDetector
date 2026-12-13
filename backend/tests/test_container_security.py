from backend.modules.sandbox_runner import run_in_sandbox


def _status(field):
    r = run_in_sandbox(["grep", field, "/proc/self/status"], {})
    return r.stdout.split(":", 1)[1].strip()


def test_capabilities_dropped():
    assert set(_status("CapEff")) == {"0"}


def test_no_new_privileges():
    assert _status("NoNewPrivs") == "1"


def test_default_seccomp_active():
    assert _status("Seccomp:") == "2"


def test_docker_socket_not_mounted():
    r = run_in_sandbox(["ls", "/var/run/docker.sock"], {})
    assert r.exit_code != 0
