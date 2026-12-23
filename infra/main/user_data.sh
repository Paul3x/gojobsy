#!/bin/bash
# First boot only: swap, data disk, Docker. Log: /var/log/user-data.log
set -euxo pipefail
exec > /var/log/user-data.log 2>&1

# 2 GB swap: headroom for a 1 GB server
if [ ! -f /swapfile ]; then
  dd if=/dev/zero of=/swapfile bs=1M count=2048
  chmod 600 /swapfile
  mkswap /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi
swapon -a

# Data disk: wait for it to attach, format only if new, mount at /data
DEVICE=/dev/disk/by-id/nvme-Amazon_Elastic_Block_Store_${replace(data_volume_id, "-", "")}
for _ in $(seq 60); do [ -e "$DEVICE" ] && break; sleep 5; done
blkid "$DEVICE" || mkfs -t xfs "$DEVICE"
mkdir -p /data
grep -q ' /data ' /etc/fstab || echo "$DEVICE /data xfs defaults,nofail 0 2" >> /etc/fstab
mount -a

# Docker, storing everything on /data
dnf install -y docker
mkdir -p /etc/docker /data/docker
echo '{"data-root": "/data/docker"}' > /etc/docker/daemon.json
systemctl enable --now docker
usermod -aG docker ec2-user

# Docker Compose plugin
mkdir -p /usr/local/lib/docker/cli-plugins
curl -fsSL -o /usr/local/lib/docker/cli-plugins/docker-compose \
  "https://github.com/docker/compose/releases/latest/download/docker-compose-linux-x86_64"
chmod +x /usr/local/lib/docker/cli-plugins/docker-compose

# ECR login helper, so "docker pull" from ECR uses the server's role
dnf install -y amazon-ecr-credential-helper
mkdir -p /root/.docker
echo '{"credsStore": "ecr-login"}' > /root/.docker/config.json

mkdir -p /opt/gojobsy
echo "user-data finished"
