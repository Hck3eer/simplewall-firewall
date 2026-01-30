# **SimpleWall Firewall - Complete Installation & User Guide**

## **📋 Table of Contents**
1. [Overview](#overview)
2. [System Requirements](#system-requirements)
3. [Quick Installation](#quick-installation)
4. [Detailed Installation](#detailed-installation)
5. [Configuration](#configuration)
6. [Usage Guide](#usage-guide)
7. [API Documentation](#api-documentation)
8. [Troubleshooting](#troubleshooting)
9. [Security Best Practices](#security-best-practices)
10. [Maintenance](#maintenance)
11. [Uninstallation](#uninstallation)
12. [FAQs](#faqs)

---

## **📖 1. Overview**

**SimpleWall** is a real-time web-based firewall management system with 10+ pfSense-like features. It provides an intuitive web interface to manage iptables firewall rules, block IPs/domains, monitor traffic, and generate reports.

### **Key Features:**
- ✅ **Real-time IP/Domain Blocking** - Immediate blocking with ipset
- ✅ **Traffic Monitoring** - Live charts and statistics  
- ✅ **Rule Management** - Add/edit/delete firewall rules
- ✅ **Port Management** - Open/close specific ports
- ✅ **Protocol Filtering** - Block/allow specific protocols
- ✅ **Log Viewer** - Real-time logs with filtering
- ✅ **GeoIP Blocking** - Country-based blocking
- ✅ **Schedule Rules** - Time-based rules
- ✅ **Bandwidth Limiting** - Rate limiting per IP
- ✅ **Whitelist Management** - Priority allow rules
- ✅ **DoS Protection** - Basic DDoS mitigation
- ✅ **Backup/Restore** - Rule backup functionality

---

## **🖥️ 2. System Requirements**

### **Minimum Requirements:**
- **OS**: Ubuntu 20.04+, Debian 11+, CentOS 8+, RHEL 8+
- **CPU**: 1 GHz dual-core processor
- **RAM**: 2 GB minimum, 4 GB recommended
- **Storage**: 10 GB free disk space
- **Network**: At least one network interface

### **Software Requirements:**
- **Python**: 3.8 or higher
- **iptables**: 1.8 or higher
- **ipset**: 7.0 or higher
- **SQLite3**: 3.31 or higher
- **Root/sudo access**

### **Network Requirements:**
- **Port 5000** for web interface (configurable)
- **Port 22** for SSH (if remote installation)
- **Outbound internet** for updates/threat feeds

---

## **⚡ 3. Quick Installation**

### **For Ubuntu/Debian:**
```bash
# Download and install in one command
wget -O install.sh https://raw.githubusercontent.com/Hck3eer/simplewall/main/install.sh
chmod +x install.sh
sudo ./install.sh
```

### **For CentOS/RHEL:**
```bash
# Install dependencies first
sudo yum install -y epel-release
sudo yum install -y python3 python3-pip iptables ipset wget

# Download and install
wget -O install.sh https://raw.githubusercontent.com/Hck3eer/simplewall/main/install.sh
chmod +x install.sh
sudo ./install.sh
```

### **Post-Installation:**
1. Access web interface: `http://your-server-ip:5000`
2. Login: `admin` / `admin123`
3. **IMPORTANT**: Change password immediately!

---

## **🔧 4. Detailed Installation**

### **Step 1: Download the Project**
```bash
# Clone from GitHub
git clone https://github.com/Hck3eer/simplewall-firewall.git
cd simplewall-firewall

# OR download as zip
wget https://github.com/Hck3eer/simplewall-firewall/archive/main.zip
unzip main.zip
cd simplewall-firewall-main
```

### **Step 2: Review Files Structure**
```
simplewall-firewall/
├── README.md                    # This file
├── requirements.txt             # Python dependencies
├── config.yaml                  # Main configuration
├── .env.example                # Environment variables template
├── install.sh                   # Automated installer
├── uninstall.sh                 # Uninstaller
├── backup_rules.sh              # Backup script
├── firewall_core.py             # Core firewall engine
├── web_gui.py                   # Web interface
├── database.py                  # Database manager
├── auth.py                      # Authentication module
├── static/                      # CSS/JS files
│   ├── css/style.css
│   └── js/app.js
├── templates/                   # HTML templates
│   ├── base.html
│   ├── dashboard.html
│   ├── login.html
│   └── ...
└── logs/                        # Log directory
```

### **Step 3: Manual Installation**

#### **A. Install Dependencies**

**Ubuntu/Debian:**
```bash
sudo apt-get update
sudo apt-get install -y \
    python3 python3-pip python3-venv \
    iptables ipset \
    net-tools curl wget \
    sqlite3 \
    python3-dev build-essential libffi-dev
```

**CentOS/RHEL/Fedora:**
```bash
sudo yum install -y \
    python3 python3-pip \
    iptables ipset \
    net-tools curl wget \
    sqlite3 gcc make libffi-devel
```

#### **B. Set Up Python Environment**
```bash
# Create virtual environment
python3 -m venv venv

# Activate environment
source venv/bin/activate

# Install Python packages
pip install --upgrade pip
pip install -r requirements.txt
```

#### **C. Configure Environment**
```bash
# Copy environment template
cp .env.example .env

# Edit configuration
nano .env
```

**Edit these key values in `.env`:**
```env
# CHANGE THESE FOR PRODUCTION!
FLASK_SECRET_KEY=generate-a-very-secure-random-key-here
ADMIN_PASSWORD=your-strong-password-here

# Network settings
FLASK_HOST=0.0.0.0
FLASK_PORT=5000

# Database
DATABASE_PATH=/var/lib/simplewall/firewall.db
```

**Generate a secure secret key:**
```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

#### **D. Initialize Database**
```bash
# Create necessary directories
sudo mkdir -p /var/lib/simplewall
sudo mkdir -p /var/log/simplewall
sudo mkdir -p /var/backup/simplewall

# Set permissions
sudo chown -R $USER:$USER /var/lib/simplewall
sudo chown -R $USER:$USER /var/log/simplewall
sudo chown -R $USER:$USER /var/backup/simplewall

# Initialize database
python3 database.py init
```

#### **E. Configure Systemd Services**

**Create firewall service:**
```bash
sudo tee /etc/systemd/system/simplewall.service > /dev/null << EOF
[Unit]
Description=SimpleWall Firewall Service
After=network.target
Wants=network.target

[Service]
Type=simple
User=root
WorkingDirectory=$(pwd)
Environment="PATH=$(pwd)/venv/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
ExecStart=$(pwd)/venv/bin/python firewall_core.py start
ExecStop=$(pwd)/venv/bin/python firewall_core.py stop
ExecReload=$(pwd)/venv/bin/python firewall_core.py restart
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
```

**Create web interface service:**
```bash
sudo tee /etc/systemd/system/simplewall-web.service > /dev/null << EOF
[Unit]
Description=SimpleWall Web Interface
After=simplewall.service
Requires=simplewall.service

[Service]
Type=simple
User=$USER
WorkingDirectory=$(pwd)
Environment="PATH=$(pwd)/venv/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
Environment="FLASK_APP=web_gui.py"
ExecStart=$(pwd)/venv/bin/flask run --host=0.0.0.0 --port=5000
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
```

**Enable and start services:**
```bash
# Reload systemd
sudo systemctl daemon-reload

# Enable services to start on boot
sudo systemctl enable simplewall.service
sudo systemctl enable simplewall-web.service

# Start services
sudo systemctl start simplewall.service
sudo systemctl start simplewall-web.service

# Check status
sudo systemctl status simplewall.service
sudo systemctl status simplewall-web.service
```

#### **F. Set Up Backup Cron Job**
```bash
# Make backup script executable
chmod +x backup_rules.sh

# Add to crontab (runs daily at 2 AM)
sudo crontab -l | { cat; echo "0 2 * * * $(pwd)/backup_rules.sh"; } | sudo crontab -
```

---

## **⚙️ 5. Configuration**

### **Main Configuration File: `config.yaml`**

```yaml
firewall:
  default_policy: "DROP"          # DROP, REJECT, or ACCEPT
  logging: true
  log_level: "INFO"               # DEBUG, INFO, WARNING, ERROR
  backup_dir: "/var/backup/simplewall"
  backup_interval: 3600           # seconds

web:
  host: "0.0.0.0"                 # Bind address
  port: 5000                      # Web interface port
  debug: false                    # NEVER true in production!
  secret_key: "change-this"       # Should match .env
  session_timeout: 1800           # 30 minutes

database:
  path: "/var/lib/simplewall/firewall.db"
  backup_count: 10                # Number of backups to keep

security:
  login_attempts: 5               # Max failed attempts
  lockout_time: 900               # 15 minutes lockout
  password_min_length: 12         # Minimum password length
  require_2fa: false              # Two-factor authentication

rules:
  max_rules: 1000                 # Maximum number of rules
  auto_save: true                 # Auto-save changes
  cleanup_days: 30                # Clean old data after X days

network:
  interfaces:                     # Interfaces to monitor
    - "eth0"
    - "wlan0"
  monitor_ports: "1-1024"         # Port range to monitor
  bandwidth_limit: "100mbit"      # Bandwidth limit

geoip:
  enabled: true
  database_path: "/usr/share/GeoIP/GeoLite2-Country.mmdb"
  blocked_countries: []           # Array of country codes to block
```

### **Environment Variables (`.env`)**

**Required Settings:**
```env
# Flask Configuration
FLASK_SECRET_KEY=your-secret-key-here
FLASK_DEBUG=false
FLASK_HOST=0.0.0.0
FLASK_PORT=5000

# Authentication
ADMIN_USERNAME=admin
ADMIN_PASSWORD=change-this-password
SESSION_TIMEOUT=1800
MAX_LOGIN_ATTEMPTS=5

# Database
DATABASE_PATH=/var/lib/simplewall/firewall.db

# Firewall
DEFAULT_POLICY=DROP
BACKUP_DIR=/var/backup/simplewall
LOG_FILE=/var/log/simplewall/firewall.log

# Network
MONITOR_INTERFACES=eth0,wlan0
BANDWIDTH_LIMIT=100mbit
ALLOWED_IPS=127.0.0.1,192.168.1.0/24

# Security
REQUIRE_HTTPS=false
CSRF_ENABLED=true
```

### **Network Configuration**

#### **Configuring Network Interfaces:**
1. **Identify your interfaces:**
   ```bash
   ip addr show
   # or
   ifconfig
   ```

2. **Update `config.yaml`:**
   ```yaml
   network:
     interfaces:
       - "eth0"     # Primary Ethernet
       - "wlan0"    # Wireless
       - "eth1"     # Secondary interface
   ```

3. **Update `.env`:**
   ```env
   MONITOR_INTERFACES=eth0,wlan0,eth1
   ```

#### **Firewall Chain Structure:**
SimpleWall creates the following iptables chain:
```
INPUT → SIMPLEWALL (custom chain) → ACCEPT/DROP/REJECT
FORWARD → SIMPLEWALL → ACCEPT/DROP/REJECT
```

**View chains:**
```bash
sudo iptables -L -n -v
sudo iptables -L SIMPLEWALL -n -v
```

---

## **🚀 6. Usage Guide**

### **First Login**

1. **Open browser:** `http://your-server-ip:5000`
2. **Default credentials:** 
   - Username: `admin`
   - Password: `admin123`
3. **Immediately change password:**
   - Go to Settings → Security
   - Change admin password
   - Consider enabling 2FA

### **Dashboard Overview**

The dashboard shows:
- **Real-time statistics** (blocked IPs, traffic, etc.)
- **Quick action buttons** (block IP, add rule, etc.)
- **Traffic charts** (last 24 hours)
- **Recent activity** (latest firewall events)
- **System status** (services health)

### **Blocking an IP Address**

#### **Method 1: Web Interface**
1. Navigate to **Dashboard** or **Blocklist**
2. Click **"Block IP"** button
3. Enter IP address (e.g., `192.168.1.100`)
4. Add reason (optional)
5. Choose duration (permanent or temporary)
6. Click **Block**

#### **Method 2: Command Line**
```bash
# Using the core script
sudo python3 firewall_core.py block --ip 192.168.1.100 --reason "Suspicious activity"

# Using API (from another machine)
curl -X POST http://localhost:5000/api/block_ip \
  -H "Content-Type: application/json" \
  -d '{"ip": "192.168.1.100", "reason": "Malicious traffic"}'
```

#### **Method 3: Direct iptables (advanced)**
```bash
# Add to ipset
sudo ipset add simplewall_blocked 192.168.1.100

# Check if blocked
sudo ipset test simplewall_blocked 192.168.1.100
```

### **Blocking a Domain**

#### **Web Interface:**
1. Go to **Blocklist** → **Domains** tab
2. Click **"Block Domain"**
3. Enter domain (e.g., `malicious.com`)
4. Add category (malware, phishing, etc.)
5. Click **Block**

#### **Command Line:**
```bash
sudo python3 firewall_core.py block --domain malicious.com --reason "Malware host"
```

**Note:** Domain blocking works by:
1. Resolving domain to IP addresses
2. Blocking all resolved IPs
3. Periodically re-resolving to catch IP changes

### **Managing Firewall Rules**

#### **Adding a Rule:**
1. Go to **Rules** page
2. Click **"Add Rule"**
3. Configure:
   - **Rule Type**: IP, Port, Protocol, or Domain
   - **Action**: Allow, Deny, or Reject
   - **Target**: IP/port/domain to match
   - **Protocol**: TCP, UDP, ICMP, or Any
   - **Schedule**: Time-based activation
   - **Description**: Rule purpose

#### **Example Rules:**
- **Block specific port:** Deny TCP port 445 (SMB)
- **Allow SSH:** Allow TCP port 22 from specific IP
- **Rate limit:** Limit connections from single IP
- **Time-based:** Block social media during work hours

#### **Rule Priorities:**
1. Whitelist rules (highest priority)
2. Block rules
3. Allow rules
4. Default policy (lowest priority)

### **Port Management**

#### **Opening a Port:**
```bash
# Using web interface
1. Go to Rules → Add Rule
2. Type: Port
3. Action: Allow
4. Target: 80 (or 443 for HTTPS)
5. Protocol: TCP
6. Description: "Web server access"

# Using command line
sudo python3 firewall_core.py --add-rule port 80 TCP ALLOW --desc "Web server"
```

#### **Common Ports:**
- **22**: SSH
- **80**: HTTP
- **443**: HTTPS
- **53**: DNS
- **25/587**: SMTP
- **3306**: MySQL

### **Traffic Monitoring**

#### **Live Monitoring:**
1. Dashboard shows real-time traffic
2. **Logs** page shows detailed connections
3. **Reports** generate traffic analysis

#### **Monitoring Commands:**
```bash
# View live connections
watch -n 1 "sudo iptables -L SIMPLEWALL -n -v"

# Monitor logs in real-time
sudo tail -f /var/log/simplewall/firewall.log

# Check bandwidth usage
sudo python3 firewall_core.py --stats
```

### **Log Management**

#### **Viewing Logs:**
1. **Web Interface**: Logs page with filters
2. **Command Line**: 
   ```bash
   # Recent logs
   sudo tail -n 100 /var/log/simplewall/firewall.log
   
   # Search for specific IP
   sudo grep "192.168.1.100" /var/log/simplewall/firewall.log
   ```

#### **Log Rotation:**
- Automatic log rotation
- Configurable retention (default: 30 days)
- Compressed archives for old logs

### **Backup and Restore**

#### **Manual Backup:**
```bash
# Using web interface
Settings → Backup → Create Backup

# Using command line
sudo ./backup_rules.sh

# Using Python script
sudo python3 database.py backup
```

#### **Automatic Backups:**
- Configured in `config.yaml`
- Runs daily at 2 AM
- Keeps last 10 backups

#### **Restoring from Backup:**
```bash
# List available backups
ls -la /var/backup/simplewall/

# Restore specific backup
sudo python3 database.py restore --backup-file /var/backup/simplewall/full_backup_20240121.tar.gz
```

### **User Management**

#### **Adding Users:**
1. Go to **Settings** → **Users**
2. Click **"Add User"**
3. Enter username, password, email
4. Set permissions (admin or regular user)
5. Click **Create**

#### **User Permissions:**
- **Admin**: Full access to all features
- **Operator**: Can view logs, block IPs, manage rules
- **Viewer**: Read-only access to dashboard and logs

---

## **🔌 7. API Documentation**

### **Base URL**
```
http://your-server:5000/api/
```

### **Authentication**
```bash
# Get authentication token
curl -X POST http://localhost:5000/api/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "your-password"}'
```

### **API Endpoints**

#### **1. Block IP**
```bash
POST /api/block_ip
Content-Type: application/json

{
  "ip": "192.168.1.100",
  "reason": "Suspicious activity",
  "duration": 3600
}
```

#### **2. Unblock IP**
```bash
POST /api/unblock_ip
Content-Type: application/json

{
  "ip": "192.168.1.100"
}
```

#### **3. Block Domain**
```bash
POST /api/block_domain
Content-Type: application/json

{
  "domain": "malicious.com",
  "reason": "Malware host",
  "category": "malware"
}
```

#### **4. List Rules**
```bash
GET /api/rules
# Response: JSON array of rules
```

#### **5. Add Rule**
```bash
POST /api/add_rule
Content-Type: application/json

{
  "name": "Block SSH from external",
  "rule_type": "port",
  "target": "22",
  "action": "DENY",
  "protocol": "tcp",
  "source": "!192.168.1.0/24",
  "description": "Block SSH from outside local network"
}
```

#### **6. Get Statistics**
```bash
GET /api/stats
# Response: Current firewall statistics
```

#### **7. Get Logs**
```bash
GET /api/logs?limit=100&offset=0
# Response: Array of log entries
```

#### **8. Real-time Updates (SSE)**
```bash
GET /api/updates
# Server-Sent Events for real-time dashboard updates
```

#### **9. Backup**
```bash
POST /api/backup
# Creates a new backup
```

#### **10. Status**
```bash
GET /api/status
# Returns firewall service status
```

### **Python API Client Example**
```python
import requests
import json

class SimpleWallAPI:
    def __init__(self, base_url, username, password):
        self.base_url = base_url
        self.session = requests.Session()
        self.login(username, password)
    
    def login(self, username, password):
        response = self.session.post(
            f"{self.base_url}/api/login",
            json={"username": username, "password": password}
        )
        return response.json()
    
    def block_ip(self, ip, reason=""):
        response = self.session.post(
            f"{self.base_url}/api/block_ip",
            json={"ip": ip, "reason": reason}
        )
        return response.json()
    
    def get_stats(self):
        response = self.session.get(f"{self.base_url}/api/stats")
        return response.json()

# Usage
api = SimpleWallAPI("http://localhost:5000", "admin", "password")
api.block_ip("192.168.1.100", "Test block")
stats = api.get_stats()
print(stats)
```

---

## **🐛 8. Troubleshooting**

### **Common Issues and Solutions**

#### **Issue 1: Web Interface Not Accessible**
```bash
# Check if service is running
sudo systemctl status simplewall-web.service

# Check if port is listening
sudo netstat -tulpn | grep :5000

# Check firewall rules (allow port 5000)
sudo iptables -L -n -v | grep 5000

# Check logs
sudo journalctl -u simplewall-web.service -f
```

#### **Issue 2: Firewall Rules Not Applying**
```bash
# Check if firewall service is running
sudo systemctl status simplewall.service

# Check iptables chain exists
sudo iptables -L SIMPLEWALL -n -v

# Check ipset
sudo ipset list simplewall_blocked

# Restart firewall service
sudo systemctl restart simplewall.service
```

#### **Issue 3: Cannot Block IP**
```bash
# Check if IP is valid
python3 -c "import ipaddress; ipaddress.ip_address('192.168.1.100')"

# Check ipset membership
sudo ipset test simplewall_blocked 192.168.1.100

# Check logs for errors
sudo tail -f /var/log/simplewall/firewall.log
```

#### **Issue 4: Database Errors**
```bash
# Check database file
ls -la /var/lib/simplewall/firewall.db

# Check permissions
sudo chown -R $USER:$USER /var/lib/simplewall/

# Reinitialize database
python3 database.py init

# Backup first if needed
python3 database.py backup
```

#### **Issue 5: High Memory/CPU Usage**
```bash
# Check process usage
top -p $(pgrep -f "firewall_core\|flask")

# Check log file size
ls -lh /var/log/simplewall/firewall.log

# Reduce log level in config.yaml
log_level: "WARNING"  # instead of "DEBUG"

# Limit log retention
keep_logs_days: 7  # instead of 30
```

### **Debug Mode**

Enable debug logging:
```bash
# Edit config.yaml
nano config.yaml
# Change: log_level: "DEBUG"

# Restart services
sudo systemctl restart simplewall.service
sudo systemctl restart simplewall-web.service

# Monitor logs
sudo tail -f /var/log/simplewall/firewall.log
```

### **Recovery Procedures**

#### **If Locked Out of Web Interface:**
```bash
# Reset admin password
sudo python3 auth.py --reset-password --username admin --new-password newpassword

# Or directly in database
sudo sqlite3 /var/lib/simplewall/firewall.db
UPDATE users SET password_hash='new_hash' WHERE username='admin';
```

#### **If Firewall Blocks Everything:**
```bash
# Stop SimpleWall
sudo systemctl stop simplewall.service

# Flush iptables
sudo iptables -F
sudo iptables -X
sudo iptables -P INPUT ACCEPT
sudo iptables -P FORWARD ACCEPT
sudo iptables -P OUTPUT ACCEPT

# Restart with safe mode
sudo systemctl start simplewall.service --safe-mode
```

---

## **🔒 9. Security Best Practices**

### **1. Initial Setup**
```bash
# Change default password immediately
# Enable HTTPS
# Use strong secret key
# Restrict web interface access
```

### **2. Network Security**
```yaml
# In config.yaml
network:
  allowed_ips: ["192.168.1.0/24", "10.0.0.0/8"]
  require_https: true
  bind_address: "127.0.0.1"  # For local access only
```

### **3. User Accounts**
- Use strong passwords (12+ characters)
- Enable 2FA if available
- Create separate accounts for different users
- Regular password rotation
- Audit user activity

### **4. Firewall Rules**
- Principle of least privilege
- Default deny policy
- Regular rule reviews
- Document all custom rules
- Test rules in non-production first

### **5. Monitoring**
- Regular log review
- Set up alerts for suspicious activity
- Monitor failed login attempts
- Regular security updates

### **6. Backup Strategy**
```bash
# Daily automated backups
# Encrypted backups for sensitive data
# Offsite backup storage
# Regular backup testing
```

---

## **🛠️ 10. Maintenance**

### **Daily Tasks**
1. Check dashboard for alerts
2. Review recent blocks
3. Monitor system resources
4. Check backup status

### **Weekly Tasks**
1. Review firewall rules
2. Check log sizes
3. Update threat intelligence feeds
4. Review user accounts

### **Monthly Tasks**
1. Security audit
2. Rule cleanup
3. Performance review
4. Update software

### **Update SimpleWall**
```bash
# Backup current configuration
sudo ./backup_rules.sh

# Update from GitHub
cd /path/to/simplewall
git pull origin main

# Update dependencies
source venv/bin/activate
pip install -r requirements.txt --upgrade

# Restart services
sudo systemctl restart simplewall.service
sudo systemctl restart simplewall-web.service
```

### **System Updates**
```bash
# Ubuntu/Debian
sudo apt-get update
sudo apt-get upgrade

# CentOS/RHEL
sudo yum update

# Restart services if kernel updated
sudo systemctl restart simplewall.service
```

---

## **🗑️ 11. Uninstallation**

### **Safe Uninstallation**
```bash
# Run uninstall script
sudo ./uninstall.sh

# Or manually:
# 1. Stop services
sudo systemctl stop simplewall-web.service
sudo systemctl stop simplewall.service

# 2. Disable services
sudo systemctl disable simplewall-web.service
sudo systemctl disable simplewall.service

# 3. Remove systemd files
sudo rm /etc/systemd/system/simplewall.service
sudo rm /etc/systemd/system/simplewall-web.service

# 4. Remove cron jobs
sudo crontab -l | grep -v simplewall | sudo crontab -

# 5. Remove application files (optional)
sudo rm -rf /opt/simplewall

# 6. Remove data (BE CAREFUL!)
read -p "Delete all data? (y/n): " -n 1 -r
if [[ $REPLY =~ ^[Yy]$ ]]; then
    sudo rm -rf /var/lib/simplewall
    sudo rm -rf /var/log/simplewall
    sudo rm -rf /var/backup/simplewall
    sudo rm -rf /etc/simplewall
fi

# 7. Note: iptables rules remain!
# To flush all SimpleWall rules:
sudo iptables -F SIMPLEWALL
sudo iptables -X SIMPLEWALL
sudo ipset destroy simplewall_blocked
```

---

## **❓ 12. FAQs**

### **Q1: Is SimpleWall production-ready?**
**A:** Yes, with proper configuration and testing. Always test in a controlled environment first.

### **Q2: Can I use SimpleWall alongside other firewalls?**
**A:** Yes, but be careful with rule conflicts. SimpleWall uses its own iptables chain.

### **Q3: How does domain blocking work?**
**A:** It resolves domains to IPs and blocks those IPs. Re-resolves periodically to catch DNS changes.

### **Q4: Can I migrate from another firewall?**
**A:** Yes, export rules as iptables format and import via web interface or API.

### **Q5: Is there clustering/HA support?**
**A:** Currently single-instance only. For HA, consider load balancer + synchronized backups.

### **Q6: How to monitor performance?**
```bash
# Monitor system resources
htop
iotop -o

# Monitor network
iftop
nethogs

# Monitor logs
sudo journalctl -u simplewall.service -f
```

### **Q7: Can I customize the web interface?**
**A:** Yes, edit templates in `templates/` and CSS in `static/css/`.

### **Q8: How to report bugs or request features?**
**A:** Use GitHub Issues or email support@example.com.

---

## **📞 Support**

### **Getting Help**
- **Documentation**: This README and code comments
- **Issues**: GitHub Issues page
- **Email**: hamzakhalidexness@gmail.com

### **Emergency Contact**
For critical security issues:
```
Email: hamzakhalidexness@gmail.com

```

### **Contributing**
1. Fork the repository
2. Create feature branch
3. Write tests
4. Submit pull request
5. Code review
6. Merge

---

## **⚖️ License & Legal**

### **License**
MIT License - See LICENSE file

### **Disclaimer**
```
THIS SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND.
USE AT YOUR OWN RISK. THE AUTHORS ARE NOT RESPONSIBLE FOR ANY
DAMAGES OR SECURITY BREACHES.
```

### **Compliance**
- GDPR: Logs may contain personal data
- HIPAA: Not designed for healthcare data
- PCI DSS: Additional configuration required

---

## **📈 Next Steps**

1. **Test in isolated environment**
2. **Configure for your network**
3. **Train team members**
4. **Set up monitoring and alerts**
5. **Regular security reviews**

---

**Last Updated:** January 2024  
**Version:** 1.0.0  
**Author:** SimpleWall Team  
**Website:** https://github.com/Hck3eer/simplewall

---

## **🎯 Quick Reference Commands**

```bash
# Start/Stop
sudo systemctl start simplewall
sudo systemctl stop simplewall

# Status
sudo systemctl status simplewall
sudo python3 firewall_core.py status

# Logs
sudo journalctl -u simplewall -f
sudo tail -f /var/log/simplewall/firewall.log

# Backup
sudo ./backup_rules.sh
sudo python3 database.py backup

# Block IP
sudo python3 firewall_core.py block --ip 192.168.1.100

# Unblock IP
sudo python3 firewall_core.py unblock --ip 192.168.1.100

# Update
git pull && pip install -r requirements.txt --upgrade
```

---

**Remember:** Always test firewall rules before applying to production! 🚀
