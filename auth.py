import jwt
import datetime
import secrets
from functools import wraps
from flask import request, jsonify, g
import database

SECRET = "super-secret-key-change-in-production"
ACCESS_EXP_MINUTES = 3
REFRESH_EXP_MINUTES = 5


def generate_tokens(user_id, role):
    """Generate access and refresh tokens"""
    
    # Access token (3 minutes)
    access_payload = {
        "user_id": user_id,
        "role": role,
        "type": "access",
        "exp": datetime.datetime.utcnow() + datetime.timedelta(minutes=ACCESS_EXP_MINUTES)
    }
    
    # Refresh token (5 minutes)
    refresh_token = secrets.token_urlsafe(64)
    refresh_expires = datetime.datetime.utcnow() + datetime.timedelta(minutes=REFRESH_EXP_MINUTES)
    
    access = jwt.encode(access_payload, SECRET, algorithm="HS256")
    
    # Store refresh token in database
    database.save_refresh_token(user_id, refresh_token, refresh_expires.isoformat())
    
    return access, refresh_token


def verify_access_token(token):
    """Verify and decode access token"""
    try:
        payload = jwt.decode(token, SECRET, algorithms=["HS256"])
        if payload.get("type") != "access":
            return None
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def verify_refresh_token(token):
    """Verify refresh token from database"""
    stored = database.get_refresh_token(token)
    if not stored:
        return None
    
    # Check expiry
    expires_at = datetime.datetime.fromisoformat(stored['expires_at'].replace('Z', '+00:00'))
    if expires_at < datetime.datetime.now(datetime.timezone.utc):
        database.delete_refresh_token(token)
        return None
    
    return stored


def refresh_access_token(refresh_token):
    """Issue new tokens using refresh token"""
    stored = verify_refresh_token(refresh_token)
    if not stored:
        return None, None
    
    # Get user
    user = database.get_user_by_id(stored['user_id'])
    if not user:
        return None, None
    
    # Invalidate old refresh token
    database.delete_refresh_token(refresh_token)
    
    # Create new tokens
    new_access, new_refresh = generate_tokens(user['id'], user['role'])
    
    return new_access, new_refresh


def require_auth(required_role=None):
    """Decorator to require authentication and optionally a specific role"""
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            # Get token from Authorization header
            auth_header = request.headers.get("Authorization")
            
            if not auth_header:
                return jsonify({"status": "error", "message": "Authentication required"}), 401
            
            # Extract token
            parts = auth_header.split()
            if len(parts) != 2 or parts[0].lower() != "bearer":
                return jsonify({"status": "error", "message": "Invalid authorization header"}), 401
            
            token = parts[1]
            
            # Verify token
            payload = verify_access_token(token)
            if not payload:
                return jsonify({"status": "error", "message": "Invalid or expired token"}), 401
            
            # Get user from database
            user = database.get_user_by_id(payload['user_id'])
            if not user:
                return jsonify({"status": "error", "message": "User not found"}), 401
            
            # Check if user is active
            if not user.get('is_active', True):
                return jsonify({"status": "error", "message": "Account disabled"}), 403
            
            # Check role if required
            if required_role and user['role'] != required_role and user['role'] != 'admin':
                return jsonify({"status": "error", "message": "Insufficient permissions"}), 403
            
            # Store user in request context
            g.user = user
            
            return f(*args, **kwargs)
        return wrapper
    return decorator