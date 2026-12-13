FROM python:3.13-slim
RUN useradd -m -u 1000 sandbox && pip install --no-cache-dir pytest hypothesis
USER sandbox
WORKDIR /tmp
