#!/bin/sh
# Entry point for the hosted container (see DEPLOY.md). Brings up Tailscale,
# restores the database from the backup if the disk is empty, then runs the
# server under Litestream so every change is replicated off-box.
set -eu

SOCK=/var/run/tailscale/tailscaled.sock

# --- Tailscale: join the tailnet and serve the app only to your devices ----
# Userspace networking needs no special kernel privileges. --statedir (not a bare
# --state file) keeps state AND a var root on the mounted volume, which is where
# `tailscale serve` stores the HTTPS certificate. The node stays the same across
# restarts because the state file lives in that directory.
/usr/sbin/tailscaled \
  --statedir=/data \
  --socket="$SOCK" \
  --tun=userspace-networking &

# `up` returns non-zero until the daemon's socket is ready; retry until it is.
until /usr/bin/tailscale --socket="$SOCK" up \
  --authkey="${TS_AUTHKEY}" \
  --hostname="${TS_HOSTNAME:-jeryl-os}" \
  --accept-dns=false; do
  sleep 0.5
done

# Proxy the tailnet HTTPS name to the local server. Needs MagicDNS + HTTPS
# certificates enabled for your tailnet (one-time, in the admin console).
/usr/bin/tailscale --socket="$SOCK" serve --bg --https=443 http://127.0.0.1:8765

# --- Database: restore from the replica if the disk is empty ---------------
if [ ! -f "${SCREENTIME_DB}" ]; then
  litestream restore -if-replica-exists -config /app/litestream.yml "${SCREENTIME_DB}" || true
fi

# --- Run the server under continuous replication ---------------------------
exec litestream replicate -config /app/litestream.yml \
  -exec "uvicorn server:app --host 127.0.0.1 --port 8765 --log-level warning"
