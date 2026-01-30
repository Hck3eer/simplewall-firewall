#!/usr/bin/env python3
"""
SimpleWall Web GUI
Real-time web interface for firewall management
"""

from flask import Flask, render_template, request, jsonify, session, redirect, url_for, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
import sqlite3
import json
import logging
import subprocess
from datetime import datetime, timedelta
import threading
import time
from functools import wraps
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('FLASK_SECRET_KEY', 'change-this-in-production')

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('web_gui')

# Database path
DB_PATH = os.getenv('DATABASE_PATH', '/var/lib/simplewall/firewall.db')

# Login manager
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

class User(UserMixin):
    def __init__(self, id, username):
        self.id = id
        self.username = username

@login_manager.user_loader
def load_user(user_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('SELECT id, username FROM users WHERE id = ?', (user_id,))
    user_data = cursor.fetchone()
    conn.close()
    
    if user_data:
        return User(user_data[0], user_data[1])
    return None

def init_db():
    """Initialize database with default admin user"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Create users table if not exists
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        email TEXT,
        is_admin BOOLEAN DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # Check if admin user exists
    cursor.execute('SELECT COUNT(*) FROM users WHERE username = "admin"')
    if cursor.fetchone()[0] == 0:
        # Create default admin (password: admin123)
        cursor.execute('''
        INSERT INTO users (username, password_hash, is_admin)
        VALUES (?, ?, ?)
        ''', ('admin', 'pbkdf2:sha256:260000$...', 1))
    
    conn.commit()
    conn.close()

# Initialize database
init_db()

def requires_admin(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for('login'))
        # Check if user is admin (simplified)
        if current_user.username != 'admin':
            flash('Administrator privileges required', 'error')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated

@app.route('/')
@login_required
def index():
    return redirect(url_for('dashboard'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        # Simple authentication (in production, use proper password hashing)
        if username == 'admin' and password == 'admin123':
            user = User(1, 'admin')
            login_user(user)
            flash('Logged in successfully', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid credentials', 'error')
    
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out successfully', 'success')
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    """Main dashboard with statistics"""
    stats = get_firewall_stats()
    recent_logs = get_recent_logs(10)
    
    return render_template('dashboard.html', 
                          stats=stats, 
                          recent_logs=recent_logs)

@app.route('/rules')
@login_required
def rules():
    """Firewall rules management"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM rules ORDER BY id DESC')
    rules = cursor.fetchall()
    
    conn.close()
    
    return render_template('rules.html', rules=rules)

@app.route('/blocklist')
@login_required
def blocklist():
    """View and manage blocked IPs/domains"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM blocked_ips ORDER BY created_at DESC')
    blocked_ips = cursor.fetchall()
    
    cursor.execute('SELECT * FROM blocked_domains ORDER BY created_at DESC')
    blocked_domains = cursor.fetchall()
    
    conn.close()
    
    return render_template('blocklist.html', 
                          blocked_ips=blocked_ips,
                          blocked_domains=blocked_domains)

@app.route('/logs')
@login_required
def logs():
    """View firewall logs"""
    page = request.args.get('page', 1, type=int)
    per_page = 50
    offset = (page - 1) * per_page
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('''
    SELECT * FROM logs 
    ORDER BY timestamp DESC 
    LIMIT ? OFFSET ?
    ''', (per_page, offset))
    
    logs_data = cursor.fetchall()
    
    cursor.execute('SELECT COUNT(*) FROM logs')
    total = cursor.fetchone()[0]
    
    conn.close()
    
    total_pages = (total + per_page - 1) // per_page
    
    return render_template('logs.html', 
                          logs=logs_data,
                          page=page,
                          total_pages=total_pages)

@app.route('/settings')
@login_required
@requires_admin
def settings():
    """System settings"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM settings')
    settings_data = {row[0]: row[1] for row in cursor.fetchall()}
    
    conn.close()
    
    return render_template('settings.html', settings=settings_data)

@app.route('/reports')
@login_required
def reports():
    """Generate reports"""
    time_range = request.args.get('range', '24h')
    
    report_data = generate_report(time_range)
    
    return render_template('reports.html', 
                          report=report_data,
                          time_range=time_range)

# API Endpoints
@app.route('/api/block_ip', methods=['POST'])
@login_required
@requires_admin
def api_block_ip():
    """Block an IP address"""
    data = request.json
    ip = data.get('ip')
    reason = data.get('reason', '')
    
    if not ip:
        return jsonify({'error': 'IP address required'}), 400
    
    # Execute firewall command
    try:
        result = subprocess.run(
            ['sudo', 'simplewall-core', 'block', '--ip', ip, '--reason', reason],
            capture_output=True,
            text=True
        )
        
        if result.returncode == 0:
            return jsonify({'success': True, 'message': f'Blocked IP: {ip}'})
        else:
            return jsonify({'error': result.stderr}), 500
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/unblock_ip', methods=['POST'])
@login_required
@requires_admin
def api_unblock_ip():
    """Unblock an IP address"""
    data = request.json
    ip = data.get('ip')
    
    if not ip:
        return jsonify({'error': 'IP address required'}), 400
    
    try:
        result = subprocess.run(
            ['sudo', 'simplewall-core', 'unblock', '--ip', ip],
            capture_output=True,
            text=True
        )
        
        if result.returncode == 0:
            return jsonify({'success': True, 'message': f'Unblocked IP: {ip}'})
        else:
            return jsonify({'error': result.stderr}), 500
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/block_domain', methods=['POST'])
@login_required
@requires_admin
def api_block_domain():
    """Block a domain"""
    data = request.json
    domain = data.get('domain')
    reason = data.get('reason', '')
    
    if not domain:
        return jsonify({'error': 'Domain required'}), 400
    
    try:
        result = subprocess.run(
            ['sudo', 'simplewall-core', 'block', '--domain', domain, '--reason', reason],
            capture_output=True,
            text=True
        )
        
        if result.returncode == 0:
            return jsonify({'success': True, 'message': f'Blocked domain: {domain}'})
        else:
            return jsonify({'error': result.stderr}), 500
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/unblock_domain', methods=['POST'])
@login_required
@requires_admin
def api_unblock_domain():
    """Unblock a domain"""
    data = request.json
    domain = data.get('domain')
    
    if not domain:
        return jsonify({'error': 'Domain required'}), 400
    
    try:
        result = subprocess.run(
            ['sudo', 'simplewall-core', 'unblock', '--domain', domain],
            capture_output=True,
            text=True
        )
        
        if result.returncode == 0:
            return jsonify({'success': True, 'message': f'Unblocked domain: {domain}'})
        else:
            return jsonify({'error': result.stderr}), 500
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/add_rule', methods=['POST'])
@login_required
@requires_admin
def api_add_rule():
    """Add a custom firewall rule"""
    data = request.json
    
    required_fields = ['rule_type', 'target', 'action']
    for field in required_fields:
        if field not in data:
            return jsonify({'error': f'{field} is required'}), 400
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('''
    INSERT INTO rules 
    (rule_type, target, action, protocol, port, interface, 
     source, destination, description, enabled)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        data['rule_type'],
        data['target'],
        data['action'],
        data.get('protocol'),
        data.get('port'),
        data.get('interface'),
        data.get('source'),
        data.get('destination'),
        data.get('description', ''),
        data.get('enabled', True)
    ))
    
    rule_id = cursor.lastrowid
    conn.commit()
    conn.close()
    
    return jsonify({
        'success': True,
        'message': f'Rule #{rule_id} added',
        'rule_id': rule_id
    })

@app.route('/api/delete_rule/<int:rule_id>', methods=['DELETE'])
@login_required
@requires_admin
def api_delete_rule(rule_id):
    """Delete a rule"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('DELETE FROM rules WHERE id = ?', (rule_id,))
    conn.commit()
    
    deleted = cursor.rowcount > 0
    conn.close()
    
    if deleted:
        return jsonify({'success': True, 'message': f'Rule #{rule_id} deleted'})
    else:
        return jsonify({'error': 'Rule not found'}), 404

@app.route('/api/stats', methods=['GET'])
@login_required
def api_stats():
    """Get real-time statistics"""
    stats = get_firewall_stats()
    return jsonify(stats)

@app.route('/api/logs/realtime', methods=['GET'])
@login_required
def api_realtime_logs():
    """Get real-time logs (SSE)"""
    # This would implement Server-Sent Events for real-time logs
    # Simplified version returns recent logs
    logs = get_recent_logs(20)
    return jsonify(logs)

@app.route('/api/status', methods=['GET'])
@login_required
def api_status():
    """Get firewall status"""
    try:
        result = subprocess.run(
            ['sudo', 'simplewall-core', 'status'],
            capture_output=True,
            text=True
        )
        
        if result.returncode == 0:
            return jsonify(json.loads(result.stdout))
        else:
            return jsonify({'error': result.stderr}), 500
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/backup', methods=['POST'])
@login_required
@requires_admin
def api_backup():
    """Create backup of rules"""
    try:
        result = subprocess.run(
            ['sudo', 'simplewall-backup'],
            capture_output=True,
            text=True
        )
        
        if result.returncode == 0:
            return jsonify({
                'success': True,
                'message': 'Backup created successfully',
                'output': result.stdout
            })
        else:
            return jsonify({'error': result.stderr}), 500
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/traffic', methods=['GET'])
@login_required
def api_traffic():
    """Get traffic data for charts"""
    # This would return traffic data for visualization
    # Simplified version
    traffic_data = {
        'labels': ['00:00', '04:00', '08:00', '12:00', '16:00', '20:00'],
        'inbound': [100, 200, 150, 300, 250, 400],
        'outbound': [50, 100, 75, 150, 125, 200],
        'blocked': [10, 20, 15, 30, 25, 40]
    }
    return jsonify(traffic_data)

def get_firewall_stats():
    """Get firewall statistics"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    stats = {}
    
    # Count blocked IPs
    cursor.execute('SELECT COUNT(*) FROM blocked_ips')
    stats['blocked_ips'] = cursor.fetchone()[0]
    
    # Count blocked domains
    cursor.execute('SELECT COUNT(*) FROM blocked_domains')
    stats['blocked_domains'] = cursor.fetchone()[0]
    
    # Count rules
    cursor.execute('SELECT COUNT(*) FROM rules WHERE enabled = 1')
    stats['active_rules'] = cursor.fetchone()[0]
    
    # Recent blocks (last 24 hours)
    cursor.execute('''
    SELECT COUNT(*) FROM logs 
    WHERE action = 'BLOCK' 
    AND timestamp > datetime('now', '-1 day')
    ''')
    stats['recent_blocks'] = cursor.fetchone()[0]
    
    # Traffic stats (simplified)
    cursor.execute('''
    SELECT SUM(bytes) FROM logs 
    WHERE timestamp > datetime('now', '-1 hour')
    ''')
    traffic = cursor.fetchone()[0] or 0
    stats['hourly_traffic_mb'] = round(traffic / (1024 * 1024), 2)
    
    conn.close()
    
    # Add system stats
    try:
        # Get iptables rule count
        result = subprocess.run(
            ['sudo', 'iptables', '-L', '-n', '-v'],
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            lines = result.stdout.split('\n')
            stats['iptables_rules'] = len([l for l in lines if l.startswith(' ') and 'ACCEPT' in l or 'DROP' in l])
    except:
        stats['iptables_rules'] = 0
    
    return stats

def get_recent_logs(limit=10):
    """Get recent firewall logs"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('''
    SELECT timestamp, source_ip, dest_ip, dest_port, protocol, action, bytes
    FROM logs 
    ORDER BY timestamp DESC 
    LIMIT ?
    ''', (limit,))
    
    logs = cursor.fetchall()
    conn.close()
    
    return logs

def generate_report(time_range):
    """Generate a report for the given time range"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Calculate time filter
    if time_range == '24h':
        time_filter = "datetime('now', '-1 day')"
    elif time_range == '7d':
        time_filter = "datetime('now', '-7 days')"
    elif time_range == '30d':
        time_filter = "datetime('now', '-30 days')"
    else:
        time_filter = "datetime('now', '-1 day')"
    
    report = {}
    
    # Top blocked IPs
    cursor.execute(f'''
    SELECT source_ip, COUNT(*) as count 
    FROM logs 
    WHERE action = 'BLOCK' 
    AND timestamp > {time_filter}
    GROUP BY source_ip 
    ORDER BY count DESC 
    LIMIT 10
    ''')
    report['top_blocked_ips'] = cursor.fetchall()
    
    # Traffic by protocol
    cursor.execute(f'''
    SELECT protocol, SUM(bytes) as traffic
    FROM logs 
    WHERE timestamp > {time_filter}
    GROUP BY protocol
    ORDER BY traffic DESC
    ''')
    report['traffic_by_protocol'] = cursor.fetchall()
    
    # Hourly activity
    cursor.execute(f'''
    SELECT strftime('%H', timestamp) as hour, 
           COUNT(*) as events,
           SUM(CASE WHEN action = 'BLOCK' THEN 1 ELSE 0 END) as blocks
    FROM logs 
    WHERE timestamp > {time_filter}
    GROUP BY hour
    ORDER BY hour
    ''')
    report['hourly_activity'] = cursor.fetchall()
    
    conn.close()
    
    return report

# WebSocket/SSE for real-time updates (simplified)
@app.route('/api/updates')
@login_required
def api_updates():
    """Server-Sent Events for real-time updates"""
    def generate():
        while True:
            # Get updated stats
            stats = get_firewall_stats()
            yield f"data: {json.dumps(stats)}\n\n"
            time.sleep(5)  # Update every 5 seconds
    
    return Response(generate(), mimetype='text/event-stream')

if __name__ == '__main__':
    # Create necessary directories
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    
    # Run the app
    app.run(
        host=os.getenv('FLASK_HOST', '0.0.0.0'),
        port=int(os.getenv('FLASK_PORT', 5000)),
        debug=os.getenv('FLASK_DEBUG', 'false').lower() == 'true'
    )