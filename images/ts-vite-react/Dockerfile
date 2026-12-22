# Agent sandbox for the ts-vite-react stack (Vite + React web app). The task compiler copies this file to
# environment/Dockerfile and the fixture to environment/app/.
FROM node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214

# Tools agents expect. Harbor's own install step is skipped when each pinned CLI below
# already answers `--version` with the version the runner requests (runner.AGENTS).
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl git procps ripgrep \
 && rm -rf /var/lib/apt/lists/*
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
