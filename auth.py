import jwt
import datetime
from functools import wraps
from flask import request, jsonify

SECRET = "super-secret-key"

ACCESS_EXP = 15   # minutes
REFRESH_EXP = 7   # days


def generate_tokens(user):
    access_payload = {
        "user_id": user["id"],
        "role": user["role"],
        "type": "access",
        "exp": datetime.datetime.utcnow() + datetime.timedelta(minutes=ACCESS_EXP)
    }

    refresh_payload = {
        "user_id": user["id"],
        "type": "refresh",
        "exp": datetime.datetime.utcnow() + datetime.timedelta(days=REFRESH_EXP)
    }

    access = jwt.encode(access_payload, SECRET, algorithm="HS256")
    refresh = jwt.encode(refresh_payload, SECRET, algorithm="HS256")

    return access, refresh


def verify_token(token, expected_type="access"):
    try:
        data = jwt.decode(token, SECRET, algorithms=["HS256"])
        if data.get("type") != expected_type:
            return None
        return data
    except:
        return None


def require_auth(role=None):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            token = request.headers.get("Authorization")

            if not token:
                return jsonify({"status": "error", "message": "Unauthorized"}), 401

            token = token.replace("Bearer ", "")
            data = verify_token(token, "access")

            if not data:
                return jsonify({"status": "error", "message": "Invalid token"}), 401

            if role and data.get("role") != role:
                return jsonify({"status": "error", "message": "Forbidden"}), 403

            request.user = data
            return f(*args, **kwargs)

        return wrapper
    return decorator