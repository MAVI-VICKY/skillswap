import os
from functools import wraps
from flask import request, jsonify, g
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

SECRET_KEY = os.environ.get("SECRET_KEY", "skillswap-dev-secret-key-change-me")
TOKEN_MAX_AGE = 60 * 60 * 24 * 14  # 14 days


def _serializer():
    return URLSafeTimedSerializer(SECRET_KEY, salt="skillswap-auth-v1")


def generate_token(user_id, email):
    return _serializer().dumps({"user_id": user_id, "email": email})


def verify_token(token):
    if not token:
        return None
    try:
        data = _serializer().loads(token, max_age=TOKEN_MAX_AGE)
        return data
    except (BadSignature, SignatureExpired):
        return None


def get_token_from_request():
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    cookie_token = request.cookies.get("skillswap_token")
    if cookie_token:
        return cookie_token
    return request.args.get("token")


def require_auth(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        token = get_token_from_request()
        payload = verify_token(token)
        if not payload:
            return jsonify({"error": "Authentication required", "code": "UNAUTHORIZED"}), 401
        g.current_user_id = payload["user_id"]
        g.current_user_email = payload["email"]
        return fn(*args, **kwargs)
    return wrapper
