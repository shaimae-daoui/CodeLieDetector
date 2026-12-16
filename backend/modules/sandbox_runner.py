"""Execution de code non fiable dans un conteneur Docker durci : sans reseau, lecture seule, limites de ressources (BNF01 a BNF05)."""
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass

IMAGE = "cld-sandbox"
TMPFS = "/tmp:size=64m"  # nosec B108


@dataclass
class SandboxResult:
    """Resultat d'une execution : sortie standard, erreurs, code de sortie, depassement de delai."""
    stdout: str
    stderr: str
    exit_code: int
    timeout: bool


def run_in_sandbox(cmd, files, timeout_sec=30):
    """Execute une commande avec des fichiers dans un conteneur Docker durci (30 s, 256 Mo, 64 processus, sans reseau)."""
    work = tempfile.mkdtemp(prefix="cld_")
    name = "cld_" + os.path.basename(work)
    try:
        for fname, content in files.items():
            with open(os.path.join(work, fname), "w", encoding="utf-8") as f:
                f.write(content)
        docker = [
            "docker", "run", "--rm", "--name", name,
            "--network", "none", "--read-only", "--tmpfs", TMPFS,
            "--memory", "256m", "--memory-swap", "256m", "--cpus", "1", "--pids-limit", "64",
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
            "-e", "PYTHONDONTWRITEBYTECODE=1",
            "-e", "HYPOTHESIS_STORAGE_DIRECTORY=/tmp/hyp",
            "-v", work + ":/work:ro", "-w", "/work", IMAGE,
        ] + list(cmd)
        try:
            p = subprocess.run(docker, check=False, capture_output=True, text=True,
                               encoding="utf-8", errors="replace",
                               timeout=timeout_sec)
            return SandboxResult(p.stdout, p.stderr, p.returncode, False)
        except subprocess.TimeoutExpired:
            subprocess.run(["docker", "kill", name], check=False, capture_output=True)
            return SandboxResult("", "timeout", -1, True)
    finally:
        shutil.rmtree(work, ignore_errors=True)





