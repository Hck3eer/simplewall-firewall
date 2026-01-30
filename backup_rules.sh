#!/bin/bash
# Backup firewall rules

BACKUP_DIR="/var/backup/simplewall"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
BACKUP_FILE="$BACKUP_DIR/rules_$TIMESTAMP.json"

# Ensure backup directory exists
mkdir -p $BACKUP_DIR

# Export iptables rules
iptables-save > "$BACKUP_DIR/iptables_$TIMESTAMP.rules"
ipset save > "$BACKUP_DIR/ipset_$TIMESTAMP.rules" 2>/dev/null || true

# Export database
if [ -f "/var/lib/simplewall/firewall.db" ]; then
    sqlite3 /var/lib/simplewall/firewall.db .dump > "$BACKUP_DIR/database_$TIMESTAMP.sql"
fi

# Create JSON backup
python3 -c "
import json
import sqlite3
import subprocess

backup_data = {
    'timestamp': '$TIMESTAMP',
    'iptables': subprocess.getoutput('iptables-save'),
    'ipset': subprocess.getoutput('ipset save') if subprocess.call(['which', 'ipset'], stdout=subprocess.DEVNULL) == 0 else '',
    'database': {}
}

# Backup database content
try:
    conn = sqlite3.connect('/var/lib/simplewall/firewall.db')
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    tables = ['rules', 'blocked_ips', 'blocked_domains', 'logs', 'settings']
    for table in tables:
        cursor.execute(f'SELECT * FROM {table}')
        rows = cursor.fetchall()
        backup_data['database'][table] = [dict(row) for row in rows]
    
    conn.close()
except:
    pass

with open('$BACKUP_FILE', 'w') as f:
    json.dump(backup_data, f, indent=2)
"

# Compress backup
tar -czf "$BACKUP_DIR/full_backup_$TIMESTAMP.tar.gz" \
    "$BACKUP_DIR/iptables_$TIMESTAMP.rules" \
    "$BACKUP_DIR/ipset_$TIMESTAMP.rules" \
    "$BACKUP_DIR/database_$TIMESTAMP.sql" \
    "$BACKUP_FILE" \
    /etc/simplewall/config.yaml 2>/dev/null || true

# Cleanup old backups (keep last 10)
ls -t $BACKUP_DIR/full_backup_*.tar.gz 2>/dev/null | tail -n +11 | xargs rm -f 2>/dev/null || true
ls -t $BACKUP_DIR/rules_*.json 2>/dev/null | tail -n +11 | xargs rm -f 2>/dev/null || true

echo "Backup created: $BACKUP_DIR/full_backup_$TIMESTAMP.tar.gz"
echo "Rules count: $(iptables-save | grep -c '^-A')"