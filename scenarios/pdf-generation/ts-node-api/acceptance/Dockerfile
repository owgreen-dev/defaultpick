# Separate verifier image. Hidden tests are baked in here and never enter the agent
# sandbox. The test is Python so both pdf-generation stacks share it; pypdf reads the
# generated PDF. Node (same build as images/ts-node-api) runs the app's renderer.
FROM python:3.14.11-slim-bookworm@sha256:4d84f2ac464feeb211ba2fdc3e8766446938404b01ab71b16171404119d20b85
RUN apt-get update \
 && apt-get install -y --no-install-recommends libatomic1 \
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
COPY --from=node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214 /usr/local/bin/node /usr/local/bin/node
RUN pip install --no-cache-dir --root-user-action=ignore pypdf==7.4.2
COPY . /tests/
WORKDIR /app
