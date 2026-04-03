#!/usr/bin/env bash
set -e

# --- CONFIG ---
set -a; source .env; set +a
REMOTE_DIR="~/lov"
APP_FILE="server_writer.py"
DOCKERFILE="Dockerfile"

# --- DEPLOY ---
echo "Deploying to ${REMOTE_USER}@${REMOTE_IP}..."

# Create production .env (comment out local paths)
echo "Creating production .env..."
sed 's/^DATA_DIR=/#DATA_DIR=/g; s/^ARCHIVE_DIR=.*data\/archive/#ARCHIVE_DIR=.\/data\/archive/g; /^REMOTE_USER=/d; /^REMOTE_IP=/d' .env > .env.prod

# Copy files to remote
scp -r "$APP_FILE" "$DOCKERFILE" "requirements.txt" ".env.prod" "${REMOTE_USER}@${REMOTE_IP}:${REMOTE_DIR}"

# Connect and deploy remotely
ssh -T "${REMOTE_USER}@${REMOTE_IP}" <<'EOF'
  set -e
  cd ~/lov

  # Use production .env
  mv .env.prod .env

  echo "Building image..."
  docker build -t lov_archive_minitel .

  echo "Stopping old container..."
  docker rm -f lov_archive_minitel || true

  echo "Starting new container..."
  docker run -d --name lov_archive_minitel -p 8002:8002 -v ~/lov/data:/data lov_archive_minitel

  echo "Deployed successfully."
  docker ps --filter name=lov_archive_minitel
EOF

echo "✅ Deployment complete. Access it at: http://${REMOTE_IP}:8002"
