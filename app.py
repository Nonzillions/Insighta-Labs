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

from auth import generate_tokens, require_auth, verify_token

# ==============================
# APP SETUP
# ==============================
app = Flask(__name__)
CORS(app)

database.create_tables()

logging.basicConfig(level=logging.INFO)

# ==============================
# RATE LIMITING
# ==============================
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

limiter = Limiter(get_remote_address, app=app, default_limits=["60 per minute"])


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
# GITHUB LOGIN
# ==============================
@app.route('/auth/github')
@limiter.limit("10 per minute")
def github_login():
    client_id = os.getenv("GITHUB_CLIENT_ID")

    code_verifier = secrets.token_urlsafe(64)
    code_challenge = base64.urlsafe_b64encode(
        hashlib.sha256(code_verifier.encode()).digest()
    ).rstrip(b'=').decode()

    app.config['code_verifier'] = code_verifier

    return redirect(
        f"https://github.com/login/oauth/authorize"
        f"?client_id={client_id}"
        f"&redirect_uri={os.getenv('GITHUB_REDIRECT_URI')}"
        f"&code_challenge={code_challenge}"
        f"&code_challenge_method=S256"
    )


# ==============================
# GITHUB CALLBACK
# ==============================
@app.route('/auth/callback')
@limiter.limit("10 per minute")
def github_callback():
    code = request.args.get('code')

    if not code:
        return error("Missing code", 400)

    try:
        token_res = requests.post(
            "https://github.com/login/oauth/access_token",
            headers={"Accept": "application/json"},
            data={
                "client_id": os.getenv("GITHUB_CLIENT_ID"),
                "client_secret": os.getenv("GITHUB_CLIENT_SECRET"),
                "code": code,
                "redirect_uri": os.getenv("GITHUB_REDIRECT_URI"),
                "code_verifier": app.config.get("code_verifier")
            },
            timeout=5
        )

        token_data = token_res.json()
        github_token = token_data.get("access_token")

        if not github_token:
            return error("Failed to get access token", 502)

        user_res = requests.get(
            "https://api.github.com/user",
            headers={"Authorization": f"Bearer {github_token}"},
            timeout=5
        )

        user_data = user_res.json()

        if not user_data.get("id"):
            return error("Failed to fetch user", 502)

        role = "admin" if user_data.get("login") == "Nonzillions" else "analyst"

        # SAVE USER
        database.save_user({
            "id": database.generate_uuid_v7(),
            "github_id": str(user_data["id"]),
            "username": user_data.get("login"),
            "email": user_data.get("email"),
            "avatar_url": user_data.get("avatar_url"),
            "role": role,
            "is_active": 1,
            "last_login_at": datetime.now(timezone.utc).isoformat(),
            "created_at": datetime.now(timezone.utc).isoformat()
        })

        user = {
            "id": str(user_data["id"]),
            "role": role
        }

        access, refresh = generate_tokens(user)

        response = jsonify({
            "status": "success",
            "user": {
                "id": user["id"],
                "username": user_data.get("login"),
                "role": role
            }
        })

        response.set_cookie("access_token", access, httponly=True)
        response.set_cookie("refresh_token", refresh, httponly=True)

        return response

    except Exception as e:
        return error(str(e), 500)


# ==============================
# REFRESH TOKEN
# ==============================
@app.route('/auth/refresh', methods=['POST'])
@limiter.limit("10 per minute")
def refresh():
    token = request.json.get("refresh_token")

    if not token:
        return error("Missing refresh token", 400)

    data = verify_token(token, "refresh")

    if not data:
        return error("Invalid refresh token", 401)

    user = {
        "id": data["user_id"],
        "role": "analyst"
    }

    access, refresh = generate_tokens(user)

    return jsonify({
        "status": "success",
        "access_token": access,
        "refresh_token": refresh
    })


# ==============================
# LOGOUT
# ==============================
@app.route('/auth/logout', methods=['POST'])
@require_auth()
def logout():
    return jsonify({"status": "success"})


# ==============================
# CREATE PROFILE
# ==============================
@app.route('/api/v1/profiles', methods=['POST'])
@require_auth(role="admin")
@require_version
def create_profile():
    data = request.get_json()

    if not data or not data.get("name"):
        return error("Invalid name", 422)

    name = data.get('name').strip().lower()

    try:
        g = requests.get(f"https://api.genderize.io/?name={name}").json()
        a = requests.get(f"https://api.agify.io/?name={name}").json()
        n = requests.get(f"https://api.nationalize.io/?name={name}").json()

        top = n['country'][0]

        profile = {
            "id": database.generate_uuid_v7(),
            "name": name,
            "gender": g['gender'],
            "gender_probability": float(g['probability']),
            "age": int(a['age']),
            "age_group": get_age_group(a['age']),
            "country_id": top['country_id'],
            "country_name": get_country_name(top['country_id']),
            "country_probability": float(top['probability']),
            "created_at": datetime.now(timezone.utc).isoformat()
        }

        saved, _ = database.save_profile(profile)

        return jsonify({"status": "success", "data": saved}), 201

    except:
        return error("Server error", 500)


# ==============================
# GET PROFILES
# ==============================
@app.route('/api/v1/profiles', methods=['GET'])
@require_auth()
@require_version
def get_profiles():
    filters = {}

    if request.args.get('gender'):
        filters['gender'] = request.args.get('gender')

    if request.args.get('age_group'):
        filters['age_group'] = request.args.get('age_group')

    if request.args.get('country_id'):
        filters['country_id'] = request.args.get('country_id')

    if request.args.get('min_age'):
        filters['min_age'] = int(request.args.get('min_age'))

    if request.args.get('max_age'):
        filters['max_age'] = int(request.args.get('max_age'))

    sort_by = request.args.get('sort_by', 'created_at')
    order = request.args.get('order', 'asc')

    page = int(request.args.get('page', 1))
    limit = min(int(request.args.get('limit', 10)), 50)

    data, total = database.get_all_profiles(filters, sort_by, order, page, limit)

    total_pages = (total + limit - 1) // limit

    return jsonify({
        "status": "success",
        "page": page,
        "limit": limit,
        "total": total,
        "total_pages": total_pages,
        "links": {
            "self": f"/api/v1/profiles?page={page}&limit={limit}",
            "next": f"/api/v1/profiles?page={page+1}&limit={limit}" if page < total_pages else None,
            "prev": f"/api/v1/profiles?page={page-1}&limit={limit}" if page > 1 else None
        },
        "data": data
    })


# ==============================
# SEARCH
# ==============================
@app.route('/api/v1/profiles/search')
@require_auth()
@require_version
def search():
    query = request.args.get('q')

    if not query:
        return error("Missing search query", 400)

    filters = parser.parse_natural_query(query)

    data, total = database.get_all_profiles(filters, 'created_at', 'asc', 1, 10)

    return jsonify({
        "status": "success",
        "query": query,
        "interpreted_as": filters,
        "data": data,
        "total": total
    })


# ==============================
# EXPORT CSV
# ==============================
@app.route('/api/v1/profiles/export')
@require_auth(role="admin")
@require_version
def export_csv():
    data, _ = database.get_all_profiles({}, 'created_at', 'asc', 1, 10000)

    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=data[0].keys())
    writer.writeheader()
    writer.writerows(data)

    response = make_response(output.getvalue())
    response.headers["Content-Disposition"] = "attachment; filename=profiles.csv"
    response.headers["Content-type"] = "text/csv"

    return response


# ==============================
# DELETE PROFILE
# ==============================
@app.route('/api/v1/profiles/<id>', methods=['DELETE'])
@require_auth(role="admin")
@require_version
def delete(id):
    if not database.delete_profile(id):
        return error("Profile not found", 404)

    return '', 204


# ==============================
# RUN
# ==============================
if __name__ == "__main__":
    app.run(debug=True)