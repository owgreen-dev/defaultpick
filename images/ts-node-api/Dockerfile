# Agent sandbox for the ts-node-api stack (Express API). The task compiler copies this file to
# environment/Dockerfile and the fixture to environment/app/.
FROM node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214

# Tools agents expect. Harbor's own install step is skipped when each pinned CLI below
# already answers `--version` with the version the runner requests (runner.AGENTS).
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl git procps ripgrep \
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
RUN npm install -g --no-audit --no-fund \
      @anthropic-ai/claude-code@2.1.353 @openai/codex@0.179.0 @opencode/cli@2.6.4 \
 && claude --version && codex --version && opencode --version

# Non-root agent user (the image's built-in "node", uid 1000).
RUN mkdir /app && chown node:node /app
WORKDIR /app
COPY --chown=node:node app/ /app/
USER node
RUN git config --global user.email agent@stackpicks.local \
 && git config --global user.name agent \
 && git config --global init.defaultBranch main \
 && npm ci --no-audit --no-fund \
 && git init -q && git add -A && git commit -qm "Initial commit"
