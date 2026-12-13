# CodeLieDetector

**Evidence-Based Trust Assessment of AI-Generated Code**

University Abdelmalek EssaÃ¢di, Faculty of Sciences of TÃ©touan
MQL / M2I-S3, academic year 2026-2027

## Team

- Chaimae Daoui
- Chaimae Elfezari

## Overview

AI-generated code can look correct while still containing bugs, security weaknesses, wrong behavior in edge cases, or dependencies that do not exist.

CodeLieDetector evaluates the reliability of Python code using static analysis, dynamic testing in a restricted Docker sandbox, and mutation testing. For every problem it finds, it produces reproducible evidence. It then reports two separate indicators: a **Trust Score** and a **Verification Coverage**.

> The tool evaluates the reliability of the code itself. It does not try to detect whether the author was an AI or a human.

## How it works

The user submits Python code, a requirement describing what it should do, and optionally examples or properties. The tool then runs:

1. **Syntax analysis** with `ast` (reports the line of any syntax error)
2. **Dependency analysis** against PyPI (unresolved packages are marked *Unverified*)
3. **Static analysis** with Radon (McCabe, Halstead), Ruff and Bandit
4. **Dynamic analysis** with Pytest and Hypothesis inside a Docker sandbox
5. **Mutation testing** with Mutmut (marked *Not evaluated* if no test passes, never scored 0)
6. **Evidence generation**: line, type, severity, input, expected result, actual result, reproduction command, suggested fix, status
7. **Scoring**: Trust Score and Verification Coverage
8. **Report export** as PDF

Suggested corrections are never applied silently. A correction is validated only after a successful re-test.

## Trust Score and Verification Coverage

- **Trust Score** measures the results of the criteria that were evaluated.
- **Verification Coverage** measures how much of the code's reliability was actually verified.
- If coverage is below 50%, the tool shows **Insufficient evidence** instead of a Trust Score.

Proposed McCall-based weights:

| Criterion | Source | Weight |
|-----------|--------|--------|
| Accuracy | Passed tests | 35 |
| Reliability | Edge cases | 20 |
| Integrity | Security and dependencies | 20 |
| Maintainability | McCabe and Halstead | 15 |
| Testability | Mutation score | 10 |

## Architecture

Independent modules exchange results through a common JSON schema and are coordinated by an orchestrator.

| Component | Role |
|-----------|------|
| CLI / React | User interfaces |
| FastAPI | Backend API |
| Orchestrator | Coordinates the analysis modules |
| Static analysis | AST, Radon, Ruff, Bandit |
| Sandbox | Tests and mutation testing in Docker |
| Dependencies | Package checks through PyPI |
| Evidence and scoring | Combines findings and computes indicators |
| SQLite and PDF | Storage and report export |

## Technologies

Python, AST, Radon, Ruff, Bandit, PyPI, Docker, Pytest, Hypothesis, Mutmut, FastAPI, React, SQLite

## Sandbox security

The sandbox runs untrusted code, so it is restricted:

- No network access
- Non-root user, capabilities dropped, `no-new-privileges`, default seccomp
- Read-only filesystem except a limited `/tmp` (64 MB)
- Limits: 64 processes, 256 MB memory, 1 CPU, 30 s per execution
- No `docker.sock` and no sensitive host files mounted

Docker alone is not complete isolation for untrusted code. Run the sandbox on a machine without sensitive data.

## Project structure

    CodeLieDetector/
      backend/    FastAPI API, common pipeline, analysis modules, SQLite storage, tests
      frontend/   React web interface (Vite)
      sandbox/    Dockerfile of the hardened sandbox image
      docs/       specification, UML, PERT/Gantt, reports
## Planning

| Deadline | Deliverables |
|----------|--------------|
| 10/12/2026 | Specification, PERT/Gantt, 7 UML diagrams, architecture |
| 17/12/2026 | Functional and documented source code |
| 24/12/2026 | Quality report (McCabe, Halstead, McCall, CMMI) |
| Weeks 3-4 | Unit, integration and system tests |
| 03-05/01/2027 | Final report (DOCX/PDF) and presentation (PPTX) |
| 07/01/2027 | Final presentation and demo |

## Getting started

Prerequisites: Python 3.13, Docker, Node.js 24.

Install:

    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    docker build -t cld-sandbox sandbox

Run the API (interactive documentation at http://127.0.0.1:8000/docs):

    uvicorn backend.main:app --reload

Run the web interface (http://localhost:5173):

    cd frontend
    npm install
    npm run dev

Examples of AI-style code with one defect each are in `examples/` (used by `backend/tests/test_examples.py`).

Run the tests:

    pytest backend/tests -q

API endpoints:

| Method | Route | Role |
|--------|-------|------|
| POST | /analyses | Submit code, tests and package choices; runs the analysis |
| GET | /analyses/{id} | Read the stored results of an analysis |
| POST | /analyses/{id}/retest | Re-test a fix; validated only if the tests pass |

## Status

Implemented: hardened sandbox, syntax and static analysis, dependency check, tests with Pytest and Hypothesis, SQLite storage, FastAPI API, React interface, re-test of a fix.
In progress: Trust Score and Verification Coverage, mutation testing, PDF export, command-line interface.
