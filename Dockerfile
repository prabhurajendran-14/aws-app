# The app in one image: the built web page, the API, the prompts and the files of the tour.
# Build and run it as the README says ("Run it as a Docker image").
#
# Base images are fixed by the digest of their multi-platform index, so arm64 and amd64 both work.
# To update one, change the tag and the digest together.

# 1. Build the web page. $BUILDPLATFORM: the result is the same for every processor,
#    so Node never has to run in an emulator.
FROM --platform=$BUILDPLATFORM node:26-slim@sha256:a74d637856659a6f5bb7e8e815a0c9c0be1901711ae0d0279c1e8a53e8d0c27e AS page
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# 2. Install the Python packages the app needs, in a folder of their own.
FROM python:3.14-slim@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0 AS packages
RUN python -m venv /opt/venv
COPY backend/requirements.txt /tmp/requirements.txt
RUN /opt/venv/bin/pip install --no-cache-dir -r /tmp/requirements.txt

# 3. The image that runs.
FROM python:3.14-slim@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0
COPY --from=packages /opt/venv /opt/venv

# The code belongs to root, so the app cannot change it.
WORKDIR /app/backend
COPY backend/src ./src
COPY backend/config.yaml ./
COPY backend/prompts ./prompts
COPY backend/data/synthetic/dev/engagement_letter_16.docx ./data/synthetic/dev/
COPY backend/data/replay/run_E.json ./data/replay/
COPY --from=page /build/frontend/dist /app/frontend/dist

# Without AWS the app keeps its database, documents and log here. Online it does not use this folder:
# it writes only to /tmp.
RUN mkdir /data && chown 10001:10001 /data

ARG VERSION
# docqa is imported from src, not installed, because it looks for its files next to src.
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONPATH=/app/backend/src \
    PYTHONUNBUFFERED=1 \
    DOCQA_DB_PATH=/data/docqa.db \
    DOCQA_LOG_DIR=/data/logs \
    DOCQA_VERSION=$VERSION

USER 10001:10001
EXPOSE 8000

# No HEALTHCHECK: the load balancer asks /health, and ECS does not read this line.
# This form starts uvicorn as the main process, so it gets the stop signal itself.
# The load balancer keeps an idle connection for 130 seconds. The app must keep it longer (135), or it
# closes a connection the load balancer is about to use, and the visitor gets a 502 error.
CMD ["uvicorn", "docqa.api:app", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers", \
     "--timeout-keep-alive", "135"]
