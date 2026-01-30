#!/bin/bash
# SimpleWall Installation Script
# Run with: sudo ./install.sh

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}SimpleWall Firewall Installation${NC}"
echo "====================================="

# Check if running as root
if [ "$EUID" -ne 0 ]; then 
    echo -e "${RED}Please run as root (sudo)${NC}"
    exit 1
fi

# Detect OS
if [ -f /etc/os-release ]; then
    . /etc/os-release
    OS=$ID
else
    echo -e "${RED}Cannot detect OS${NC}"
    exit 1
fi

echo "Detected OS: $OS"

# Install dependencies
echo -e "${YELLOW}Installing dependencies...${NC}"

case $OS in
    ubuntu|debian)
        apt-get update
        apt-get install -y python3 python3-pip python3-venv \
            iptables ipset net-tools curl wget sqlite3 \
            python3-dev build-essential libffi-dev
        ;;
    centos|rhel|fedora)
        yum install -y python3 python3-pip iptables ipset \
            net-tools curl wget sqlite3 gcc make libffi-devel
        ;;
    *)
        echo -e "${RED}Unsupported OS${NC}"
        exit 1
        ;;
esac

# Create directory structure
echo -e "${YELLOW}Creating directories...${NC}"
mkdir -p /var/lib/simplewall
mkdir -p /var/log/simplewall
mkdir -p /var/backup/simplewall
mkdir -p /etc/simplewall

# Copy files
echo -e "${YELLOW}Copying files...${NC}"
cp firewall_core.py /usr/local/bin/simplewall-core
cp web_gui.py /usr/local/bin/simplewall-gui
cp database.py /usr/local/bin/simplewall-db
cp auth.py /usr/local/bin/simplewall-auth
cp config.yaml /etc/simplewall/
cp .env.example /etc/simplewall/.env

chmod +x /usr/local/bin/simplewall-*

# Create virtual environment
echo -e "${YELLOW}Setting up Python environment...${NC}"
python3 -m venv /opt/simplewall/venv
source /opt/simplewall/venv/bin/activate

# Install Python packages
pip install --upgrade pip
pip install -r requirements.txt

# Initialize database
echo -e "${YELLOW}Initializing database...${NC}"
cd /usr/local/bin
python3 simplewall-db --init

# Create systemd service
echo -e "${YELLOW}Creating systemd service...${NC}"
cat > /etc/systemd/system/simplewall.service << EOF
[Unit]
Description=SimpleWall Firewall Service
After=network.target
Wants=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt/simplewall
Environment="PATH=/opt/simplewall/venv/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
ExecStart=/opt/simplewall/venv/bin/python /usr/local/bin/simplewall-core start
ExecStop=/opt/simplewall/venv/bin/python /usr/local/bin/simplewall-core stop
ExecReload=/opt/simplewall/venv/bin/python /usr/local/bin/simplewall-core restart
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

# Create web interface service
cat > /etc/systemd/system/simplewall-web.service << EOF
[Unit]
Description=SimpleWall Web Interface
After=simplewall.service
Requires=simplewall.service

[Service]
Type=simple
User=root
WorkingDirectory=/opt/simplewall
Environment="PATH=/opt/simplewall/venv/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
Environment="FLASK_APP=/usr/local/bin/simplewall-gui"
ExecStart=/opt/simplewall/venv/bin/flask run --host=0.0.0.0 --port=5000
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

# Reload systemd
systemctl daemon-reload

# Enable services
systemctl enable simplewall.service
systemctl enable simplewall-web.service

# Start services
echo -e "${YELLOW}Starting services...${NC}"
systemctl start simplewall.service
systemctl start simplewall-web.service

# Create backup script
cp backup_rules.sh /usr/local/bin/simplewall-backup
chmod +x /usr/local/bin/simplewall-backup

# Create cron job for backups
echo "0 2 * * * root /usr/local/bin/simplewall-backup" > /etc/cron.d/simplewall-backup

# Set permissions
chmod 600 /etc/simplewall/.env
chmod 755 /var/lib/simplewall
chmod 755 /var/log/simplewall

echo -e "${GREEN}Installation complete!${NC}"
echo ""
echo -e "${YELLOW}Next steps:${NC}"
echo "1. Edit /etc/simplewall/.env and change default password"
echo "2. Configure firewall rules through web interface"
echo "3. Access web interface at: http://$(hostname -I | awk '{print $1}'):5000"
echo "4. Default login: admin / admin123 (CHANGE THIS!)"
echo ""
echo -e "${RED}WARNING: Change default credentials immediately!${NC}"
echo ""
echo "Services:"
echo "  sudo systemctl status simplewall"
echo "  sudo systemctl status simplewall-web"
echo ""
echo "Logs:"
echo "  sudo tail -f /var/log/simplewall/firewall.log"