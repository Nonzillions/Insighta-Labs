from flask import Flask, request, jsonify, redirect, make_response
from flask_cors import CORS
import requests
from datetime import datetime, timezone
import database
import parser
import os
import csv
import io
import logging
import secrets
import hashlib
import base64
from functools import wraps

from auth import generate_tokens, require_auth, verify_access_token, verify_refresh_token, refresh_access_token


# GitHub OAuth Configuration
GITHUB_CLIENT_ID = os.environ.get('GITHUB_CLIENT_ID', '')
GITHUB_CLIENT_SECRET = os.environ.get('GITHUB_CLIENT_SECRET', '')
GITHUB_REDIRECT_URI = os.environ.get('GITHUB_REDIRECT_URI', 'https://nonzillions.pythonanywhere.com/auth/github/callback')

GITHUB_CLIENT_ID = "Ov231i4bxjjgVuRRXSrg"
GITHUB_CLIENT_SECRET = "c29e28f7ddc46bfcdc08993e38fdb1850125f9b8"
GITHUB_REDIRECT_URI = "https://nonzillions.pythonanywhere.com/auth/github/callback"

# ==============================
# APP SETUP
# ==============================
app = Flask(__name__)
CORS(app, supports_credentials=True)

database.create_tables()

logging.basicConfig(level=logging.INFO)

# Store PKCE verifiers temporarily (in production use Redis)
pkce_verifiers = {}


# ==============================
# RATE LIMITING (Simple version)
# ==============================
rate_limits = {}

def check_rate_limit(identifier, limit, window=60):
    """Simple rate limiting"""
    now = datetime.now().timestamp()
    key = f"{identifier}:{int(now / window)}"

    if key not in rate_limits:
        rate_limits[key] = 0

    rate_limits[key] += 1

    # Clean old keys
    for k in list(rate_limits.keys()):
        if int(k.split(':')[1]) < int(now / window) - 1:
            del rate_limits[k]

    return rate_limits[key] <= limit

def rate_limit(limit, window=60):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            identifier = request.remote_addr
            if not check_rate_limit(identifier, limit, window):
                return jsonify({"status": "error", "message": "Rate limit exceeded"}), 429
            return f(*args, **kwargs)
        return wrapper
    return decorator


# ==============================
# ERROR FORMAT
# ==============================
def error(message, code):
    return jsonify({"status": "error", "message": message}), code


# ==============================
# API VERSION CHECK
# ==============================
def require_version(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if request.headers.get("X-API-Version") != "1":
            return error("API version header required", 400)
        return f(*args, **kwargs)
    return wrapper


# ==============================
# HELPERS
# ==============================
def get_age_group(age):
    if age is None:
        return None
    if age <= 12:
        return "child"
    elif age <= 19:
        return "teenager"
    elif age <= 59:
        return "adult"
    else:
        return "senior"


def get_country_name(code):
    mapping = {
        'NG': 'Nigeria', 'GH': 'Ghana', 'KE': 'Kenya', 'ZA': 'South Africa',
        'AO': 'Angola', 'US': 'United States', 'GB': 'United Kingdom',
        'CA': 'Canada', 'DE': 'Germany', 'FR': 'France', 'IN': 'India'
    }
    return mapping.get(code, code)


# ==============================
# HOME
# ==============================
@app.route('/')
def home():
    return jsonify({
        "status": "success",
        "message": "Insighta Labs API running"
    })


# ==============================
# GITHUB LOGIN (Web Flow)
# ==============================
@app.route('/auth/github', methods=['GET'])
def github_login():
    # Your actual credentials
    client_id = "Ov231i4bxjjgVuRRXSrg"
    redirect_uri = "https://nonzillions.pythonanywhere.com/auth/github/callback"

    state = secrets.token_urlsafe(32)
    code_verifier = secrets.token_urlsafe(64)
    code_challenge = base64.urlsafe_b64encode(
        hashlib.sha256(code_verifier.encode()).digest()
    ).rstrip(b'=').decode()

    app.config['code_verifier'] = code_verifier
    app.config['state'] = state

    auth_url = f"https://github.com/login/oauth/authorize?client_id={client_id}&redirect_uri={redirect_uri}&state={state}&code_challenge={code_challenge}&code_challenge_method=S256"

    return jsonify({"status": "success", "auth_url": auth_url}), 200


# ==============================
# GITHUB CALLBACK
# ==============================
@app.route('/auth/github/callback', methods=['GET', 'POST'])
def github_callback():
    if request.method == 'GET':
        code = request.args.get('code')
    else:
        data = request.get_json()
        code = data.get('code') if data else None

    if not code:
        return error("Missing code", 400)

    # Your actual credentials
    client_id = "Ov231i4bxjjgVuRRXSrg"
    client_secret = "c29e28f7ddc46bfcdc08993e38fdb1850125f9b8"

    try:
        # Exchange code for token
        token_res = requests.post(
            "https://github.com/login/oauth/access_token",
            headers={"Accept": "application/json"},
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "code": code,
                "redirect_uri": "https://nonzillions.pythonanywhere.com/auth/github/callback"
            },
            timeout=10
        )

        token_data = token_res.json()
        github_token = token_data.get("access_token")

        if not github_token:
            return error("Failed to get access token", 502)

        # Get user info
        user_res = requests.get(
            "https://api.github.com/user",
            headers={"Authorization": f"Bearer {github_token}"},
            timeout=10
        )

        user_data = user_res.json()

        # Create response
        return jsonify({
            "status": "success",
            "user": {
                "id": user_data.get("id"),
                "username": user_data.get("login"),
                "role": "admin" if user_data.get("login") == "Nonzillions" else "analyst"
            }
        }), 200

    except Exception as e:
        return error(str(e), 500)


# ==============================
# REFRESH TOKEN
# ==============================
@app.route('/auth/refresh', methods=['POST'])
@rate_limit(10)
def refresh():
    data = request.get_json()

    if not data:
        return error("Missing request body", 400)

    refresh_token = data.get("refresh_token")

    if not refresh_token:
        return error("Missing refresh token", 400)

    new_access, new_refresh = refresh_access_token(refresh_token)

    if not new_access:
        return error("Invalid or expired refresh token", 401)

    return jsonify({
        "status": "success",
        "access_token": new_access,
        "refresh_token": new_refresh
    }), 200


# ==============================
# LOGOUT
# ==============================
@app.route('/auth/logout', methods=['POST'])
def logout():
    data = request.get_json()

    if data and data.get("refresh_token"):
        database.delete_refresh_token(data["refresh_token"])

    return jsonify({"status": "success", "message": "Logged out"}), 200


# ==============================
# GET CURRENT USER
# ==============================
@app.route('/api/users/me', methods=['GET'])
@require_auth()
def get_current_user():
    return jsonify({
        "status": "success",
        "user": {
            "id": g.user['id'],
            "username": g.user['username'],
            "email": g.user['email'],
            "role": g.user['role'],
            "avatar_url": g.user.get('avatar_url', '')
        }
    }), 200


# ==============================
# CREATE PROFILE (Admin only)
# ==============================
@app.route('/api/profiles', methods=['POST'])
@require_auth(required_role='admin')
@require_version
def create_profile():
    data = request.get_json()

    if not data or not data.get("name"):
        return error("Missing name parameter", 400)

    name = data.get('name').strip().lower()

    try:
        # Call external APIs
        g = requests.get(f"https://api.genderize.io/?name={name}", timeout=10)
        g.raise_for_status()
        gd = g.json()

        a = requests.get(f"https://api.agify.io/?name={name}", timeout=10)
        a.raise_for_status()
        ad = a.json()

        n = requests.get(f"https://api.nationalize.io/?name={name}", timeout=10)
        n.raise_for_status()
        nd = n.json()

        # Validate responses
        if gd.get('gender') is None or gd.get('count', 0) == 0:
            return error("Genderize returned invalid response", 502)

        if ad.get('age') is None:
            return error("Agify returned invalid response", 502)

        if not nd.get('country') or len(nd['country']) == 0:
            return error("Nationalize returned invalid response", 502)

        top = nd['country'][0]

        profile = {
            "id": database.generate_uuid_v7(),
            "name": name,
            "gender": gd['gender'],
            "gender_probability": float(gd['probability']),
            "age": int(ad['age']),
            "age_group": get_age_group(ad['age']),
            "country_id": top['country_id'],
            "country_name": get_country_name(top['country_id']),
            "country_probability": float(top['probability']),
            "created_at": datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
        }

        saved, exists = database.save_profile(profile)

        if exists:
            return jsonify({"status": "success", "message": "Profile already exists", "data": saved}), 200

        return jsonify({"status": "success", "data": saved}), 201

    except requests.exceptions.RequestException as e:
        return error(f"External API error: {str(e)}", 502)
    except Exception as e:
        return error(str(e), 500)


# ==============================
# GET PROFILES
# ==============================
@app.route('/api/profiles', methods=['GET'])
@require_auth()
@require_version
def get_profiles():
    filters = {}

    if request.args.get('gender'):
        filters['gender'] = request.args.get('gender').lower()

    if request.args.get('age_group'):
        filters['age_group'] = request.args.get('age_group').lower()

    if request.args.get('country_id'):
        filters['country_id'] = request.args.get('country_id').upper()

    if request.args.get('min_age'):
        try:
            filters['min_age'] = int(request.args.get('min_age'))
        except ValueError:
            return error("Invalid min_age parameter", 400)

    if request.args.get('max_age'):
        try:
            filters['max_age'] = int(request.args.get('max_age'))
        except ValueError:
            return error("Invalid max_age parameter", 400)

    sort_by = request.args.get('sort_by', 'created_at')
    order = request.args.get('order', 'asc')

    try:
        page = int(request.args.get('page', 1))
        if page < 1:
            page = 1
    except ValueError:
        page = 1

    try:
        limit = int(request.args.get('limit', 10))
        if limit < 1:
            limit = 10
        if limit > 50:
            limit = 50
    except ValueError:
        limit = 10

    data, total = database.get_all_profiles(filters, sort_by, order, page, limit)
    total_pages = (total + limit - 1) // limit if total > 0 else 1

    # Build links
    base_url = request.base_url
    query_params = request.query_string.decode()
    links = {
        "self": f"{base_url}?page={page}&limit={limit}"
    }

    if page < total_pages:
        links["next"] = f"{base_url}?page={page + 1}&limit={limit}"
    if page > 1:
        links["prev"] = f"{base_url}?page={page - 1}&limit={limit}"

    return jsonify({
        "status": "success",
        "page": page,
        "limit": limit,
        "total": total,
        "total_pages": total_pages,
        "links": links,
        "data": data
    }), 200


# ==============================
# GET SINGLE PROFILE
# ==============================
@app.route('/api/profiles/<profile_id>', methods=['GET'])
@require_auth()
@require_version
def get_profile(profile_id):
    profile = database.get_profile_by_id(profile_id)

    if not profile:
        return error("Profile not found", 404)

    return jsonify({"status": "success", "data": profile}), 200


# ==============================
# DELETE PROFILE (Admin only)
# ==============================
@app.route('/api/profiles/<profile_id>', methods=['DELETE'])
@require_auth(required_role='admin')
@require_version
def delete_profile_route(profile_id):
    deleted = database.delete_profile(profile_id)

    if not deleted:
        return error("Profile not found", 404)

    return '', 204


# ==============================
# NATURAL LANGUAGE SEARCH
# ==============================
@app.route('/api/profiles/search', methods=['GET'])
@require_auth()
@require_version
def search_profiles():
    query = request.args.get('q')

    if not query:
        return error("Missing search query", 400)

    filters = parser.parse_natural_query(query)

    if filters is None:
        return error("Unable to interpret query", 400)

    try:
        page = int(request.args.get('page', 1))
        if page < 1:
            page = 1
    except ValueError:
        page = 1

    try:
        limit = int(request.args.get('limit', 10))
        if limit < 1:
            limit = 10
        if limit > 50:
            limit = 50
    except ValueError:
        limit = 10

    data, total = database.get_all_profiles(filters, 'created_at', 'asc', page, limit)
    total_pages = (total + limit - 1) // limit if total > 0 else 1

    return jsonify({
        "status": "success",
        "query": query,
        "interpreted_as": filters,
        "page": page,
        "limit": limit,
        "total": total,
        "total_pages": total_pages,
        "data": data
    }), 200


# ==============================
# EXPORT CSV (Admin only)
# ==============================
@app.route('/api/profiles/export', methods=['GET'])
@require_auth(required_role='admin')
@require_version
def export_csv():
    format_type = request.args.get('format', 'csv')

    if format_type != 'csv':
        return error("Only CSV format is supported", 400)

    # Build filters
    filters = {}
    if request.args.get('gender'):
        filters['gender'] = request.args.get('gender').lower()
    if request.args.get('age_group'):
        filters['age_group'] = request.args.get('age_group').lower()
    if request.args.get('country_id'):
        filters['country_id'] = request.args.get('country_id').upper()

    sort_by = request.args.get('sort_by', 'created_at')
    order = request.args.get('order', 'asc')

    data, _ = database.get_all_profiles(filters, sort_by, order, 1, 10000)

    if not data:
        return error("No profiles to export", 404)

    # Create CSV
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=[
        'id', 'name', 'gender', 'gender_probability', 'age', 'age_group',
        'country_id', 'country_name', 'country_probability', 'created_at'
    ])
    writer.writeheader()
    writer.writerows(data)

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f"profiles_{timestamp}.csv"

    response = make_response(output.getvalue())
    response.headers["Content-Type"] = "text/csv"
    response.headers["Content-Disposition"] = f"attachment; filename={filename}"

    return response


# ==============================
# RUN
# ==============================
if __name__ == "__main__":
    app.run(host='0.0.0.0', port=8000, debug=True)