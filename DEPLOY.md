# Deploying to EC2

One-time setup, then every push to `main` deploys automatically.

## 1. Launch an EC2 instance

- Ubuntu (22.04/24.04) or Amazon Linux 2023, any size that can run two small containers (t3.small is plenty to start).
- Security group: allow inbound **TCP 80** (the app) from anywhere, and **TCP 22** (SSH) ideally restricted to your own IP.
- Note the instance's public IP/DNS and which SSH key you launched it with.

## 2. Run the one-time setup script on the instance

```
scp -i <your-key.pem> deploy/ec2-setup.sh ubuntu@<instance-ip>:~
ssh -i <your-key.pem> ubuntu@<instance-ip>
chmod +x ec2-setup.sh && ./ec2-setup.sh
```

It installs Docker + the compose plugin, creates `/opt/dflocal`, and prints the exact remaining steps (also listed below).

## 3. Put real secrets on the instance

CD never uploads `.env` or `clients.json` — they hold real secrets and live state, so they're managed on the server only, once:

```
# from your machine, in the repo:
scp -i <your-key.pem> .env.example ubuntu@<instance-ip>:/opt/dflocal/.env   # then edit it with real values on the server
scp -i <your-key.pem> backend/clients.json ubuntu@<instance-ip>:/opt/dflocal/clients.json
```

## 4. Make the GHCR images pullable

The CD pipeline pushes images to `ghcr.io/ashvinbari-ai/dflocal-backend` and `...-frontend` using the built-in `GITHUB_TOKEN`, which makes them **private** by default — a plain `docker compose pull` on the EC2 box would get a 403. After your first push to `main` builds them once, go to your GitHub profile/repo → **Packages** → each package → **Package settings** → change visibility to **Public**. (One-time; no extra secret needed on the server this way.)

## 5. Configure GitHub Actions secrets and variables

Repo → **Settings → Secrets and variables → Actions**:

**Secrets:**
| Name | Value |
|---|---|
| `EC2_HOST` | instance public IP or DNS |
| `EC2_USERNAME` | `ubuntu` (or `ec2-user` on Amazon Linux) |
| `EC2_SSH_KEY` | the **private** key matching the instance (paste the whole `.pem` contents) |
| `EC2_DEPLOY_PATH` | `/opt/dflocal` (or whatever you passed to the setup script) |
| `EC2_SSH_PORT` | only if you use a non-default SSH port |

**Variables:**
| Name | Value |
|---|---|
| `EC2_DEPLOY_ENABLED` | `true` |

The `deploy` job in `.github/workflows/cd.yml` is skipped (not failed) until `EC2_DEPLOY_ENABLED` is set — safe to merge this before finishing EC2 setup.

## 6. Push to main

CD builds both images, pushes them to GHCR, copies `docker-compose.prod.yml` to the server as `docker-compose.yml`, and runs `docker compose pull && up -d`. Visit `http://<instance-ip>` once it finishes.

## Ongoing

- **Redeploy**: just push to `main` — fully automatic.
- **Rotate the site/admin password**: edit `.env` on the server, then `docker compose up -d` there (CD doesn't touch `.env`, so this is a manual step by design).
- **Custom domain / HTTPS**: not set up here — point a domain's A record at the instance and put a reverse proxy (e.g. Caddy or an nginx + certbot sidecar) in front if/when you need it.
