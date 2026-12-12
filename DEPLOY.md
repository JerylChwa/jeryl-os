# Hosting jeryl-os remotely

This runs the server on [Fly.io](https://fly.io) instead of your laptop, reachable
only from your own devices over [Tailscale](https://tailscale.com), with the
database continuously backed up to Cloudflare R2 via
[Litestream](https://litestream.io).

```
  your Mac / phone ──(Tailscale)──▶ Fly machine ─ uvicorn (127.0.0.1:8765)
   (Tailscale app)                    │           ─ tailscaled  (serves the tailnet name)
                                      │           ─ litestream  ──▶ Cloudflare R2
                                      └ volume /data (screentime.db + daily gz backups)
```

The app is **never** published on Fly's public edge (there is no `[http_service]`
in `fly.toml`). Only devices signed into your tailnet can reach it, so there is
no login to build. Nothing here changes how you run it locally.

## What's in the repo

| File | Role |
|---|---|
| `Dockerfile` | builds the front end, then an image with the app, Tailscale and Litestream |
| `start.sh` | container entry point: Tailscale up, restore-if-empty, run server under Litestream |
| `fly.toml` | Fly app, volume mount, always-on machine, non-secret env |
| `litestream.yml` | replicate `screentime.db` to R2 (all values from the environment) |

## One-time setup

### 0. Install the CLIs and accounts
- `flyctl`: `brew install flyctl`, then `fly auth signup` (or `login`).
- A Tailscale account; install the Tailscale app on your Mac and iPhone and sign in.
- A Cloudflare account (for R2).

### 1. Create the app and its disk
```sh
fly apps create jeryl-os                 # pick a unique name; update app = in fly.toml
fly volumes create jeryl_os_data --region <your-region> --size 1
```
Use the same region as `primary_region` in `fly.toml`.

### 2. Tailscale auth key
In the Tailscale admin console → Settings → Keys → generate an **auth key**
(reusable; leave "ephemeral" off so the node persists). Then:
```sh
fly secrets set TS_AUTHKEY=tskey-auth-xxxxx
```
Also enable **MagicDNS** and **HTTPS Certificates** for your tailnet
(admin console → DNS). `tailscale serve` needs these for the `https://…ts.net` name.

### 3. Cloudflare R2 bucket for backups
Create a bucket (e.g. `jeryl-os-backups`) and an **R2 API token** (Object
Read & Write). Note the account-specific S3 endpoint, then:
```sh
fly secrets set \
  LITESTREAM_ENDPOINT=https://<account-id>.r2.cloudflarestorage.com \
  LITESTREAM_ACCESS_KEY_ID=<r2-access-key-id> \
  LITESTREAM_SECRET_ACCESS_KEY=<r2-secret-access-key>
```
(`LITESTREAM_BUCKET` is set in `fly.toml`; change it there if you named it differently.)

### 4. GitHub token (for the Coding habit)
Use the same fine-grained token as in your local `sources.json`:
```sh
fly secrets set JERYL_OS_GITHUB_TOKEN=github_pat_xxx
```

### 5. First deploy
```sh
fly deploy
```
Watch `fly logs`. Once Tailscale is up, find the machine's name in the Tailscale
admin console — it will be like `jeryl-os.<your-tailnet>.ts.net`. Trust it:
```sh
fly secrets set JERYL_OS_ALLOWED_HOST=jeryl-os.<your-tailnet>.ts.net
```
That redeploys. (Without this the app returns "Invalid host header".)

### 6. Bring your existing data over
Your habit history lives in the local, git-ignored `screentime.db`. Copy it onto
the volume **before you start ticking in the cloud** (do this once, early):
```sh
fly sftp shell
> put screentime.db /data/screentime.db
> quit
fly apps restart jeryl-os
```
On the next start Litestream begins replicating it to R2. (If you skip this, the
cloud starts with an empty database and builds history from there.)

## Daily use
Open the Tailscale app on your phone/Mac (leave it on), then visit
`https://jeryl-os.<your-tailnet>.ts.net`. Works from anywhere with internet.

You can keep the local Mac server too, but the two don't share data — pick one as
the real one. To retire the Mac copy, unload its launchd jobs (see README).

## Restore / disaster recovery
If the volume is lost, a fresh machine restores the latest DB from R2
automatically on boot (`start.sh`). To restore by hand to a file:
```sh
litestream restore -config litestream.yml -o restored.db /data/screentime.db
```
