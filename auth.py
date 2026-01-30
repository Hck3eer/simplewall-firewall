#!/usr/bin/env python3
"""
Authentication and authorization module for SimpleWall
"""

import hashlib
import secrets
import time
from datetime import datetime, timedelta
import sqlite3
import ipaddress
from functools import wraps
from flask import request, session, g
import logging

logger = logging.getLogger('auth')

class AuthManager:
    def __init__(self, db_path='/var/lib/simplewall/firewall.db'):
        self.db_path = db_path
        self.max_attempts = 5
        self.lockout_time = 900  # 15 minutes
        self.session_timeout = 1800  # 30 minutes
        
    def authenticate(self, username, password, ip_address):
        """Authenticate a user"""
        # Check for brute force
        if self.is_ip_locked(ip_address):
            logger.warning(f"Login attempt from locked IP: {ip_address}")
            return False, "Too many failed attempts. Please try again later."
        
        # Check credentials
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
        SELECT id, password_hash, is_active, is_admin 
        FROM users 
        WHERE username = ?
        ''', (username,))
        
        user = cursor.fetchone()
        
        if not user:
            self.record_login_attempt(username, ip_address, False)
            conn.close()
            return False, "Invalid credentials"
        
        user_id, stored_hash, is_active, is_admin = user
        
        if not is_active:
            conn.close()
            return False, "Account is disabled"
        
        # Verify password (simplified - in production use proper hashing)
        if not self.verify_password(password, stored_hash):
            self.record_login_attempt(username, ip_address, False)
            conn.close()
            return False, "Invalid credentials"
        
        # Successful login
        self.record_login_attempt(username, ip_address, True)
        
        # Update last login
        cursor.execute('''
        UPDATE users 
        SET last_login = CURRENT_TIMESTAMP 
        WHERE id = ?
        ''', (user_id,))
        
        # Create session
        session_id = self.create_session(user_id, ip_address, 
                                        request.headers.get('User-Agent', ''))
        
        conn.commit()
        conn.close()
        
        logger.info(f"User {username} logged in from {ip_address}")
        return True, {
            'user_id': user_id,
            'username': username,
            'is_admin': bool(is_admin),
            'session_id': session_id
        }
    
    def verify_password(self, password, stored_hash):
        """Verify password against stored hash"""
        # Simplified - in production use bcrypt or argon2
        salt = 'static_salt_change_in_production'
        test_hash = hashlib.pbkdf2_hmac(
            'sha256',
            password.encode('utf-8'),
            salt.encode('utf-8'),
            100000
        ).hex()
        return test_hash == stored_hash
    
    def create_session(self, user_id, ip_address, user_agent):
        """Create a new session"""
        session_id = secrets.token_urlsafe(32)
        expires_at = datetime.now() + timedelta(seconds=self.session_timeout)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
        INSERT INTO sessions 
        (session_id, user_id, ip_address, user_agent, expires_at)
        VALUES (?, ?, ?, ?, ?)
        ''', (session_id, user_id, ip_address, user_agent, expires_at))
        
        conn.commit()
        conn.close()
        
        return session_id
    
    def validate_session(self, session_id, ip_address):
        """Validate a session"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
        SELECT s.user_id, s.expires_at, u.username, u.is_admin, u.is_active
        FROM sessions s
        JOIN users u ON s.user_id = u.id
        WHERE s.session_id = ? AND s.ip_address = ?
        ''', (session_id, ip_address))
        
        session_data = cursor.fetchone()
        
        if not session_data:
            conn.close()
            return False, "Invalid session"
        
        user_id, expires_at, username, is_admin, is_active = session_data
        
        # Check if session expired
        if datetime.strptime(expires_at, '%Y-%m-%d %H:%M:%S') < datetime.now():
            self.destroy_session(session_id)
            conn.close()
            return False, "Session expired"
        
        if not is_active:
            self.destroy_session(session_id)
            conn.close()
            return False, "Account disabled"
        
        # Update session expiry
        new_expires = datetime.now() + timedelta(seconds=self.session_timeout)
        cursor.execute('''
        UPDATE sessions 
        SET expires_at = ? 
        WHERE session_id = ?
        ''', (new_expires, session_id))
        
        conn.commit()
        conn.close()
        
        return True, {
            'user_id': user_id,
            'username': username,
            'is_admin': bool(is_admin)
        }
    
    def destroy_session(self, session_id):
        """Destroy a session"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('DELETE FROM sessions WHERE session_id = ?', (session_id,))
        conn.commit()
        conn.close()
    
    def record_login_attempt(self, username, ip_address, success):
        """Record a login attempt"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
        INSERT INTO login_attempts (username, ip_address, success)
        VALUES (?, ?, ?)
        ''', (username, ip_address, success))
        
        # Cleanup old attempts
        cursor.execute('''
        DELETE FROM login_attempts 
        WHERE timestamp < datetime('now', '-1 day')
        ''')
        
        conn.commit()
        conn.close()
        
        if not success:
            self.check_brute_force(ip_address)
    
    def check_brute_force(self, ip_address):
        """Check for brute force attempts"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
        SELECT COUNT(*) 
        FROM login_attempts 
        WHERE ip_address = ? 
        AND success = 0
        AND timestamp > datetime('now', ?)
        ''', (ip_address, f'-{self.lockout_time} seconds'))
        
        failed_attempts = cursor.fetchone()[0]
        conn.close()
        
        if failed_attempts >= self.max_attempts:
            self.lock_ip(ip_address)
            logger.warning(f"IP {ip_address} locked due to brute force attempts")
    
    def is_ip_locked(self, ip_address):
        """Check if IP is locked"""
        # Check recent failures
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
        SELECT COUNT(*) 
        FROM login_attempts 
        WHERE ip_address = ? 
        AND success = 0
        AND timestamp > datetime('now', ?)
        ''', (ip_address, f'-{self.lockout_time} seconds'))
        
        failed_attempts = cursor.fetchone()[0]
        conn.close()
        
        return failed_attempts >= self.max_attempts
    
    def lock_ip(self, ip_address):
        """Lock an IP address (for firewall integration)"""
        # This would integrate with the firewall to block the IP
        # For now, just log it
        logger.info(f"Would lock IP for brute force: {ip_address}")
        # In production: call firewall.block_ip(ip_address, "Brute force attempt")
    
    def create_user(self, username, password, email, is_admin=False):
        """Create a new user"""
        # Check if user exists
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('SELECT id FROM users WHERE username = ?', (username,))
        if cursor.fetchone():
            conn.close()
            return False, "Username already exists"
        
        # Hash password
        password_hash = self.hash_password(password)
        
        # Create user
        cursor.execute('''
        INSERT INTO users (username, password_hash, email, is_admin, is_active)
        VALUES (?, ?, ?, ?, ?)
        ''', (username, password_hash, email, is_admin, True))
        
        user_id = cursor.lastrowid
        
        # Log the action
        cursor.execute('''
        INSERT INTO audit_log (user_id, action, resource_type, resource_id, details)
        VALUES (?, ?, ?, ?, ?)
        ''', (user_id, 'create', 'user', user_id, f'User {username} created'))
        
        conn.commit()
        conn.close()
        
        logger.info(f"User created: {username}")
        return True, user_id
    
    def update_user(self, user_id, **kwargs):
        """Update user information"""
        allowed_fields = ['email', 'full_name', 'is_active', 'is_admin']
        updates = {}
        
        for field in allowed_fields:
            if field in kwargs:
                updates[field] = kwargs[field]
        
        if not updates:
            return False, "No valid fields to update"
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Build update query
        set_clause = ', '.join([f'{field} = ?' for field in updates.keys()])
        values = list(updates.values())
        values.append(user_id)
        
        cursor.execute(f'''
        UPDATE users 
        SET {set_clause}, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        ''', values)
        
        if cursor.rowcount == 0:
            conn.close()
            return False, "User not found"
        
        # Log the action
        cursor.execute('''
        INSERT INTO audit_log (user_id, action, resource_type, resource_id, details)
        VALUES (?, ?, ?, ?, ?)
        ''', (user_id, 'update', 'user', user_id, f'User updated: {updates}'))
        
        conn.commit()
        conn.close()
        
        logger.info(f"User {user_id} updated")
        return True, "User updated successfully"
    
    def change_password(self, user_id, old_password, new_password):
        """Change user password"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Get current password hash
        cursor.execute('SELECT password_hash FROM users WHERE id = ?', (user_id,))
        result = cursor.fetchone()
        
        if not result:
            conn.close()
            return False, "User not found"
        
        stored_hash = result[0]
        
        # Verify old password
        if not self.verify_password(old_password, stored_hash):
            conn.close()
            return False, "Current password is incorrect"
        
        # Update to new password
        new_hash = self.hash_password(new_password)
        cursor.execute('''
        UPDATE users 
        SET password_hash = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        ''', (new_hash, user_id))
        
        # Log the action
        cursor.execute('''
        INSERT INTO audit_log (user_id, action, resource_type, resource_id, details)
        VALUES (?, ?, ?, ?, ?)
        ''', (user_id, 'update', 'user', user_id, 'Password changed'))
        
        conn.commit()
        conn.close()
        
        logger.info(f"Password changed for user {user_id}")
        return True, "Password changed successfully"
    
    def hash_password(self, password):
        """Hash a password"""
        salt = 'static_salt_change_in_production'
        return hashlib.pbkdf2_hmac(
            'sha256',
            password.encode('utf-8'),
            salt.encode('utf-8'),
            100000
        ).hex()
    
    def check_permission(self, user_id, permission):
        """Check if user has permission"""
        # Simplified permission system
        # In production, implement a full RBAC system
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('SELECT is_admin FROM users WHERE id = ?', (user_id,))
        result = cursor.fetchone()
        
        conn.close()
        
        if not result:
            return False
        
        is_admin = result[0]
        
        # Admin has all permissions
        if is_admin:
            return True
        
        # Define permissions for non-admin users
        user_permissions = {
            'view_dashboard': True,
            'view_logs': True,
            'view_reports': True,
            'edit_own_profile': True,
            # Add more permissions as needed
        }
        
        return user_permissions.get(permission, False)
    
    def cleanup_sessions(self):
        """Clean up expired sessions"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
        DELETE FROM sessions 
        WHERE expires_at < CURRENT_TIMESTAMP
        ''')
        
        count = cursor.rowcount
        conn.commit()
        conn.close()
        
        logger.info(f"Cleaned up {count} expired sessions")
        return count

# Flask authentication decorators
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        auth = AuthManager()
        
        # Get session from cookie or header
        session_id = request.cookies.get('session_id') or \
                    request.headers.get('X-Session-ID')
        ip_address = request.remote_addr
        
        if not session_id:
            return {'error': 'Authentication required'}, 401
        
        valid, result = auth.validate_session(session_id, ip_address)
        
        if not valid:
            return {'error': result}, 401
        
        # Store user info in Flask g object
        g.user = result
        
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        auth = AuthManager()
        
        session_id = request.cookies.get('session_id') or \
                    request.headers.get('X-Session-ID')
        ip_address = request.remote_addr
        
        if not session_id:
            return {'error': 'Authentication required'}, 401
        
        valid, result = auth.validate_session(session_id, ip_address)
        
        if not valid:
            return {'error': result}, 401
        
        if not result.get('is_admin'):
            return {'error': 'Admin privileges required'}, 403
        
        g.user = result
        
        return f(*args, **kwargs)
    return decorated_function

def permission_required(permission):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            auth = AuthManager()
            
            session_id = request.cookies.get('session_id') or \
                        request.headers.get('X-Session-ID')
            ip_address = request.remote_addr
            
            if not session_id:
                return {'error': 'Authentication required'}, 401
            
            valid, result = auth.validate_session(session_id, ip_address)
            
            if not valid:
                return {'error': result}, 401
            
            user_id = result['user_id']
            
            if not auth.check_permission(user_id, permission):
                return {'error': 'Insufficient permissions'}, 403
            
            g.user = result
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

if __name__ == '__main__':
    # Test the auth module
    auth = AuthManager()
    
    # Create test user
    success, result = auth.create_user('test', 'test123', 'test@example.com')
    print(f"Create user: {success}, {result}")
    
    # Authenticate
    success, result = auth.authenticate('test', 'test123', '127.0.0.1')
    print(f"Authenticate: {success}, {result}")
    
    if success:
        # Validate session
        session_id = result['session_id']
        valid, user_info = auth.validate_session(session_id, '127.0.0.1')
        print(f"Validate session: {valid}, {user_info}")