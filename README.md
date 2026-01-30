\# SimpleWall - Web-Based Firewall GUI



A lightweight, real-time web-based firewall management interface with 10+ pfSense-like features. Simple to implement and deploy.



\## Features

1\. \*\*Real-time IP/Website Blocking\*\* - Immediate blocking of IPs and domains

2\. \*\*Traffic Monitoring\*\* - Live traffic visualization

3\. \*\*Rule Management\*\* - Add/remove/edit firewall rules

4\. \*\*Port Management\*\* - Open/close specific ports

5\. \*\*Protocol Filtering\*\* - Block/allow specific protocols

6\. \*\*Log Viewer\*\* - Real-time firewall logs

7\. \*\*GeoIP Blocking\*\* - Block by country

8\. \*\*Schedule Rules\*\* - Time-based blocking

9\. \*\*Bandwidth Limiting\*\* - Rate limiting per IP

10\. \*\*Whitelist Management\*\* - Priority allow rules

11\. \*\*DoS Protection\*\* - Basic DDoS mitigation

12\. \*\*Backup/Restore\*\* - Rule backup functionality



\## Prerequisites

\- Linux system (Ubuntu/Debian/CentOS)

\- Python 3.8+

\- Root/sudo access

\- iptables installed



\## Quick Installation



```bash

\# 1. Clone or download the repository

git clone https://github.com/yourusername/simplewall-firewall.git

cd simplewall-firewall



\# 2. Make installation script executable

chmod +x install.sh



\# 3. Run installation (as root)

sudo ./install.sh

