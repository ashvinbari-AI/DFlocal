#!/usr/bin/env bash
# One-time setup for a fresh EC2 instance. Run this once, by hand, over
# SSH on the instance itself:
#
#   scp deploy/ec2-setup.sh ubuntu@<ec2-host>:~
#   ssh ubuntu@<ec2-host>
#   chmod +x ec2-setup.sh && ./ec2-setup.sh
#
# After this, the CD pipeline (.github/workflows/cd.yml) handles every
# deploy automatically on push to main — this script is not run by CD,
# only by you, once, when the box is new.

set -euo pipefail

DEPLOY_PATH="${1:-/opt/dflocal}"

echo "== Installing Docker =="

if command -v apt-get >/dev/null 2>&1; then
  # Ubuntu (the common default EC2 AMI)
  sudo apt-get update -y
  sudo apt-get install -y ca-certificates curl gnupg
  sudo install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
  sudo chmod a+r /etc/apt/keyrings/docker.gpg
  echo \
    "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
    | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
  sudo apt-get update -y
  sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
elif command -v dnf >/dev/null 2>&1; then
  # Amazon Linux 2023
  sudo dnf install -y docker
  sudo mkdir -p /usr/local/lib/docker/cli-plugins
  sudo curl -SL "https://github.com/docker/compose/releases/latest/download/docker-compose-linux-x86_64" \
    -o /usr/local/lib/docker/cli-plugins/docker-compose
  sudo chmod +x /usr/local/lib/docker/cli-plugins/docker-compose
else
  echo "Unrecognized distro — install Docker + the compose plugin manually, then re-run this script." >&2
  exit 1
fi

sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"

echo "== Creating deploy directory at $DEPLOY_PATH =="
sudo mkdir -p "$DEPLOY_PATH"
sudo chown "$USER":"$USER" "$DEPLOY_PATH"

cat <<EOF

Docker installed. Remaining one-time steps:

  1. Log out and back in (or run: newgrp docker) so your user's new
     docker group membership actually takes effect — needed for the CD
     pipeline to run docker commands over SSH without sudo.

  2. Put a real .env at $DEPLOY_PATH/.env — copy .env.example from the
     repo and fill in GEMINI_API_KEY, PINECONE_API_KEY, SITE_PASSWORD,
     ADMIN_PASSWORD with real values.

  3. Seed the client list once:
       scp backend/clients.json <user>@<this-host>:$DEPLOY_PATH/clients.json
     (After this, it's persisted — admin edits made through the app
     survive every future deploy and are never overwritten by CD.)

  4. In your GitHub repo settings -> Secrets and variables -> Actions:
       Secrets tab, add:
         EC2_HOST         = this instance's public IP or DNS name
         EC2_USERNAME     = the SSH user you're logged in as right now ($USER)
         EC2_SSH_KEY      = the private key that matches this instance
         EC2_DEPLOY_PATH  = $DEPLOY_PATH
         EC2_SSH_PORT     = 22 (only needed if you use a non-default port)
       Variables tab, add:
         EC2_DEPLOY_ENABLED = true
       (this is the on/off switch the CD workflow checks — it stays
       skipped, not failed, until you set it)

  5. Make sure this instance's security group allows inbound TCP 80
     (HTTP, for the app) and TCP 22 (SSH, ideally restricted to your IP)
     from wherever you actually need it.

Once all of that's done, push to main and the CD pipeline will build,
push, and deploy here automatically.
EOF
