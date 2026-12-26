FROM python:3.12-slim
RUN python -m pip install --no-cache-dir pytest
WORKDIR /workspace
USER 65534:65534
