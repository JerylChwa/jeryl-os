# jeryl-os container image for remote hosting (see DEPLOY.md).
#
# Runs three things in one machine: the FastAPI app (private, on 127.0.0.1),
# Tailscale (so only your devices can reach it), and Litestream (continuous
# backup of the SQLite DB to object storage). start.sh wires them together.

# --- build the front end -------------------------------------------------
FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# --- runtime -------------------------------------------------------------
FROM python:3.13-slim-bookworm

RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl gnupg \
 && rm -rf /var/lib/apt/lists/*

# Tailscale (tailscaled + tailscale)
RUN curl -fsSL https://pkgs.tailscale.com/stable/debian/bookworm.noarmor.gpg \
      -o /usr/share/keyrings/tailscale-archive-keyring.gpg \
 && curl -fsSL https://pkgs.tailscale.com/stable/debian/bookworm.tailscale-keyring.list \
      -o /etc/apt/sources.list.d/tailscale.list \
 && apt-get update \
 && apt-get install -y --no-install-recommends tailscale \
 && rm -rf /var/lib/apt/lists/*

# Litestream
ARG LITESTREAM_VERSION=0.3.13
RUN curl -fsSL "https://github.com/benbjohnson/litestream/releases/download/v${LITESTREAM_VERSION}/litestream-v${LITESTREAM_VERSION}-linux-amd64.tar.gz" \
      | tar -xz -C /usr/local/bin litestream

WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY *.py litestream.yml start.sh ./
COPY --from=web /web/dist ./frontend/dist

RUN chmod +x start.sh && mkdir -p /var/run/tailscale /data

ENV SCREENTIME_DB=/data/screentime.db \
    JERYL_OS_BACKUP_DIR=/data/backups

CMD ["./start.sh"]
