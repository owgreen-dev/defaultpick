# Agent sandbox for the go-chi stack. The task compiler copies this file to
# environment/Dockerfile and the fixture to environment/app/.
FROM golang:1.27.5-bookworm@sha256:d545147393d9f53226bb60624f0f53a6173493c9d3eb456ec800e15b9152036e

RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl git libatomic1 procps ripgrep \
 && rm -rf /var/lib/apt/lists/*

# Node only runs the agent CLIs; the project itself is Go.
COPY --from=node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214 /usr/local/bin/node /usr/local/bin/node
COPY --from=node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214 /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
 && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx
# Harbor's own install step is skipped when each pinned CLI below already answers
# `--version` with the version the runner requests (runner.AGENTS).
RUN npm install -g --no-audit --no-fund \
      @anthropic-ai/claude-code@2.1.353 @openai/codex@0.179.0 @opencode/cli@2.6.4 \
 && claude --version && codex --version && opencode --version

# Downloaded modules live in /app/.gomodcache so the offline verifier gets them with the
# workspace (Go's default cache is outside the project). GOTOOLCHAIN=local: never download
# another Go toolchain. -modcacherw keeps the cache writable so it can be cleaned up.
ENV GOMODCACHE=/app/.gomodcache GOTOOLCHAIN=local GOFLAGS=-modcacherw

# Non-root agent user (uid 1000).
RUN useradd --create-home --uid 1000 agent && mkdir /app && chown agent:agent /app
WORKDIR /app
COPY --chown=agent:agent app/ /app/
USER agent
RUN git config --global user.email agent@stackpicks.local \
 && git config --global user.name agent \
 && git config --global init.defaultBranch main \
 && go mod download && go build ./... && go vet ./... \
 && git init -q && git add -A && git commit -qm "Initial commit"
