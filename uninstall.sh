#!/bin/bash
# SimpleWall Uninstallation Script
# Run with: sudo ./uninstall.sh

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${RED}SimpleWall Uninstallation${NC}"
echo "==============================="

# Check if running as root
if [ "$EUID" -ne 0 ]; then 
    echo -e "${RED}Please run as root (sudo)${NC}"
    exit 1
fi

# Stop services
echo -e "${YELLOW}Stopping services...${NC}"
systemctl stop simplewall-web.service 2>/dev/null || true
systemctl stop simplewall.service 2>/dev/null || true

# Disable services
systemctl disable simplewall-web.service 2>/dev/null || true
systemctl disable simplewall.service 2>/dev/null || true

# Remove systemd services
rm -f /etc/systemd/system/simplewall.service
rm -f /etc/systemd/system/simplewall-web.service
systemctl daemon-reload

# Remove cron job
rm -f /etc/cron.d/simplewall-backup

# Remove binaries
rm -f /usr/local/bin/simplewall-core
rm -f /usr/local/bin/simplewall-gui
rm -f /usr/local/bin/simplewall-db
rm -f /usr/local/bin/simplewall-auth
rm -f /usr/local/bin/simplewall-backup

# Remove configuration
read -p "Remove configuration files? (y/n): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    rm -rf /etc/simplewall
fi

# Remove data
read -p "Remove all data and logs? (y/n): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    rm -rf /var/lib/simplewall
    rm -rf /var/log/simplewall
    rm -rf /var/backup/simplewall
    rm -rf /opt/simplewall
fi

echo -e "${GREEN}Uninstallation complete!${NC}"
echo ""
echo -e "${YELLOW}Note: Firewall rules are still active.${NC}"
echo "Run 'iptables -F' to flush rules if needed."