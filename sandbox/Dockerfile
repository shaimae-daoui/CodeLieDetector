FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7
RUN useradd -m -u 1000 sandbox && pip install --no-cache-dir pytest==9.2.0 hypothesis==6.173.2 mutmut==3.10.0
USER sandbox
WORKDIR /tmp




