#!/usr/bin/env python3
"""
SimpleWall Core Firewall Engine
Real-time firewall with IP/domain blocking
"""

import os
import sys
import time
import json
import logging
import subprocess
import threading
import signal
import socket
import re
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
import yaml
import sqlite3
import ipaddress
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/var/log/simplewall/firewall.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('firewall_core')

class FirewallCore:
    def __init__(self, config_path='/etc/simplewall/config.yaml'):
        self.config = self.load_config(config_path)
        self.running = False
        self.chain_name = "SIMPLEWALL"
        self.ipset_name = "simplewall_blocked"
        self.blocked_ips = set()
        self.blocked_domains = set()
        self.rules = {}
        self.db_path = self.config['database']['path']
        self.init_database()
        
        # Ensure we're root
        if os.geteuid() != 0:
            logger.error("Must be run as root")
            sys.exit(1)
            
    def load_config(self, path: str) -> dict:
        """Load configuration from YAML file"""
        try:
            with open(path, 'r') as f:
                return yaml.safe_load(f)
        except FileNotFoundError:
            logger.warning(f"Config file {path} not found, using defaults")
            return self.get_default_config()
            
    def get_default_config(self) -> dict:
        """Return default configuration"""
        return {
            'firewall': {
                'default_policy': 'DROP',
                'logging': True,
                'log_level': 'INFO'
            },
            'database': {
                'path': '/var/lib/simplewall/firewall.db'
            }
        }
        
    def init_database(self):
        """Initialize SQLite database"""
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Create tables
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS rules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            rule_type TEXT NOT NULL,
            target TEXT NOT NULL,
            action TEXT NOT NULL,
            protocol TEXT,
            port TEXT,
            interface TEXT,
            source TEXT,
            destination TEXT,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            enabled BOOLEAN DEFAULT 1
        )
        ''')
        
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS blocked_ips (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ip_address TEXT UNIQUE NOT NULL,
            reason TEXT,
            source TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMP,
            permanent BOOLEAN DEFAULT 1
        )
        ''')
        
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS blocked_domains (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            domain TEXT UNIQUE NOT NULL,
            reason TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMP
        )
        ''')
        
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            source_ip TEXT,
            dest_ip TEXT,
            dest_port INTEGER,
            protocol TEXT,
            action TEXT,
            rule_id INTEGER,
            bytes INTEGER,
            interface TEXT
        )
        ''')
        
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        ''')
        
        conn.commit()
        conn.close()
        
    def execute_command(self, cmd: List[str], capture_output=True) -> Tuple[int, str]:
        """Execute shell command safely"""
        try:
            if capture_output:
                result = subprocess.run(cmd, capture_output=True, text=True)
                return result.returncode, result.stdout + result.stderr
            else:
                result = subprocess.run(cmd)
                return result.returncode, ""
        except Exception as e:
            logger.error(f"Command failed: {cmd} - {e}")
            return -1, str(e)
            
    def setup_iptables(self):
        """Initialize iptables chains and rules"""
        logger.info("Setting up iptables rules")
        
        # Create custom chain
        self.execute_command(['iptables', '-N', self.chain_name])
        
        # Add to INPUT chain
        self.execute_command(['iptables', '-C', 'INPUT', '-j', self.chain_name])
        ret, _ = self.execute_command(['iptables', '-C', 'INPUT', '-j', self.chain_name])
        if ret != 0:
            self.execute_command(['iptables', '-I', 'INPUT', '1', '-j', self.chain_name])
        
        # Add to FORWARD chain
        self.execute_command(['iptables', '-C', 'FORWARD', '-j', self.chain_name])
        ret, _ = self.execute_command(['iptables', '-C', 'FORWARD', '-j', self.chain_name])
        if ret != 0:
            self.execute_command(['iptables', '-I', 'FORWARD', '1', '-j', self.chain_name])
        
        # Create ipset for blocked IPs
        ret, _ = self.execute_command(['ipset', 'list', self.ipset_name])
        if ret != 0:
            self.execute_command(['ipset', 'create', self.ipset_name, 'hash:ip', 'timeout', '0'])
        
        # Add ipset match rule
        self.execute_command([
            'iptables', '-A', self.chain_name,
            '-m', 'set', '--match-set', self.ipset_name, 'src',
            '-j', 'DROP'
        ])
        
        # Allow established connections
        self.execute_command([
            'iptables', '-A', self.chain_name,
            '-m', 'state', '--state', 'ESTABLISHED,RELATED',
            '-j', 'ACCEPT'
        ])
        
        # Allow loopback
        self.execute_command([
            'iptables', '-A', self.chain_name,
            '-i', 'lo',
            '-j', 'ACCEPT'
        ])
        
        logger.info("iptables setup complete")
        
    def block_ip(self, ip: str, reason: str = "", permanent: bool = True, 
                 timeout: int = 0) -> bool:
        """Block an IP address"""
        try:
            # Validate IP
            ipaddress.ip_address(ip)
            
            # Add to ipset
            cmd = ['ipset', 'add', self.ipset_name, ip]
            if timeout > 0:
                cmd.extend(['timeout', str(timeout)])
            
            ret, output = self.execute_command(cmd)
            if ret == 0:
                # Add to database
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                expires_at = None
                if timeout > 0:
                    expires_at = datetime.now() + timedelta(seconds=timeout)
                
                cursor.execute('''
                INSERT OR REPLACE INTO blocked_ips 
                (ip_address, reason, permanent, expires_at, source)
                VALUES (?, ?, ?, ?, ?)
                ''', (ip, reason, permanent, expires_at, 'manual'))
                
                conn.commit()
                conn.close()
                
                self.blocked_ips.add(ip)
                logger.info(f"Blocked IP: {ip} - Reason: {reason}")
                return True
            else:
                logger.error(f"Failed to block IP {ip}: {output}")
                return False
                
        except ValueError:
            logger.error(f"Invalid IP address: {ip}")
            return False
            
    def unblock_ip(self, ip: str) -> bool:
        """Unblock an IP address"""
        try:
            ipaddress.ip_address(ip)
            
            # Remove from ipset
            ret, output = self.execute_command(['ipset', 'del', self.ipset_name, ip])
            
            if ret == 0 or "not in set" in output:
                # Remove from database
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                cursor.execute('DELETE FROM blocked_ips WHERE ip_address = ?', (ip,))
                conn.commit()
                conn.close()
                
                self.blocked_ips.discard(ip)
                logger.info(f"Unblocked IP: {ip}")
                return True
            else:
                logger.error(f"Failed to unblock IP {ip}: {output}")
                return False
                
        except ValueError:
            logger.error(f"Invalid IP address: {ip}")
            return False
            
    def block_domain(self, domain: str, reason: str = "") -> bool:
        """Block a domain by resolving and blocking all IPs"""
        try:
            # Resolve domain to IPs
            ips = set()
            try:
                for record in socket.getaddrinfo(domain, None):
                    ip = record[4][0]
                    if ip:
                        ips.add(ip)
            except socket.gaierror:
                logger.warning(f"Could not resolve domain: {domain}")
                return False
            
            # Block all resolved IPs
            success = True
            for ip in ips:
                if not self.block_ip(ip, f"Domain: {domain} - {reason}"):
                    success = False
            
            # Add to blocked domains database
            if success:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                cursor.execute('''
                INSERT OR REPLACE INTO blocked_domains (domain, reason)
                VALUES (?, ?)
                ''', (domain, reason))
                conn.commit()
                conn.close()
                
                self.blocked_domains.add(domain)
                logger.info(f"Blocked domain: {domain} -> IPs: {', '.join(ips)}")
            
            return success
            
        except Exception as e:
            logger.error(f"Failed to block domain {domain}: {e}")
            return False
            
    def unblock_domain(self, domain: str) -> bool:
        """Unblock a domain"""
        try:
            # Find IPs associated with domain and unblock them
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Get all IPs blocked for this domain
            cursor.execute('''
            SELECT ip_address FROM blocked_ips 
            WHERE reason LIKE ?
            ''', (f'%Domain: {domain}%',))
            
            ips = [row[0] for row in cursor.fetchall()]
            
            # Unblock each IP
            for ip in ips:
                self.unblock_ip(ip)
            
            # Remove from blocked domains
            cursor.execute('DELETE FROM blocked_domains WHERE domain = ?', (domain,))
            conn.commit()
            conn.close()
            
            self.blocked_domains.discard(domain)
            logger.info(f"Unblocked domain: {domain}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to unblock domain {domain}: {e}")
            return False
            
    def add_rule(self, rule_type: str, target: str, action: str, **kwargs) -> int:
        """Add a custom firewall rule"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
        INSERT INTO rules 
        (rule_type, target, action, protocol, port, interface, 
         source, destination, description, enabled)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            rule_type, target, action,
            kwargs.get('protocol'),
            kwargs.get('port'),
            kwargs.get('interface'),
            kwargs.get('source'),
            kwargs.get('destination'),
            kwargs.get('description', ''),
            kwargs.get('enabled', True)
        ))
        
        rule_id = cursor.lastrowid
        
        # Apply rule to iptables if enabled
        if kwargs.get('enabled', True):
            self.apply_rule(rule_id, cursor)
        
        conn.commit()
        conn.close()
        
        logger.info(f"Added rule #{rule_id}: {rule_type} {target} -> {action}")
        return rule_id
        
    def apply_rule(self, rule_id: int, cursor=None):
        """Apply a rule to iptables"""
        close_conn = False
        if cursor is None:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            close_conn = True
        
        cursor.execute('SELECT * FROM rules WHERE id = ?', (rule_id,))
        rule = cursor.fetchone()
        
        if not rule:
            return
        
        # Build iptables command
        cmd = ['iptables', '-A', self.chain_name]
        
        # Add rule conditions
        if rule[4]:  # protocol
            cmd.extend(['-p', rule[4]])
        if rule[5]:  # port
            cmd.extend(['--dport', rule[5]])
        if rule[6]:  # interface
            cmd.extend(['-i', rule[6]])
        if rule[7]:  # source
            cmd.extend(['-s', rule[7]])
        if rule[8]:  # destination
            cmd.extend(['-d', rule[8]])
        
        # Action
        cmd.extend(['-j', rule[3]])  # action
        
        # Execute
        self.execute_command(cmd)
        
        if close_conn:
            conn.close()
            
    def delete_rule(self, rule_id: int) -> bool:
        """Delete a rule"""
        # Note: Removing from iptables is complex
        # We'll just disable it in database
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('UPDATE rules SET enabled = 0 WHERE id = ?', (rule_id,))
        conn.commit()
        
        # Remove from iptables (simplified - would need tracking of rule numbers)
        # This is a simplified implementation
        
        conn.close()
        logger.info(f"Disabled rule #{rule_id}")
        return True
        
    def get_traffic_stats(self) -> Dict:
        """Get traffic statistics"""
        stats = {}
        
        # Get iptables counters
        ret, output = self.execute_command(['iptables', '-L', '-n', '-v', '-x'])
        if ret == 0:
            lines = output.split('\n')
            for line in lines:
                if 'Chain' in line or not line.strip():
                    continue
                parts = line.split()
                if len(parts) >= 8:
                    pkts = parts[0]
                    bytes_val = parts[1]
                    target = parts[2]
                    protocol = parts[3]
                    # Parse and add to stats
        
        # Get connection count
        ret, output = self.execute_command(['ss', '-tun'])
        stats['connections'] = len(output.strip().split('\n')) - 1
        
        # Get bandwidth usage (simplified)
        stats['bandwidth'] = self.get_bandwidth_usage()
        
        return stats
        
    def get_bandwidth_usage(self) -> Dict:
        """Get bandwidth usage per interface"""
        bandwidth = {}
        
        interfaces = ['eth0', 'wlan0']  # Default interfaces
        for iface in interfaces:
            try:
                with open(f'/sys/class/net/{iface}/statistics/rx_bytes', 'r') as f:
                    rx = int(f.read().strip())
                with open(f'/sys/class/net/{iface}/statistics/tx_bytes', 'r') as f:
                    tx = int(f.read().strip())
                bandwidth[iface] = {'rx': rx, 'tx': tx}
            except:
                pass
        
        return bandwidth
        
    def start_monitor(self):
        """Start traffic monitoring thread"""
        self.monitor_thread = threading.Thread(target=self.monitor_traffic, daemon=True)
        self.monitor_thread.start()
        
    def monitor_traffic(self):
        """Monitor traffic in real-time"""
        while self.running:
            try:
                # Log connection attempts from blocked IPs
                self.check_logs()
                time.sleep(1)  # Check every second
            except Exception as e:
                logger.error(f"Monitor error: {e}")
                time.sleep(5)
                
    def check_logs(self):
        """Check system logs for blocked traffic"""
        # This would parse /var/log/kern.log or use ulogd
        # Simplified implementation
        pass
        
    def save_state(self):
        """Save current state to disk"""
        state = {
            'blocked_ips': list(self.blocked_ips),
            'blocked_domains': list(self.blocked_domains),
            'timestamp': datetime.now().isoformat()
        }
        
        state_path = '/var/lib/simplewall/state.json'
        with open(state_path, 'w') as f:
            json.dump(state, f)
            
    def load_state(self):
        """Load state from disk"""
        state_path = '/var/lib/simplewall/state.json'
        try:
            with open(state_path, 'r') as f:
                state = json.load(f)
                self.blocked_ips = set(state.get('blocked_ips', []))
                self.blocked_domains = set(state.get('blocked_domains', []))
        except FileNotFoundError:
            logger.info("No saved state found")
            
    def start(self):
        """Start the firewall"""
        if self.running:
            logger.warning("Firewall already running")
            return
            
        logger.info("Starting SimpleWall firewall")
        self.running = True
        
        # Setup iptables
        self.setup_iptables()
        
        # Load blocked IPs from database
        self.load_blocked_ips()
        
        # Start monitoring
        self.start_monitor()
        
        logger.info("SimpleWall firewall started")
        
        # Keep running
        try:
            while self.running:
                time.sleep(1)
        except KeyboardInterrupt:
            self.stop()
            
    def load_blocked_ips(self):
        """Load blocked IPs from database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('SELECT ip_address FROM blocked_ips WHERE permanent = 1 OR expires_at > datetime("now")')
        rows = cursor.fetchall()
        
        for row in rows:
            ip = row[0]
            self.block_ip(ip, "Loaded from database")
        
        conn.close()
        
    def stop(self):
        """Stop the firewall"""
        logger.info("Stopping SimpleWall firewall")
        self.running = False
        
        # Save state
        self.save_state()
        
        # Cleanup (optional - we might want to keep rules)
        # self.execute_command(['iptables', '-F', self.chain_name])
        # self.execute_command(['iptables', '-X', self.chain_name])
        
        logger.info("SimpleWall firewall stopped")
        sys.exit(0)
        
    def status(self) -> Dict:
        """Get firewall status"""
        return {
            'running': self.running,
            'blocked_ips_count': len(self.blocked_ips),
            'blocked_domains_count': len(self.blocked_domains),
            'chain_exists': self.chain_exists(),
            'ipset_exists': self.ipset_exists()
        }
        
    def chain_exists(self) -> bool:
        """Check if our chain exists"""
        ret, _ = self.execute_command(['iptables', '-L', self.chain_name, '-n'])
        return ret == 0
        
    def ipset_exists(self) -> bool:
        """Check if our ipset exists"""
        ret, _ = self.execute_command(['ipset', 'list', self.ipset_name])
        return ret == 0

def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='SimpleWall Firewall Core')
    parser.add_argument('action', choices=['start', 'stop', 'restart', 'status', 'block', 'unblock'],
                        help='Action to perform')
    parser.add_argument('--ip', help='IP address for block/unblock')
    parser.add_argument('--domain', help='Domain for block/unblock')
    parser.add_argument('--reason', help='Reason for blocking')
    parser.add_argument('--config', default='/etc/simplewall/config.yaml',
                        help='Configuration file path')
    
    args = parser.parse_args()
    
    firewall = FirewallCore(args.config)
    
    if args.action == 'start':
        firewall.start()
    elif args.action == 'stop':
        firewall.stop()
    elif args.action == 'restart':
        firewall.stop()
        time.sleep(1)
        firewall.start()
    elif args.action == 'status':
        status = firewall.status()
        print(json.dumps(status, indent=2))
    elif args.action == 'block':
        if args.ip:
            firewall.block_ip(args.ip, args.reason or "")
        elif args.domain:
            firewall.block_domain(args.domain, args.reason or "")
    elif args.action == 'unblock':
        if args.ip:
            firewall.unblock_ip(args.ip)
        elif args.domain:
            firewall.unblock_domain(args.domain)

if __name__ == '__main__':
    main()