#!/usr/bin/env bash
set -e

# --- CONFIG ---
REMOTE_USER="ubuntu"
REMOTE_IP="151.80.56.127"
REMOTE_DIR="~/hello_server"
APP_FILE="server_writer.py"
DOCKERFILE="Dockerfile"

# --- DEPLOY ---
echo "Deploying to ${REMOTE_USER}@${REMOTE_IP}..."

# Copy files to remote
scp -r "$APP_FILE" "$DOCKERFILE" "requirements.txt" ".env" "${REMOTE_USER}@${REMOTE_IP}:${REMOTE_DIR}"

# Connect and deploy remotely
ssh -T "${REMOTE_USER}@${REMOTE_IP}" <<'EOF'
  set -e
  cd ~/hello_server

  echo "Building image..."
  docker build -t hello-writer .

  echo "Stopping old container..."
  docker rm -f hello-writer || true

  echo "Starting new container..."
  docker run -d --name hello-writer -p 8002:8002 -v ~/lov/data:/data hello-writer

  echo "Deployed successfully."
  docker ps --filter name=hello-writer
EOF

echo "✅ Deployment complete. Access it at: http://${REMOTE_IP}:8002"
