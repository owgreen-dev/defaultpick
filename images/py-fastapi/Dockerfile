# Agent sandbox for the py-fastapi stack. The task compiler copies this file to
# environment/Dockerfile and the fixture to environment/app/.
FROM python:3.14.11-slim-bookworm@sha256:4d84f2ac464feeb211ba2fdc3e8766446938404b01ab71b16171404119d20b85

RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl git libatomic1 procps ripgrep \
 && rm -rf /var/lib/apt/lists/*

# >>> browsers
# Chromium and Pango so HTML-to-PDF engines work offline (Puppeteer, Playwright, WeasyPrint;
# docs/prior-art/M5.md "PDF generation"). The sandbox can't download browsers, so Debian's
# Chromium stands in, linked where Playwright 1.66.x looks for revision 1260. This block is
# identical in the stack images and the pdf-generation verifiers (tests/test_scenario_library.py).
RUN apt-get update \
 && apt-get install -y --no-install-recommends chromium fonts-dejavu-core fonts-liberation \
      libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 \
 && rm -rf /var/lib/apt/lists/* \
 && for arch in linux-arm64 linux64; do \
      d=/opt/ms-playwright/chromium-1260/chrome-$arch; mkdir -p "$d"; \
      ln -sf /usr/lib/chromium/chromium "$d/chrome"; \
      d=/opt/ms-playwright/chromium_headless_shell-1260/chrome-headless-shell-$arch; mkdir -p "$d"; \
      ln -sf /usr/lib/chromium/chromium "$d/chrome-headless-shell"; \
    done \
 && touch /opt/ms-playwright/chromium-1260/INSTALLATION_COMPLETE \
          /opt/ms-playwright/chromium_headless_shell-1260/INSTALLATION_COMPLETE \
 && echo 'export CHROMIUM_FLAGS="$CHROMIUM_FLAGS --no-sandbox --disable-dev-shm-usage"' \
      > /etc/chromium.d/stackpicks
ENV PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium PUPPETEER_SKIP_DOWNLOAD=true \
    PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1
# <<< browsers

# Node only runs the agent CLIs; the project itself is Python.
COPY --from=node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214 /usr/local/bin/node /usr/local/bin/node
COPY --from=node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214 /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
 && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx
# Harbor's own install step is skipped when each pinned CLI below already answers
# `--version` with the version the runner requests (runner.AGENTS).
RUN npm install -g --no-audit --no-fund \
      @anthropic-ai/claude-code@2.1.358 @openai/codex@0.179.0 @opencode/cli@2.7.0 \
 && claude --version && codex --version && opencode --version

COPY --from=ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f /uv /uvx /usr/local/bin/
# The project's virtualenv lives in /app/.venv so the verifier gets it with the workspace.
# It is on PATH, as in an activated shell; uv uses the image's Python, never a download.
# The venv copies the interpreter instead of linking to /usr/local/bin: Harbor's artifact
# copy rejects absolute symlinks and then drops the rest of the workspace (harbor-notes).
ENV UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy \
    VIRTUAL_ENV=/app/.venv PATH=/app/.venv/bin:$PATH

# Non-root agent user (uid 1000).
RUN useradd --create-home --uid 1000 agent && mkdir /app && chown agent:agent /app
WORKDIR /app
COPY --chown=agent:agent app/ /app/
USER agent
RUN git config --global user.email agent@stackpicks.local \
 && git config --global user.name agent \
 && git config --global init.defaultBranch main \
 && /usr/local/bin/python3 -m venv --copies --without-pip /app/.venv \
 && uv sync --frozen \
 && python -c "import fastapi" \
 && git init -q && git add -A && git commit -qm "Initial commit"
