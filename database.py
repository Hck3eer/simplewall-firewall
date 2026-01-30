#!/usr/bin/env python3
"""
Database initialization and management for SimpleWall
"""

import sqlite3
import os
import sys
import hashlib
import secrets
from datetime import datetime
from pathlib import Path

class DatabaseManager:
    def __init__(self, db_path='/var/lib/simplewall/firewall.db'):
        self.db_path = db_path
        self.ensure_directories()
        
    def ensure_directories(self):
        """Create necessary directories"""
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        Path('/var/log/simplewall').mkdir(parents=True, exist_ok=True)
        Path('/var/backup/simplewall').mkdir(parents=True, exist_ok=True)
        
    def initialize(self):
        """Initialize database with all tables"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Enable foreign keys
        cursor.execute('PRAGMA foreign_keys = ON')
        
        # Users table
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            email TEXT,
            full_name TEXT,
            is_admin BOOLEAN DEFAULT 0,
            is_active BOOLEAN DEFAULT 1,
            last_login TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        ''')
        
        # Login attempts (for brute force protection)
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS login_attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            ip_address TEXT NOT NULL,
            success BOOLEAN DEFAULT 0,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        ''')
        
        # Sessions
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT UNIQUE NOT NULL,
            user_id INTEGER,
            ip_address TEXT,
            user_agent TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        )
        ''')
        
        # Firewall rules (already in firewall_core.py, but consolidated here)
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS rules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            rule_type TEXT NOT NULL,  -- 'ip', 'port', 'protocol', 'domain'
            target TEXT NOT NULL,
            action TEXT NOT NULL,     -- 'ALLOW', 'DENY', 'REJECT'
            protocol TEXT,
            port TEXT,
            interface TEXT,
            source TEXT,
            destination TEXT,
            description TEXT,
            priority INTEGER DEFAULT 0,
            enabled BOOLEAN DEFAULT 1,
            schedule_start TEXT,
            schedule_end TEXT,
            created_by INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (created_by) REFERENCES users (id)
        )
        ''')
        
        # Rule categories
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS rule_categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            description TEXT,
            color TEXT DEFAULT '#007bff'
        )
        ''')
        
        # Rule to category mapping
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS rule_category_map (
            rule_id INTEGER,
            category_id INTEGER,
            PRIMARY KEY (rule_id, category_id),
            FOREIGN KEY (rule_id) REFERENCES rules (id) ON DELETE CASCADE,
            FOREIGN KEY (category_id) REFERENCES rule_categories (id) ON DELETE CASCADE
        )
        ''')
        
        # Blocked IPs
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS blocked_ips (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ip_address TEXT UNIQUE NOT NULL,
            subnet_mask INTEGER DEFAULT 32,
            reason TEXT,
            source TEXT DEFAULT 'manual',  -- 'manual', 'automatic', 'import'
            threat_level INTEGER DEFAULT 1, -- 1=low, 2=medium, 3=high, 4=critical
            country_code TEXT,
            as_number INTEGER,
            created_by INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMP,
            permanent BOOLEAN DEFAULT 0,
            is_active BOOLEAN DEFAULT 1,
            FOREIGN KEY (created_by) REFERENCES users (id)
        )
        ''')
        
        # Blocked domains
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS blocked_domains (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            domain TEXT UNIQUE NOT NULL,
            reason TEXT,
            category TEXT,  -- 'malware', 'phishing', 'ads', 'social', 'gambling'
            source TEXT DEFAULT 'manual',
            created_by INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMP,
            permanent BOOLEAN DEFAULT 0,
            is_active BOOLEAN DEFAULT 1,
            FOREIGN KEY (created_by) REFERENCES users (id)
        )
        ''')
        
        # Firewall logs
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            source_ip TEXT,
            source_port INTEGER,
            dest_ip TEXT,
            dest_port INTEGER,
            protocol TEXT,
            action TEXT,  -- 'ALLOW', 'DENY', 'REJECT'
            rule_id INTEGER,
            bytes INTEGER DEFAULT 0,
            packets INTEGER DEFAULT 0,
            interface TEXT,
            tcp_flags TEXT,
            country_code TEXT,
            city TEXT,
            is_threat BOOLEAN DEFAULT 0,
            threat_type TEXT,
            processed BOOLEAN DEFAULT 0,
            FOREIGN KEY (rule_id) REFERENCES rules (id)
        )
        ''')
        
        # Create index for faster log queries
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_logs_timestamp ON logs(timestamp)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_logs_source_ip ON logs(source_ip)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_logs_action ON logs(action)')
        
        # Settings
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS settings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL,
            key TEXT NOT NULL,
            value TEXT,
            data_type TEXT DEFAULT 'string',  -- 'string', 'integer', 'boolean', 'json'
            description TEXT,
            is_secure BOOLEAN DEFAULT 0,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(category, key)
        )
        ''')
        
        # System events/audit log
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            user_id INTEGER,
            action TEXT NOT NULL,  -- 'login', 'logout', 'create', 'update', 'delete'
            resource_type TEXT,    -- 'rule', 'ip', 'domain', 'setting'
            resource_id TEXT,
            details TEXT,
            ip_address TEXT,
            user_agent TEXT,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
        ''')
        
        # Bandwidth usage
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS bandwidth_usage (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            interface TEXT NOT NULL,
            bytes_in BIGINT DEFAULT 0,
            bytes_out BIGINT DEFAULT 0,
            packets_in INTEGER DEFAULT 0,
            packets_out INTEGER DEFAULT 0
        )
        ''')
        
        # Create index for bandwidth queries
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_bandwidth_timestamp ON bandwidth_usage(timestamp)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_bandwidth_interface ON bandwidth_usage(interface)')
        
        # GeoIP data cache
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS geoip_cache (
            ip_address TEXT PRIMARY KEY,
            country_code TEXT,
            country_name TEXT,
            region TEXT,
            city TEXT,
            latitude REAL,
            longitude REAL,
            isp TEXT,
            as_number INTEGER,
            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        ''')
        
        # Threat intelligence feeds
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS threat_feeds (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            url TEXT NOT NULL,
            type TEXT,  -- 'ip', 'domain', 'url'
            update_interval INTEGER DEFAULT 3600,
            last_update TIMESTAMP,
            is_active BOOLEAN DEFAULT 1,
            description TEXT
        )
        ''')
        
        # Backup history
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS backups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            size_bytes INTEGER,
            backup_type TEXT,  -- 'full', 'rules', 'config'
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            created_by INTEGER,
            notes TEXT,
            FOREIGN KEY (created_by) REFERENCES users (id)
        )
        ''')
        
        conn.commit()
        
        # Insert default data
        self.insert_default_data(cursor)
        
        conn.commit()
        conn.close()
        
        print(f"Database initialized at {self.db_path}")
        
    def insert_default_data(self, cursor):
        """Insert default data into tables"""
        
        # Default admin user (password: admin123)
        # In production, this should be changed immediately
        admin_password = self.hash_password('admin123')
        cursor.execute('''
        INSERT OR IGNORE INTO users 
        (username, password_hash, email, is_admin, is_active)
        VALUES (?, ?, ?, ?, ?)
        ''', ('admin', admin_password, 'admin@localhost', 1, 1))
        
        # Default rule categories
        categories = [
            ('Security', 'Security-related rules', '#dc3545'),
            ('Network', 'Network management rules', '#007bff'),
            ('Application', 'Application-specific rules', '#28a745'),
            ('System', 'System service rules', '#6c757d'),
            ('Custom', 'User-defined custom rules', '#ffc107')
        ]
        
        cursor.executemany('''
        INSERT OR IGNORE INTO rule_categories (name, description, color)
        VALUES (?, ?, ?)
        ''', categories)
        
        # Default settings
        settings = [
            ('system', 'firewall_enabled', 'true', 'boolean', 'Enable firewall'),
            ('system', 'default_policy', 'DROP', 'string', 'Default firewall policy'),
            ('system', 'log_level', 'INFO', 'string', 'Logging level'),
            ('system', 'auto_backup', 'true', 'boolean', 'Automatic backups'),
            ('system', 'backup_interval', '24', 'integer', 'Backup interval in hours'),
            
            ('network', 'monitor_interfaces', 'eth0,wlan0', 'string', 'Interfaces to monitor'),
            ('network', 'bandwidth_limit', '100', 'integer', 'Bandwidth limit in Mbps'),
            ('network', 'dos_protection', 'true', 'boolean', 'Enable DoS protection'),
            ('network', 'dos_threshold', '100', 'integer', 'DoS threshold (packets/sec)'),
            
            ('security', 'bruteforce_protection', 'true', 'boolean', 'Enable brute force protection'),
            ('security', 'max_login_attempts', '5', 'integer', 'Maximum login attempts'),
            ('security', 'lockout_duration', '900', 'integer', 'Lockout duration in seconds'),
            ('security', 'require_strong_passwords', 'true', 'boolean', 'Require strong passwords'),
            
            ('web', 'session_timeout', '1800', 'integer', 'Web session timeout in seconds'),
            ('web', 'max_sessions_per_user', '3', 'integer', 'Maximum simultaneous sessions'),
            ('web', 'enable_2fa', 'false', 'boolean', 'Enable two-factor authentication'),
            
            ('logging', 'keep_logs_days', '30', 'integer', 'Days to keep logs'),
            ('logging', 'log_retention', 'true', 'boolean', 'Enable log retention'),
            ('logging', 'syslog_enabled', 'false', 'boolean', 'Forward logs to syslog'),
            
            ('threat', 'enable_threat_feeds', 'true', 'boolean', 'Enable threat intelligence feeds'),
            ('threat', 'auto_block_threats', 'true', 'boolean', 'Automatically block threats'),
            ('threat', 'threat_update_interval', '3600', 'integer', 'Threat feed update interval'),
            
            ('notification', 'email_alerts', 'false', 'boolean', 'Enable email alerts'),
            ('notification', 'alert_threshold', 'medium', 'string', 'Alert threshold level'),
            ('notification', 'slack_webhook', '', 'string', 'Slack webhook URL'),
            
            ('backup', 'backup_location', '/var/backup/simplewall', 'string', 'Backup location'),
            ('backup', 'max_backups', '10', 'integer', 'Maximum number of backups'),
            ('backup', 'compress_backups', 'true', 'boolean', 'Compress backup files'),
        ]
        
        cursor.executemany('''
        INSERT OR IGNORE INTO settings (category, key, value, data_type, description)
        VALUES (?, ?, ?, ?, ?)
        ''', settings)
        
        # Default threat feeds
        threat_feeds = [
            ('FireHOL Level 1', 'https://raw.githubusercontent.com/firehol/blocklist-ipsets/master/firehol_level1.netset', 'ip', 3600, 'Aggregated blocklist'),
            ('Emerging Threats', 'https://rules.emergingthreats.net/blockrules/compromised-ips.txt', 'ip', 7200, 'Compromised IPs'),
            ('Spamhaus Drop', 'https://www.spamhaus.org/drop/drop.txt', 'ip', 10800, 'Spam sources'),
            ('Malware Domain List', 'https://www.malwaredomainlist.com/hostslist/hosts.txt', 'domain', 14400, 'Malware domains'),
        ]
        
        cursor.executemany('''
        INSERT OR IGNORE INTO threat_feeds (name, url, type, update_interval, description)
        VALUES (?, ?, ?, ?, ?)
        ''', threat_feeds)
        
        print("Default data inserted")
        
    def hash_password(self, password):
        """Hash password using PBKDF2"""
        # In production, use proper password hashing like bcrypt or argon2
        # This is a simplified version
        salt = 'static_salt_change_in_production'
        return hashlib.pbkdf2_hmac(
            'sha256',
            password.encode('utf-8'),
            salt.encode('utf-8'),
            100000
        ).hex()
        
    def backup(self, backup_path=None):
        """Create a backup of the database"""
        if backup_path is None:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_path = f'/var/backup/simplewall/firewall_{timestamp}.db'
            
        Path(backup_path).parent.mkdir(parents=True, exist_ok=True)
        
        # Copy database file
        conn = sqlite3.connect(self.db_path)
        backup_conn = sqlite3.connect(backup_path)
        
        conn.backup(backup_conn)
        
        backup_conn.close()
        conn.close()
        
        size = os.path.getsize(backup_path)
        print(f"Backup created: {backup_path} ({size} bytes)")
        
        return backup_path
        
    def restore(self, backup_path):
        """Restore database from backup"""
        if not os.path.exists(backup_path):
            print(f"Backup file not found: {backup_path}")
            return False
            
        # Create backup of current database
        self.backup(f'{self.db_path}.pre_restore')
        
        # Restore from backup
        conn = sqlite3.connect(backup_path)
        restore_conn = sqlite3.connect(self.db_path)
        
        conn.backup(restore_conn)
        
        restore_conn.close()
        conn.close()
        
        print(f"Database restored from: {backup_path}")
        return True
        
    def vacuum(self):
        """Optimize database"""
        conn = sqlite3.connect(self.db_path)
        conn.execute('VACUUM')
        conn.close()
        print("Database optimized")
        
    def cleanup_old_data(self, days=30):
        """Clean up old data"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Delete old logs
        cursor.execute('''
        DELETE FROM logs 
        WHERE timestamp < datetime('now', ?)
        ''', (f'-{days} days',))
        
        log_count = cursor.rowcount
        
        # Delete old bandwidth records
        cursor.execute('''
        DELETE FROM bandwidth_usage 
        WHERE timestamp < datetime('now', ?)
        ''', (f'-{days} days',))
        
        bandwidth_count = cursor.rowcount
        
        # Delete expired blocked IPs
        cursor.execute('''
        DELETE FROM blocked_ips 
        WHERE permanent = 0 
        AND expires_at < datetime('now')
        AND is_active = 1
        ''')
        
        ip_count = cursor.rowcount
        
        # Delete expired blocked domains
        cursor.execute('''
        DELETE FROM blocked_domains 
        WHERE permanent = 0 
        AND expires_at < datetime('now')
        AND is_active = 1
        ''')
        
        domain_count = cursor.rowcount
        
        # Delete old audit logs
        cursor.execute('''
        DELETE FROM audit_log 
        WHERE timestamp < datetime('now', ?)
        ''', (f'-{days*3} days',))
        
        audit_count = cursor.rowcount
        
        conn.commit()
        conn.close()
        
        print(f"Cleanup completed:")
        print(f"  - Logs removed: {log_count}")
        print(f"  - Bandwidth records removed: {bandwidth_count}")
        print(f"  - Expired IPs removed: {ip_count}")
        print(f"  - Expired domains removed: {domain_count}")
        print(f"  - Old audit logs removed: {audit_count}")
        
    def get_stats(self):
        """Get database statistics"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        stats = {}
        
        # Get table sizes
        tables = ['users', 'rules', 'blocked_ips', 'blocked_domains', 
                 'logs', 'bandwidth_usage', 'audit_log']
        
        for table in tables:
            cursor.execute(f'SELECT COUNT(*) FROM {table}')
            stats[f'{table}_count'] = cursor.fetchone()[0]
            
        # Get database size
        stats['db_size_bytes'] = os.path.getsize(self.db_path)
        
        # Get index info
        cursor.execute('''
        SELECT name, tbl_name, sql 
        FROM sqlite_master 
        WHERE type = 'index'
        ''')
        stats['indexes'] = cursor.fetchall()
        
        conn.close()
        return stats

def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='SimpleWall Database Manager')
    parser.add_argument('action', choices=['init', 'backup', 'restore', 'vacuum', 'cleanup', 'stats', 'reset'],
                       help='Action to perform')
    parser.add_argument('--db-path', default='/var/lib/simplewall/firewall.db',
                       help='Database file path')
    parser.add_argument('--backup-file', help='Backup file for restore')
    parser.add_argument('--days', type=int, default=30,
                       help='Days for cleanup (default: 30)')
    
    args = parser.parse_args()
    
    db = DatabaseManager(args.db_path)
    
    if args.action == 'init':
        db.initialize()
    elif args.action == 'backup':
        db.backup()
    elif args.action == 'restore':
        if not args.backup_file:
            print("Error: --backup-file required for restore")
            sys.exit(1)
        db.restore(args.backup_file)
    elif args.action == 'vacuum':
        db.vacuum()
    elif args.action == 'cleanup':
        db.cleanup_old_data(args.days)
    elif args.action == 'stats':
        stats = db.get_stats()
        for key, value in stats.items():
            if isinstance(value, list):
                print(f"{key}:")
                for item in value:
                    print(f"  {item}")
            else:
                print(f"{key}: {value}")
    elif args.action == 'reset':
        confirm = input("Are you sure you want to reset the database? This will delete all data! (yes/no): ")
        if confirm.lower() == 'yes':
            os.remove(args.db_path)
            db.initialize()
            print("Database reset complete")
        else:
            print("Reset cancelled")

if __name__ == '__main__':
    main()