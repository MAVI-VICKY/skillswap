import os
import re
import uuid
import json
import hashlib
import secrets
from urllib.parse import quote, urlencode
import urllib.request
import urllib.error
from datetime import datetime
from flask import (
    Flask, request, jsonify, g, render_template,
    send_from_directory, make_response, Response
)
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from markupsafe import escape as html_escape

from database import get_db, init_db, BASE_DIR, USE_POSTGRES
from auth import generate_token, require_auth, verify_token, get_token_from_request
from matcher import (
    compute_match_score, analyze_skill_gap,
    recommend_skills_for_user, SKLEARN_AVAILABLE, CAREER_BLUEPRINTS
)

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(BASE_DIR, ".env"))
except Exception:
    pass

app = Flask(__name__, template_folder="templates", static_folder="static")
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "skillswap-dev-secret-key-change-me")
UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", os.path.join(BASE_DIR, "uploads"))
if not os.path.isabs(UPLOAD_FOLDER):
    UPLOAD_FOLDER = os.path.join(BASE_DIR, UPLOAD_FOLDER)
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = int(os.environ.get("MAX_CONTENT_LENGTH_MB", 10)) * 1024 * 1024

ALLOWED_IMAGE_EXT = {"png", "jpg", "jpeg", "gif", "webp"}
ALLOWED_VIDEO_EXT = {"mp4", "mov", "mkv", "webm"}
ALLOWED_AUDIO_EXT = {"webm", "ogg", "mp3", "wav", "m4a", "aac"}
ALLOWED_DOC_EXT = {"pdf", "doc", "docx", "txt", "ppt", "pptx", "xls", "xlsx", "csv", "zip", "py", "js", "md"}

CORS(app, resources={r"/api/*": {"origins": "*"}}, supports_credentials=True)

init_db(seed=True)


# ---------- Helper Functions ----------

AVATAR_COLORS = ["#4F46E5", "#EC4899", "#0EA5E9", "#10B981", "#F59E0B", "#8B5CF6", "#14B8A6", "#F43F5E", "#6366F1", "#06B6D4"]


def _row_to_dict(row):
    return dict(row) if row is not None else None


def _get_user_skills(conn, user_id):
    rows = conn.execute(
        """
        SELECT us.id, us.skill_id, us.skill_type, us.proficiency, us.description,
               s.name, s.category, s.tags
        FROM user_skills us
        JOIN skills s ON s.id = us.skill_id
        WHERE us.user_id = ?
        ORDER BY s.name ASC
        """,
        (user_id,),
    ).fetchall()
    teach, learn = [], []
    for r in rows:
        item = dict(r)
        if item["skill_type"] == "teach":
            teach.append(item)
        else:
            learn.append(item)
    return teach, learn


def _get_user_stats(conn, user_id):
    rev = conn.execute(
        """
        SELECT COUNT(*) AS review_count,
               COALESCE(AVG(overall_rating), 0) AS avg_rating,
               COALESCE(AVG(teaching_rating), 0) AS avg_teaching,
               COALESCE(AVG(communication_rating), 0) AS avg_communication
        FROM reviews WHERE reviewee_id = ?
        """,
        (user_id,),
    ).fetchone()
    taught = conn.execute(
        "SELECT COUNT(*) AS c FROM sessions WHERE teacher_id = ? AND status = 'completed'", (user_id,)
    ).fetchone()["c"]
    learned = conn.execute(
        "SELECT COUNT(*) AS c FROM sessions WHERE learner_id = ? AND status = 'completed'", (user_id,)
    ).fetchone()["c"]
    return {
        "review_count": rev["review_count"],
        "avg_rating": round(float(rev["avg_rating"] or 0), 2) if rev["review_count"] else 4.5,
        "avg_teaching": round(float(rev["avg_teaching"] or 0), 2) if rev["review_count"] else 4.5,
        "avg_communication": round(float(rev["avg_communication"] or 0), 2) if rev["review_count"] else 4.5,
        "sessions_taught": taught,
        "sessions_learned": learned,
        "completed_sessions": taught + learned,
    }


def _serialize_user(conn, user_id, include_email=False):
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row:
        return None
    u = dict(row)
    u.pop("password_hash", None)
    if not include_email:
        u.pop("email", None)
        u.pop("phone", None)
    teach, learn = _get_user_skills(conn, user_id)
    stats = _get_user_stats(conn, user_id)
    u["teach_skills"] = teach
    u["learn_skills"] = learn
    u["availability_list"] = [x.strip() for x in (u.get("availability") or "").split(",") if x.strip()]
    u.update(stats)
    return u


def _award_points(conn, user_id, points, reason, category="general"):
    conn.execute("UPDATE users SET points = points + ? WHERE id = ?", (points, user_id))
    conn.execute(
        "INSERT INTO point_transactions (user_id, points, reason, category) VALUES (?, ?, ?, ?)",
        (user_id, points, reason, category),
    )
    _check_and_unlock_badges(conn, user_id)


def _check_and_unlock_badges(conn, user_id):
    user = conn.execute("SELECT points FROM users WHERE id = ?", (user_id,)).fetchone()
    if not user:
        return
    pts = user["points"]
    taught = conn.execute(
        "SELECT COUNT(*) AS c FROM sessions WHERE teacher_id = ? AND status = 'completed'", (user_id,)
    ).fetchone()["c"]
    total_sessions = conn.execute(
        "SELECT COUNT(*) AS c FROM sessions WHERE (teacher_id = ? OR learner_id = ?) AND status = 'completed'",
        (user_id, user_id),
    ).fetchone()["c"]
    goals_done = conn.execute(
        "SELECT COUNT(*) AS c FROM progress_topics WHERE user_id = ? AND is_completed = 1", (user_id,)
    ).fetchone()["c"]
    five_stars = conn.execute(
        "SELECT COUNT(*) AS c FROM reviews WHERE reviewee_id = ? AND teaching_rating = 5", (user_id,)
    ).fetchone()["c"]
    teach_count = conn.execute(
        "SELECT COUNT(*) AS c FROM user_skills WHERE user_id = ? AND skill_type = 'teach'", (user_id,)
    ).fetchone()["c"]

    badges = conn.execute("SELECT * FROM badges").fetchall()
    for b in badges:
        crit = b["criteria_type"]
        earned = False
        if crit.startswith("points:") and pts >= int(crit.split(":")[1]):
            earned = True
        elif crit.startswith("sessions_completed:") and total_sessions >= int(crit.split(":")[1]):
            earned = True
        elif crit.startswith("taught:") and taught >= int(crit.split(":")[1]):
            earned = True
        elif crit.startswith("goals:") and goals_done >= int(crit.split(":")[1]):
            earned = True
        elif crit.startswith("five_star:") and five_stars >= int(crit.split(":")[1]):
            earned = True
        elif crit.startswith("teach_count:") and teach_count >= int(crit.split(":")[1]):
            earned = True

        if earned:
            conn.execute(
                "INSERT OR IGNORE INTO user_badges (user_id, badge_id) VALUES (?, ?)",
                (user_id, b["id"]),
            )


def _allowed_file(filename, mimetype=""):
    if "." not in filename:
        if (mimetype or "").startswith("audio/"):
            return "voice"
        if (mimetype or "").startswith("video/"):
            return "video"
        return None
    ext = filename.rsplit(".", 1)[1].lower()
    if ext in ALLOWED_IMAGE_EXT:
        return "image"
    if (mimetype or "").startswith("audio/") or (ext in ALLOWED_AUDIO_EXT and not (mimetype or "").startswith("video/")):
        return "voice"
    if ext in ALLOWED_VIDEO_EXT or (mimetype or "").startswith("video/"):
        return "video"
    if ext in ALLOWED_DOC_EXT:
        return "document"
    return None


# ---------- Web Page Routes ----------

@app.route("/")
def index():
    return render_template("index.html")


def _meeting_info(request_id, audio_only=False):
    digest = hashlib.sha256(f"skillswap-zoom-{request_id}".encode()).hexdigest()
    num = str(int(digest[:10], 16))[:9].zfill(9)
    meeting_id = f"{num[:3]} {num[3:6]} {num[6:9]}"
    room_name = f"SkillSwap-{num[:3]}-{num[3:6]}-{num[6:9]}"
    hash_cfg = "config.prejoinPageEnabled=false&interfaceConfig.SHOW_JITSI_WATERMARK=false&interfaceConfig.SHOW_BRAND_WATERMARK=false&config.disableDeepLinking=true"
    if audio_only:
        hash_cfg += "&config.startWithVideoMuted=true"
    host = os.environ.get("MEETING_HOST", "meet.ffmuc.net").strip() or "meet.ffmuc.net"
    embed_url = f"https://{host}/{room_name}#{hash_cfg}"
    direct_url = f"https://{host}/{room_name}" + ("#config.startWithVideoMuted=true" if audio_only else "")
    page_path = f"/meeting/{room_name}" + ("?audio=1" if audio_only else "")
    return {
        "meeting_id": meeting_id,
        "room_name": room_name,
        "meeting_host": host,
        "embed_url": embed_url,
        "direct_url": direct_url,
        "page_path": page_path,
    }


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


@app.route("/meeting/<room_name>")
def meeting_room(room_name):
    safe_room = re.sub(r"[^A-Za-z0-9_-]", "", room_name)[:64] or "SkillSwap-Room"
    audio_only = request.args.get("audio", "") in ("1", "true", "yes")
    auto_share = request.args.get("share", "") in ("1", "true", "yes")
    title = (request.args.get("title") or "SkillSwap Live Lesson").strip()[:80]
    digits = re.sub(r"\D", "", safe_room)
    meeting_id = f"{digits[:3]} {digits[3:6]} {digits[6:9]}" if len(digits) >= 9 else safe_room
    hash_cfg = "config.prejoinPageEnabled=false&interfaceConfig.SHOW_JITSI_WATERMARK=false&interfaceConfig.SHOW_BRAND_WATERMARK=false&config.disableDeepLinking=true"
    if audio_only:
        hash_cfg += "&config.startWithVideoMuted=true"
    if auto_share:
        hash_cfg += "&config.startScreenSharing=true"
    host_param = (request.args.get("host") or "").strip().lower()
    allowed_hosts = ("meet.ffmuc.net", "meet.jit.si")
    default_host = os.environ.get("MEETING_HOST", "meet.ffmuc.net").strip() or "meet.ffmuc.net"
    host = host_param if host_param in allowed_hosts else default_host
    embed_url = f"https://{host}/{safe_room}#{hash_cfg}"
    direct_url = f"https://{host}/{safe_room}" + ("#config.startWithVideoMuted=true" if audio_only else "")
    return render_template(
        "meeting.html",
        room_name=safe_room,
        title=title,
        meeting_id=meeting_id,
        meeting_host=host,
        embed_url=embed_url,
        direct_url=direct_url,
        audio_only=audio_only,
        auto_share=auto_share,
    )


@app.route("/api/health")
def health():
    return jsonify({
        "status": "ok",
        "service": "SkillSwap API",
        "database": "postgresql" if USE_POSTGRES else "sqlite",
        "ai_engine": "scikit-learn TF-IDF + Cosine" if SKLEARN_AVAILABLE else "Pure-Python TF Cosine",
        "timestamp": datetime.utcnow().isoformat() + "Z",
    })


# ---------- Module 1: Authentication ----------

@app.route("/api/demo-accounts")
def demo_accounts():
    return jsonify({"accounts": []})


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@app.route("/api/auth/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    confirm_password = data.get("confirm_password")
    if not name or not email or not password:
        return jsonify({"error": "Full name, email address, and password are required."}), 400
    if len(name) < 2:
        return jsonify({"error": "Please enter your full name (at least 2 characters)."}), 400
    if not EMAIL_RE.match(email):
        return jsonify({"error": "Please enter a valid email address."}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters."}), 400
    if confirm_password is not None and password != confirm_password:
        return jsonify({"error": "Passwords do not match."}), 400

    conn = get_db()
    existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    if existing:
        conn.close()
        return jsonify({"error": "Account already exists. Please sign in."}), 409

    color = data.get("avatar_color") or AVATAR_COLORS[hash(email) % len(AVATAR_COLORS)]
    try:
        cur = conn.execute(
            """
            INSERT INTO users
            (name, email, password_hash, role_type, college, department, year_of_study, city, bio,
             career_goal, availability, preferred_mode, avatar_color, phone, share_phone, is_verified, points)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 50)
            """,
            (
                name,
                email,
                generate_password_hash(password),
                (data.get("role_type") or "Student").strip(),
                (data.get("college") or "").strip(),
                (data.get("department") or "").strip(),
                (data.get("year_of_study") or "").strip(),
                (data.get("city") or "").strip(),
                (data.get("bio") or "").strip(),
                (data.get("career_goal") or "Full-Stack Developer").strip(),
                (data.get("availability") or "Weekdays Evening,Weekends Morning").strip(),
                (data.get("preferred_mode") or "Both").strip(),
                color,
                (data.get("phone") or "").strip(),
                1 if data.get("share_phone", True) else 0,
                1 if email.endswith(".edu") or email.endswith(".ac.in") else 0,
            ),
        )
        user_id = cur.lastrowid
        conn.execute(
            "INSERT INTO point_transactions (user_id, points, reason, category) VALUES (?, 50, 'Welcome bonus for joining SkillSwap', 'bonus')",
            (user_id,),
        )
        conn.commit()
    except Exception as exc:
        conn.rollback()
        conn.close()
        if "unique" in str(exc).lower() or "duplicate" in str(exc).lower():
            return jsonify({"error": "Account already exists. Please sign in."}), 409
        raise

    conn.close()
    return jsonify({
        "message": "Registration successful! Please sign in with your email and password.",
        "user": {"id": user_id, "name": name, "email": email},
    }), 201


@app.route("/api/auth/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    if not email or not password:
        return jsonify({"error": "Email address and password are required."}), 400
    if not EMAIL_RE.match(email):
        return jsonify({"error": "Please enter a valid email address."}), 400

    conn = get_db()
    row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if not row or not check_password_hash(row["password_hash"], password):
        conn.close()
        return jsonify({"error": "Invalid email or password."}), 401

    user = _serialize_user(conn, row["id"], include_email=True)
    conn.close()

    token = generate_token(row["id"], email)
    resp = make_response(jsonify({"token": token, "user": user, "message": "Signed in successfully."}))
    is_secure = request.is_secure or request.headers.get("X-Forwarded-Proto", "") == "https"
    resp.set_cookie(
        "skillswap_token", token,
        httponly=True, samesite="Lax", secure=is_secure,
        max_age=60 * 60 * 24 * 14,
    )
    return resp


@app.route("/api/auth/logout", methods=["POST"])
def logout():
    resp = make_response(jsonify({"message": "Logged out successfully."}))
    resp.delete_cookie("skillswap_token")
    return resp


@app.route("/api/auth/me")
@require_auth
def me():
    conn = get_db()
    user = _serialize_user(conn, g.current_user_id, include_email=True)
    conn.close()
    if not user:
        return jsonify({"error": "User not found"}), 404
    return jsonify({"user": user})


# ---------- Module 2: Profile & Skills ----------

@app.route("/api/profile", methods=["PUT"])
@require_auth
def update_profile():
    data = request.get_json(silent=True) or {}
    if "name" in data and not str(data.get("name") or "").strip():
        return jsonify({"error": "Name cannot be empty"}), 400
    if "phone" in data and str(data.get("phone") or "").strip():
        digits = re.sub(r"\D", "", str(data["phone"]))
        if len(digits) < 7 or len(digits) > 15:
            return jsonify({"error": "Please enter a valid phone number (7–15 digits)"}), 400

    fields = [
        "name", "role_type", "college", "department", "year_of_study",
        "city", "bio", "career_goal", "availability", "preferred_mode", "avatar_color",
        "phone", "share_phone"
    ]
    updates = []
    values = []
    for f in fields:
        if f in data and data[f] is not None:
            updates.append(f"{f} = ?")
            if f == "share_phone":
                values.append(1 if str(data[f]).lower() in ("1", "true", "yes") else 0)
            else:
                values.append(str(data[f]).strip())
    if not updates:
        return jsonify({"error": "No valid fields provided"}), 400

    values.append(g.current_user_id)
    conn = get_db()
    conn.execute(f"UPDATE users SET {', '.join(updates)} WHERE id = ?", values)
    conn.commit()
    user = _serialize_user(conn, g.current_user_id, include_email=True)
    conn.close()
    return jsonify({"user": user})


@app.route("/api/profile/photo", methods=["POST"])
@require_auth
def upload_profile_photo():
    file = request.files.get("photo") or request.files.get("file")
    if not file or not file.filename:
        return jsonify({"error": "Please select an image file"}), 400
    kind = _allowed_file(file.filename, file.mimetype)
    if kind != "image":
        return jsonify({"error": "Only image files (PNG, JPG, GIF, WebP) are allowed"}), 400

    safe_name = secure_filename(file.filename) or "avatar.png"
    unique_name = f"avatar_{g.current_user_id}_{uuid.uuid4().hex}_{safe_name}"
    file.save(os.path.join(app.config["UPLOAD_FOLDER"], unique_name))
    new_url = f"/api/uploads/{unique_name}"

    conn = get_db()
    old = conn.execute("SELECT avatar_url FROM users WHERE id = ?", (g.current_user_id,)).fetchone()
    old_url = (old["avatar_url"] if old else "") or ""
    if old_url.startswith("/api/uploads/"):
        old_name = os.path.basename(old_url[len("/api/uploads/"):])
        old_path = os.path.join(app.config["UPLOAD_FOLDER"], old_name)
        upload_root = os.path.abspath(app.config["UPLOAD_FOLDER"])
        if old_name and os.path.abspath(old_path).startswith(upload_root + os.sep) and os.path.exists(old_path):
            try:
                os.remove(old_path)
            except OSError:
                pass
    conn.execute("UPDATE users SET avatar_url = ? WHERE id = ?", (new_url, g.current_user_id))
    conn.commit()
    user = _serialize_user(conn, g.current_user_id, include_email=True)
    conn.close()
    return jsonify({"user": user, "avatar_url": new_url})


@app.route("/api/profile/photo", methods=["DELETE"])
@require_auth
def delete_profile_photo():
    conn = get_db()
    old = conn.execute("SELECT avatar_url FROM users WHERE id = ?", (g.current_user_id,)).fetchone()
    old_url = (old["avatar_url"] if old else "") or ""
    if old_url.startswith("/api/uploads/"):
        old_name = os.path.basename(old_url[len("/api/uploads/"):])
        old_path = os.path.join(app.config["UPLOAD_FOLDER"], old_name)
        upload_root = os.path.abspath(app.config["UPLOAD_FOLDER"])
        if old_name and os.path.abspath(old_path).startswith(upload_root + os.sep) and os.path.exists(old_path):
            try:
                os.remove(old_path)
            except OSError:
                pass
    conn.execute("UPDATE users SET avatar_url = '' WHERE id = ?", (g.current_user_id,))
    conn.commit()
    user = _serialize_user(conn, g.current_user_id, include_email=True)
    conn.close()
    return jsonify({"user": user})


@app.route("/api/users/<int:user_id>")
@require_auth
def get_user_profile(user_id):
    conn = get_db()
    me_user = _serialize_user(conn, g.current_user_id, include_email=False)
    target = _serialize_user(conn, user_id, include_email=(user_id == g.current_user_id))
    if not target:
        conn.close()
        return jsonify({"error": "User not found"}), 404

    match = compute_match_score(me_user, target) if user_id != g.current_user_id else None
    reviews = conn.execute(
        """
        SELECT r.*, u.name AS reviewer_name, u.avatar_color AS reviewer_color
        FROM reviews r JOIN users u ON u.id = r.reviewer_id
        WHERE r.reviewee_id = ? ORDER BY r.created_at DESC LIMIT 10
        """,
        (user_id,),
    ).fetchall()
    badges = conn.execute(
        """
        SELECT b.code, b.name, b.description, b.icon, ub.earned_at
        FROM user_badges ub JOIN badges b ON b.id = ub.badge_id
        WHERE ub.user_id = ?
        """,
        (user_id,),
    ).fetchall()
    existing_request = None
    if user_id != g.current_user_id:
        er_row = conn.execute(
            """
            SELECT id, sender_id, receiver_id, status, message
            FROM exchange_requests
            WHERE ((sender_id = ? AND receiver_id = ?) OR (sender_id = ? AND receiver_id = ?))
              AND status IN ('accepted', 'pending')
            ORDER BY CASE status WHEN 'accepted' THEN 0 ELSE 1 END, id DESC
            LIMIT 1
            """,
            (g.current_user_id, user_id, user_id, g.current_user_id),
        ).fetchone()
        if er_row:
            existing_request = {
                "id": er_row["id"],
                "status": er_row["status"],
                "direction": "sent" if er_row["sender_id"] == g.current_user_id else "received",
                "message": er_row["message"],
            }
    conn.close()
    return jsonify({
        "user": target,
        "match": match,
        "reviews": [dict(r) for r in reviews],
        "badges": [dict(b) for b in badges],
        "existing_request": existing_request,
    })


@app.route("/api/skills", methods=["GET"])
def list_skills():
    category = (request.args.get("category") or "").strip()
    q = (request.args.get("q") or "").strip().lower()
    conn = get_db()
    rows = conn.execute("SELECT * FROM skills ORDER BY category ASC, name ASC").fetchall()
    conn.close()
    skills = [dict(r) for r in rows]
    if category:
        skills = [s for s in skills if s["category"].lower() == category.lower()]
    if q:
        skills = [s for s in skills if q in s["name"].lower() or q in s["tags"].lower() or q in s["category"].lower()]
    categories = sorted(list({r["category"] for r in rows}))
    return jsonify({"skills": skills, "categories": categories, "career_goals": list(CAREER_BLUEPRINTS.keys())})


@app.route("/api/skills", methods=["POST"])
@require_auth
def create_skill():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    category = (data.get("category") or "General").strip()
    tags = (data.get("tags") or name.lower()).strip()
    if not name:
        return jsonify({"error": "Skill name is required"}), 400
    conn = get_db()
    existing = conn.execute("SELECT * FROM skills WHERE LOWER(name) = LOWER(?)", (name,)).fetchone()
    if existing:
        conn.close()
        return jsonify({"skill": dict(existing)})
    cur = conn.execute("INSERT INTO skills (name, category, tags) VALUES (?, ?, ?)", (name, category, tags))
    conn.commit()
    skill = dict(conn.execute("SELECT * FROM skills WHERE id = ?", (cur.lastrowid,)).fetchone())
    conn.close()
    return jsonify({"skill": skill}), 201


@app.route("/api/profile/skills", methods=["POST"])
@require_auth
def add_user_skill():
    data = request.get_json(silent=True) or {}
    skill_id = data.get("skill_id")
    skill_name = (data.get("skill_name") or "").strip()
    skill_type = (data.get("skill_type") or "").strip().lower()
    proficiency = (data.get("proficiency") or "Intermediate").strip()
    description = (data.get("description") or "").strip()

    if skill_type not in ("teach", "learn"):
        return jsonify({"error": "skill_type must be 'teach' or 'learn'"}), 400

    conn = get_db()
    if not skill_id and skill_name:
        row = conn.execute("SELECT id FROM skills WHERE LOWER(name) = LOWER(?)", (skill_name,)).fetchone()
        if row:
            skill_id = row["id"]
        else:
            cur = conn.execute(
                "INSERT INTO skills (name, category, tags) VALUES (?, ?, ?)",
                (skill_name, (data.get("category") or "General").strip(), skill_name.lower()),
            )
            skill_id = cur.lastrowid

    if not skill_id:
        conn.close()
        return jsonify({"error": "skill_id or skill_name is required"}), 400

    conn.execute(
        """
        INSERT INTO user_skills (user_id, skill_id, skill_type, proficiency, description)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(user_id, skill_id, skill_type) DO UPDATE SET
            proficiency = excluded.proficiency,
            description = excluded.description
        """,
        (g.current_user_id, skill_id, skill_type, proficiency, description),
    )
    _check_and_unlock_badges(conn, g.current_user_id)
    conn.commit()
    user = _serialize_user(conn, g.current_user_id, include_email=True)
    conn.close()
    return jsonify({"user": user})


@app.route("/api/profile/skills/<int:user_skill_id>", methods=["DELETE"])
@require_auth
def delete_user_skill(user_skill_id):
    conn = get_db()
    conn.execute("DELETE FROM user_skills WHERE id = ? AND user_id = ?", (user_skill_id, g.current_user_id))
    conn.commit()
    user = _serialize_user(conn, g.current_user_id, include_email=True)
    conn.close()
    return jsonify({"user": user})


# ---------- Module 3: AI Smart Skill Matching ----------

@app.route("/api/matches")
@require_auth
def get_matches():
    q = (request.args.get("q") or "").strip().lower()
    category = (request.args.get("category") or "").strip().lower()
    mode = (request.args.get("mode") or "").strip().lower()
    college = (request.args.get("college") or "").strip().lower()
    mutual_only = request.args.get("mutual_only", "").lower() in ("1", "true", "yes")

    conn = get_db()
    me_user = _serialize_user(conn, g.current_user_id, include_email=False)
    other_rows = conn.execute("SELECT id FROM users WHERE id != ?", (g.current_user_id,)).fetchall()

    # Check existing request statuses between me and others
    req_rows = conn.execute(
        "SELECT id, sender_id, receiver_id, status FROM exchange_requests WHERE sender_id = ? OR receiver_id = ?",
        (g.current_user_id, g.current_user_id),
    ).fetchall()
    req_map = {}
    for r in req_rows:
        other = r["receiver_id"] if r["sender_id"] == g.current_user_id else r["sender_id"]
        if other not in req_map or r["status"] == "accepted":
            req_map[other] = {"id": r["id"], "status": r["status"], "direction": "sent" if r["sender_id"] == g.current_user_id else "received"}

    results = []
    for row in other_rows:
        cand = _serialize_user(conn, row["id"], include_email=False)
        if q:
            haystack = " ".join(
                [cand["name"], cand.get("college", ""), cand.get("department", ""), cand.get("bio", ""), cand.get("career_goal", "")]
                + [s["name"] + " " + s.get("tags", "") for s in cand["teach_skills"] + cand["learn_skills"]]
            ).lower()
            if q not in haystack:
                continue
        if category:
            if not any(s["category"].lower() == category for s in cand["teach_skills"]):
                continue
        if mode and mode != "all":
            cm = (cand.get("preferred_mode") or "both").lower()
            if cm != "both" and cm != mode:
                continue
        if college and college not in (cand.get("college") or "").lower():
            continue

        match = compute_match_score(me_user, cand)
        if mutual_only and not match["is_mutual"]:
            continue

        results.append({
            "user": cand,
            "match": match,
            "existing_request": req_map.get(cand["id"]),
        })

    conn.close()
    results.sort(key=lambda x: (x["match"]["is_mutual"], x["match"]["score"]), reverse=True)
    return jsonify({
        "matches": results,
        "engine": "scikit-learn TF-IDF + Cosine" if SKLEARN_AVAILABLE else "Pure-Python TF Cosine",
        "total": len(results),
    })


@app.route("/api/ai/recommendations")
@require_auth
def ai_recommendations():
    conn = get_db()
    me_user = _serialize_user(conn, g.current_user_id, include_email=False)
    all_skills = [dict(r) for r in conn.execute("SELECT * FROM skills").fetchall()]
    conn.close()
    recs = recommend_skills_for_user(me_user, all_skills)
    return jsonify({"recommendations": recs})


@app.route("/api/ai/skill-gap")
@require_auth
def ai_skill_gap():
    conn = get_db()
    me_user = _serialize_user(conn, g.current_user_id, include_email=False)
    goal_override = (request.args.get("goal") or "").strip()
    if goal_override:
        me_user["career_goal"] = goal_override
    all_skills = [dict(r) for r in conn.execute("SELECT * FROM skills").fetchall()]
    other_ids = [r["id"] for r in conn.execute("SELECT id FROM users WHERE id != ?", (g.current_user_id,)).fetchall()]
    candidates = [_serialize_user(conn, uid, include_email=False) for uid in other_ids]
    conn.close()
    analysis = analyze_skill_gap(me_user, all_skills, candidates)
    return jsonify({"analysis": analysis, "available_roles": list(CAREER_BLUEPRINTS.keys())})


# ---------- Module 4: Skill Exchange Requests ----------

@app.route("/api/requests", methods=["GET"])
@require_auth
def list_requests():
    conn = get_db()
    rows = conn.execute(
        """
        SELECT er.*,
               su.name AS sender_name, su.avatar_color AS sender_color, su.college AS sender_college,
               ru.name AS receiver_name, ru.avatar_color AS receiver_color, ru.college AS receiver_college,
               ts.name AS teach_skill_name,
               ls.name AS learn_skill_name
        FROM exchange_requests er
        JOIN users su ON su.id = er.sender_id
        JOIN users ru ON ru.id = er.receiver_id
        LEFT JOIN skills ts ON ts.id = er.teach_skill_id
        LEFT JOIN skills ls ON ls.id = er.learn_skill_id
        WHERE er.sender_id = ? OR er.receiver_id = ?
        ORDER BY er.updated_at DESC, er.id DESC
        """,
        (g.current_user_id, g.current_user_id),
    ).fetchall()
    conn.close()

    incoming, sent, accepted = [], [], []
    for r in rows:
        item = dict(r)
        if item["status"] == "accepted":
            accepted.append(item)
        if item["receiver_id"] == g.current_user_id and item["status"] == "pending":
            incoming.append(item)
        elif item["sender_id"] == g.current_user_id:
            sent.append(item)
    return jsonify({"incoming": incoming, "sent": sent, "accepted": accepted, "all": [dict(r) for r in rows]})


@app.route("/api/requests", methods=["POST"])
@require_auth
def create_request():
    data = request.get_json(silent=True) or {}
    receiver_id = data.get("receiver_id")
    if not receiver_id or int(receiver_id) == g.current_user_id:
        return jsonify({"error": "Valid receiver_id is required"}), 400

    conn = get_db()
    receiver = _serialize_user(conn, int(receiver_id), include_email=False)
    if not receiver:
        conn.close()
        return jsonify({"error": "Recipient not found"}), 404

    me_user = _serialize_user(conn, g.current_user_id, include_email=False)
    match = compute_match_score(me_user, receiver)

    existing = conn.execute(
        """
        SELECT id, status FROM exchange_requests
        WHERE ((sender_id = ? AND receiver_id = ?) OR (sender_id = ? AND receiver_id = ?))
          AND status IN ('pending', 'accepted')
        """,
        (g.current_user_id, receiver_id, receiver_id, g.current_user_id),
    ).fetchone()
    if existing:
        conn.close()
        return jsonify({"error": f"An active ({existing['status']}) request already exists with this user"}), 409

    teach_skill_id = data.get("teach_skill_id") or None
    learn_skill_id = data.get("learn_skill_id") or None
    message = (data.get("message") or f"Hi {receiver['name']}, I'd love to exchange skills with you!").strip()

    cur = conn.execute(
        """
        INSERT INTO exchange_requests (sender_id, receiver_id, teach_skill_id, learn_skill_id, message, match_score, status)
        VALUES (?, ?, ?, ?, ?, ?, 'pending')
        """,
        (g.current_user_id, receiver_id, teach_skill_id, learn_skill_id, message, match["score"]),
    )
    req_id = cur.lastrowid
    conn.commit()
    conn.close()
    return jsonify({"id": req_id, "status": "pending", "match_score": match["score"]}), 201


@app.route("/api/requests/<int:req_id>/respond", methods=["POST"])
@require_auth
def respond_request(req_id):
    data = request.get_json(silent=True) or {}
    action = (data.get("action") or "").strip().lower()
    if action not in ("accept", "reject", "cancel"):
        return jsonify({"error": "action must be 'accept', 'reject', or 'cancel'"}), 400

    conn = get_db()
    req_row = conn.execute("SELECT * FROM exchange_requests WHERE id = ?", (req_id,)).fetchone()
    if not req_row:
        conn.close()
        return jsonify({"error": "Request not found"}), 404

    if action in ("accept", "reject") and req_row["receiver_id"] != g.current_user_id:
        conn.close()
        return jsonify({"error": "Only the receiver can accept or reject"}), 403
    if action == "cancel" and req_row["sender_id"] != g.current_user_id:
        conn.close()
        return jsonify({"error": "Only the sender can cancel"}), 403

    status_map = {"accept": "accepted", "reject": "rejected", "cancel": "cancelled"}
    new_status = status_map[action]
    conn.execute(
        "UPDATE exchange_requests SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (new_status, req_id),
    )

    if action == "accept":
        sender_name = conn.execute("SELECT name FROM users WHERE id = ?", (req_row["sender_id"],)).fetchone()["name"]
        conn.execute(
            """
            INSERT INTO messages (request_id, sender_id, receiver_id, content, msg_type)
            VALUES (?, ?, ?, ?, 'text')
            """,
            (req_id, g.current_user_id, req_row["sender_id"],
             f"Accepted! Excited to swap skills with you, {sender_name.split()[0]}. When works best for our first session?"),
        )
    conn.commit()
    conn.close()
    return jsonify({"id": req_id, "status": new_status})


# ---------- Module 5: Chat System ----------

def _touch_presence(conn, user_id):
    conn.execute("UPDATE users SET last_seen_at = ? WHERE id = ?", (datetime.utcnow().isoformat(), user_id))


def _format_presence(last_seen_str):
    if not last_seen_str:
        return False, "Last seen recently"
    try:
        dt = datetime.fromisoformat(last_seen_str.replace("Z", ""))
        diff = (datetime.utcnow() - dt).total_seconds()
        if diff <= 60:
            return True, "Online"
        if diff < 3600:
            return False, f"Last seen {max(1, int(diff // 60))}m ago"
        if diff < 86400:
            return False, f"Last seen {int(diff // 3600)}h ago"
        return False, f"Last seen {dt.strftime('%b %d')}"
    except Exception:
        return False, "Last seen recently"


def _is_peer_typing(peer_row, request_id):
    if not peer_row or peer_row["is_typing_to"] != request_id:
        return False
    ts = peer_row["typing_updated_at"] or ""
    if not ts:
        return False
    try:
        dt = datetime.fromisoformat(ts.replace("Z", ""))
        return (datetime.utcnow() - dt).total_seconds() <= 6
    except Exception:
        return False


def _serialize_message(row, reply_map=None):
    item = dict(row)
    raw_react = item.get("reactions_json") or "{}"
    try:
        parsed = json.loads(raw_react)
        item["reactions"] = parsed if isinstance(parsed, dict) else {}
    except Exception:
        item["reactions"] = {}
    rid = item.get("reply_to_id")
    if rid and reply_map and rid in reply_map:
        item["reply_preview"] = reply_map[rid]
    else:
        item["reply_preview"] = None
    return item


@app.route("/api/chats")
@require_auth
def list_chats():
    conn = get_db()
    _touch_presence(conn, g.current_user_id)
    # Mark incoming messages as delivered once the recipient syncs their chat list
    conn.execute(
        "UPDATE messages SET delivered_at = ? WHERE receiver_id = ? AND (delivered_at IS NULL OR delivered_at = '')",
        (datetime.utcnow().isoformat(), g.current_user_id),
    )
    conn.commit()
    rows = conn.execute(
        """
        SELECT er.id AS request_id, er.sender_id, er.receiver_id,
               ts.name AS teach_skill_name, ls.name AS learn_skill_name,
               u.id AS peer_id, u.name AS peer_name, u.avatar_color AS peer_color,
               u.college AS peer_college, u.last_seen_at AS peer_last_seen_at,
               u.is_typing_to, u.typing_updated_at,
               COALESCE(cs.is_archived, 0) AS is_archived,
               COALESCE(cs.is_muted, 0) AS is_muted,
               EXISTS(SELECT 1 FROM blocked_users b WHERE b.blocker_id = ? AND b.blocked_id = u.id) AS blocked_by_me,
               EXISTS(SELECT 1 FROM blocked_users b WHERE b.blocker_id = u.id AND b.blocked_id = ?) AS blocked_me,
               CASE WHEN u.share_phone = 1 THEN u.phone ELSE '' END AS peer_phone,
               (SELECT content FROM messages m WHERE m.request_id = er.id ORDER BY m.id DESC LIMIT 1) AS last_message,
               (SELECT msg_type FROM messages m WHERE m.request_id = er.id ORDER BY m.id DESC LIMIT 1) AS last_message_type,
               (SELECT created_at FROM messages m WHERE m.request_id = er.id ORDER BY m.id DESC LIMIT 1) AS last_message_at,
               (SELECT COUNT(*) FROM messages m WHERE m.request_id = er.id AND m.receiver_id = ? AND m.is_read = 0) AS unread_count
        FROM exchange_requests er
        JOIN users u ON u.id = CASE WHEN er.sender_id = ? THEN er.receiver_id ELSE er.sender_id END
        LEFT JOIN chat_settings cs ON cs.user_id = ? AND cs.request_id = er.id
        LEFT JOIN skills ts ON ts.id = er.teach_skill_id
        LEFT JOIN skills ls ON ls.id = er.learn_skill_id
        WHERE (er.sender_id = ? OR er.receiver_id = ?) AND er.status = 'accepted'
        ORDER BY COALESCE(last_message_at, er.updated_at) DESC
        """,
        (g.current_user_id, g.current_user_id, g.current_user_id, g.current_user_id, g.current_user_id, g.current_user_id, g.current_user_id),
    ).fetchall()
    conn.close()
    chats = []
    for r in rows:
        item = dict(r)
        is_online, last_seen_text = _format_presence(item.get("peer_last_seen_at"))
        item["peer_online"] = is_online
        item["peer_last_seen"] = last_seen_text
        item["peer_typing"] = _is_peer_typing(r, item["request_id"])
        item.pop("is_typing_to", None)
        item.pop("typing_updated_at", None)
        info = _meeting_info(item["request_id"], audio_only=False)
        item["meeting_id"] = info["meeting_id"]
        item["meeting_room_name"] = info["room_name"]
        item["meeting_page_url"] = info["page_path"]
        item["call_room_url"] = info["embed_url"]
        item["direct_room_url"] = info["direct_url"]
        chats.append(item)
    return jsonify({"chats": chats})


# ---------- Official Google Meet REST API v2 Integration ----------

GOOGLE_MEET_REQUIRED_ENV = ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN")
GOOGLE_MEET_SCOPE = "https://www.googleapis.com/auth/meetings.space.created"


def _google_meet_missing_env():
    return [k for k in GOOGLE_MEET_REQUIRED_ENV if not (os.environ.get(k) or "").strip()]


def _create_official_google_meet_space():
    """Exchange server-side OAuth refresh token and create a real Google Meet space via REST API v2."""
    client_id = (os.environ.get("GOOGLE_CLIENT_ID") or "").strip()
    client_secret = (os.environ.get("GOOGLE_CLIENT_SECRET") or "").strip()
    refresh_token = (os.environ.get("GOOGLE_REFRESH_TOKEN") or "").strip()

    # 1. Exchange refresh token for short-lived access token
    token_payload = urlencode({
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }).encode("utf-8")
    token_req = urllib.request.Request(
        "https://oauth2.googleapis.com/token",
        data=token_payload,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(token_req, timeout=15) as resp:
            token_data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="ignore")[:300]
        raise RuntimeError(f"Google OAuth token exchange failed ({e.code}). Check GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, and GOOGLE_REFRESH_TOKEN. {detail}")
    except Exception as e:
        raise RuntimeError(f"Could not reach Google OAuth server: {e}")

    access_token = token_data.get("access_token")
    if not access_token:
        raise RuntimeError("Google OAuth did not return an access token.")

    # 2. Create a unique Google Meet space via official Meet REST API v2
    space_body = json.dumps({"config": {"accessType": "OPEN"}}).encode("utf-8")
    space_req = urllib.request.Request(
        "https://meet.googleapis.com/v2/spaces",
        data=space_body,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(space_req, timeout=15) as resp:
            space = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="ignore")[:300]
        raise RuntimeError(f"Google Meet API failed ({e.code}). Ensure Google Meet REST API is enabled and scope '{GOOGLE_MEET_SCOPE}' is granted. {detail}")
    except Exception as e:
        raise RuntimeError(f"Could not reach Google Meet API: {e}")

    meeting_uri = (space.get("meetingUri") or "").strip()
    meeting_code = (space.get("meetingCode") or "").strip()
    if not meeting_uri.startswith("https://meet.google.com/"):
        raise RuntimeError("Google Meet API returned an invalid meetingUri.")

    return {
        "space_name": space.get("name") or "",
        "meeting_uri": meeting_uri,
        "meeting_code": meeting_code,
    }


@app.route("/api/google-meet/status")
@require_auth
def google_meet_status():
    missing = _google_meet_missing_env()
    return jsonify({
        "configured": len(missing) == 0,
        "missing": missing,
        "required_scope": GOOGLE_MEET_SCOPE,
    })


@app.route("/api/chats/<int:request_id>/google-meet", methods=["POST"])
@require_auth
def create_google_meet_invite(request_id):
    conn = get_db()
    req_row = conn.execute("SELECT * FROM exchange_requests WHERE id = ?", (request_id,)).fetchone()
    if not req_row or req_row["status"] != "accepted" or g.current_user_id not in (req_row["sender_id"], req_row["receiver_id"]):
        conn.close()
        return jsonify({"error": "Active conversation not found"}), 404

    receiver_id = req_row["receiver_id"] if req_row["sender_id"] == g.current_user_id else req_row["sender_id"]
    is_blocked = conn.execute(
        "SELECT 1 FROM blocked_users WHERE (blocker_id = ? AND blocked_id = ?) OR (blocker_id = ? AND blocked_id = ?)",
        (g.current_user_id, receiver_id, receiver_id, g.current_user_id),
    ).fetchone()
    if is_blocked:
        conn.close()
        return jsonify({"error": "Messaging is blocked between you and this user"}), 403

    missing = _google_meet_missing_env()
    if missing:
        conn.close()
        return jsonify({
            "error": "Google Meet REST API is not configured on this server yet.",
            "code": "GOOGLE_MEET_NOT_CONFIGURED",
            "missing": missing,
            "required_scope": GOOGLE_MEET_SCOPE,
            "setup_hint": "Add GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, and GOOGLE_REFRESH_TOKEN (with scope https://www.googleapis.com/auth/meetings.space.created) in Render Environment Variables.",
        }), 503

    sender_row = conn.execute("SELECT name FROM users WHERE id = ?", (g.current_user_id,)).fetchone()
    sender_name = sender_row["name"] if sender_row else "Your SkillSwap peer"

    try:
        meet = _create_official_google_meet_space()
    except RuntimeError as err:
        conn.close()
        return jsonify({"error": str(err), "code": "GOOGLE_MEET_API_ERROR"}), 502

    content = f"{sender_name} invited you to a Google Meet."
    cur = conn.execute(
        """
        INSERT INTO messages (request_id, sender_id, receiver_id, content, msg_type, attachment_path, attachment_name)
        VALUES (?, ?, ?, ?, 'call', ?, 'google_meet')
        """,
        (request_id, g.current_user_id, receiver_id, content, meet["meeting_uri"]),
    )
    msg_id = cur.lastrowid
    conn.commit()
    row = conn.execute(
        "SELECT m.*, u.name AS sender_name FROM messages m JOIN users u ON u.id = m.sender_id WHERE m.id = ?",
        (msg_id,),
    ).fetchone()
    conn.close()

    return jsonify({
        "meeting_uri": meet["meeting_uri"],
        "meeting_code": meet["meeting_code"],
        "space_name": meet["space_name"],
        "sender_name": sender_name,
        "message": _serialize_message(row),
    }), 201


GOOGLE_MEET_URL_RE = re.compile(r"^https://meet\.google\.com/[a-z]{3}-[a-z]{4}-[a-z]{3}(?:\?[^\s]*)?$", re.IGNORECASE)


@app.route("/api/chats/<int:request_id>/google-meet/share", methods=["POST"])
@require_auth
def share_google_meet_invite(request_id):
    data = request.get_json(silent=True) or {}
    raw_url = (data.get("meeting_uri") or "").strip()
    if not raw_url.startswith("http"):
        raw_url = "https://" + raw_url.lstrip("/")
    if not GOOGLE_MEET_URL_RE.match(raw_url):
        return jsonify({
            "error": "Please paste a valid Google Meet room link (e.g., https://meet.google.com/abc-defg-hij)."
        }), 400
    # Normalize scheme/host/code casing while stripping fragments
    meeting_uri = raw_url.split("#", 1)[0]
    parts = meeting_uri.split("?", 1)
    meeting_uri = parts[0].lower() + (f"?{parts[1]}" if len(parts) > 1 else "")

    conn = get_db()
    req_row = conn.execute("SELECT * FROM exchange_requests WHERE id = ?", (request_id,)).fetchone()
    if not req_row or req_row["status"] != "accepted" or g.current_user_id not in (req_row["sender_id"], req_row["receiver_id"]):
        conn.close()
        return jsonify({"error": "Active conversation not found"}), 404

    receiver_id = req_row["receiver_id"] if req_row["sender_id"] == g.current_user_id else req_row["sender_id"]
    is_blocked = conn.execute(
        "SELECT 1 FROM blocked_users WHERE (blocker_id = ? AND blocked_id = ?) OR (blocker_id = ? AND blocked_id = ?)",
        (g.current_user_id, receiver_id, receiver_id, g.current_user_id),
    ).fetchone()
    if is_blocked:
        conn.close()
        return jsonify({"error": "Messaging is blocked between you and this user"}), 403

    sender_row = conn.execute("SELECT name FROM users WHERE id = ?", (g.current_user_id,)).fetchone()
    sender_name = sender_row["name"] if sender_row else "Your SkillSwap peer"
    content = f"{sender_name} invited you to a Google Meet."
    cur = conn.execute(
        """
        INSERT INTO messages (request_id, sender_id, receiver_id, content, msg_type, attachment_path, attachment_name)
        VALUES (?, ?, ?, ?, 'call', ?, 'google_meet')
        """,
        (request_id, g.current_user_id, receiver_id, content, meeting_uri),
    )
    msg_id = cur.lastrowid
    conn.commit()
    row = conn.execute(
        "SELECT m.*, u.name AS sender_name FROM messages m JOIN users u ON u.id = m.sender_id WHERE m.id = ?",
        (msg_id,),
    ).fetchone()
    conn.close()

    return jsonify({
        "meeting_uri": meeting_uri,
        "sender_name": sender_name,
        "message": _serialize_message(row),
    }), 201


@app.route("/api/chats/<int:request_id>/instant-meet", methods=["POST"])
@require_auth
def create_instant_meet_invite(request_id):
    """Create a unique, free, no-login meet.ffmuc.net room and auto-send the invite card in chat."""
    conn = get_db()
    req_row = conn.execute("SELECT * FROM exchange_requests WHERE id = ?", (request_id,)).fetchone()
    if not req_row or req_row["status"] != "accepted" or g.current_user_id not in (req_row["sender_id"], req_row["receiver_id"]):
        conn.close()
        return jsonify({"error": "Active conversation not found"}), 404

    receiver_id = req_row["receiver_id"] if req_row["sender_id"] == g.current_user_id else req_row["sender_id"]
    is_blocked = conn.execute(
        "SELECT 1 FROM blocked_users WHERE (blocker_id = ? AND blocked_id = ?) OR (blocker_id = ? AND blocked_id = ?)",
        (g.current_user_id, receiver_id, receiver_id, g.current_user_id),
    ).fetchone()
    if is_blocked:
        conn.close()
        return jsonify({"error": "Messaging is blocked between you and this user"}), 403

    sender_row = conn.execute("SELECT name FROM users WHERE id = ?", (g.current_user_id,)).fetchone()
    sender_name = sender_row["name"] if sender_row else "Your SkillSwap peer"

    # Generate unique cryptographically-random room code on healthy free Jitsi server
    code = f"{secrets.token_hex(2)}-{secrets.token_hex(2)}-{secrets.token_hex(2)}"
    room_name = f"SkillSwap-{code}"
    meeting_host = os.environ.get("MEETING_HOST", "meet.ffmuc.net").strip() or "meet.ffmuc.net"
    meeting_uri = f"https://{meeting_host}/{room_name}#config.prejoinPageEnabled=false&interfaceConfig.SHOW_JITSI_WATERMARK=false"
    direct_uri = f"https://{meeting_host}/{room_name}"

    content = f"{sender_name} invited you to a Video Meeting."
    cur = conn.execute(
        """
        INSERT INTO messages (request_id, sender_id, receiver_id, content, msg_type, attachment_path, attachment_name)
        VALUES (?, ?, ?, ?, 'call', ?, 'instant_meet')
        """,
        (request_id, g.current_user_id, receiver_id, content, direct_uri),
    )
    msg_id = cur.lastrowid
    conn.commit()
    row = conn.execute(
        "SELECT m.*, u.name AS sender_name FROM messages m JOIN users u ON u.id = m.sender_id WHERE m.id = ?",
        (msg_id,),
    ).fetchone()
    conn.close()

    return jsonify({
        "meeting_uri": direct_uri,
        "embed_uri": meeting_uri,
        "room_name": room_name,
        "sender_name": sender_name,
        "message": _serialize_message(row),
    }), 201


@app.route("/api/chats/<int:request_id>/call", methods=["POST"])
@require_auth
def start_lesson_call(request_id):
    data = request.get_json(silent=True) or {}
    call_type = (data.get("call_type") or "video").strip().lower()
    skill_note = (data.get("skill_name") or "SkillSwap Lesson").strip()
    custom_url = (data.get("custom_url") or "").strip()

    conn = get_db()
    req_row = conn.execute("SELECT * FROM exchange_requests WHERE id = ?", (request_id,)).fetchone()
    if not req_row or req_row["status"] != "accepted" or g.current_user_id not in (req_row["sender_id"], req_row["receiver_id"]):
        conn.close()
        return jsonify({"error": "Active conversation not found"}), 404

    receiver_id = req_row["receiver_id"] if req_row["sender_id"] == g.current_user_id else req_row["sender_id"]
    peer = conn.execute("SELECT name, phone, share_phone FROM users WHERE id = ?", (receiver_id,)).fetchone()
    peer_phone = peer["phone"] if peer and peer["share_phone"] else ""

    info = _meeting_info(request_id, audio_only=(call_type == "audio"))
    sep = "&" if "?" in info["page_path"] else "?"
    meeting_link = info["page_path"] + f"{sep}title={quote(skill_note)}"
    if call_type == "screenshare":
        meeting_link += "&share=1"
    embed_url = info["embed_url"]
    attach_url = meeting_link

    if call_type == "custom":
        if not (custom_url.startswith("https://") or custom_url.startswith("http://")):
            conn.close()
            return jsonify({"error": "Please enter a valid https:// Zoom or Google Meet link"}), 400
        attach_url = custom_url
        text = f"Shared a live meeting link for {skill_note}: {custom_url}"
    elif call_type == "phone":
        attach_url = ""
        text = f"Started a direct phone call lesson for {skill_note}. Please pick up or call back on the shared number!"
    elif call_type == "screenshare":
        text = f"Started live Screen Share for {skill_note} (Meeting ID: {info['meeting_id']})"
    elif call_type == "audio":
        text = f"Started an audio lesson meeting for {skill_note} (Meeting ID: {info['meeting_id']})"
    else:
        call_type = "video"
        text = f"Started a Zoom-style video meeting for {skill_note} (Meeting ID: {info['meeting_id']})"

    cur = conn.execute(
        """
        INSERT INTO messages (request_id, sender_id, receiver_id, content, msg_type, attachment_path, attachment_name)
        VALUES (?, ?, ?, ?, 'call', ?, ?)
        """,
        (request_id, g.current_user_id, receiver_id, text, attach_url, call_type),
    )
    conn.commit()
    msg = dict(conn.execute(
        "SELECT m.*, u.name AS sender_name, u.avatar_color AS sender_color FROM messages m JOIN users u ON u.id = m.sender_id WHERE m.id = ?",
        (cur.lastrowid,),
    ).fetchone())
    conn.close()
    return jsonify({
        "message": msg,
        "meeting_id": info["meeting_id"],
        "room_name": info["room_name"],
        "meeting_page_url": meeting_link,
        "call_room_url": embed_url,
        "direct_room_url": info["direct_url"],
        "peer_phone": peer_phone,
        "call_type": call_type,
    }), 201


@app.route("/api/chats/<int:request_id>/messages", methods=["GET"])
@require_auth
def get_messages(request_id):
    starred_only = request.args.get("starred", "") in ("1", "true", "yes")
    conn = get_db()
    req_row = conn.execute("SELECT * FROM exchange_requests WHERE id = ?", (request_id,)).fetchone()
    if not req_row or g.current_user_id not in (req_row["sender_id"], req_row["receiver_id"]):
        conn.close()
        return jsonify({"error": "Conversation not found"}), 404

    peer_id = req_row["receiver_id"] if req_row["sender_id"] == g.current_user_id else req_row["sender_id"]
    now_iso = datetime.utcnow().isoformat()
    _touch_presence(conn, g.current_user_id)
    conn.execute(
        "UPDATE messages SET is_read = 1, delivered_at = COALESCE(NULLIF(delivered_at, ''), ?) WHERE request_id = ? AND receiver_id = ?",
        (now_iso, request_id, g.current_user_id),
    )
    conn.commit()
    rows = conn.execute(
        """
        SELECT m.*, u.name AS sender_name, u.avatar_color AS sender_color
        FROM messages m JOIN users u ON u.id = m.sender_id
        WHERE m.request_id = ?
        ORDER BY m.id ASC
        """,
        (request_id,),
    ).fetchall()
    peer_row = conn.execute(
        "SELECT name, last_seen_at, is_typing_to, typing_updated_at FROM users WHERE id = ?", (peer_id,)
    ).fetchone()
    conn.close()

    reply_map = {
        r["id"]: {
            "id": r["id"],
            "sender_name": r["sender_name"],
            "content": (r["content"] or "")[:120],
            "msg_type": r["msg_type"],
        }
        for r in rows
    }
    messages = [_serialize_message(r, reply_map) for r in rows]
    pinned = next((m for m in reversed(messages) if m.get("is_pinned") and m.get("attachment_name") != "deleted"), None)
    if starred_only:
        messages = [m for m in messages if m.get("is_starred")]

    is_online, last_seen_text = _format_presence(peer_row["last_seen_at"] if peer_row else "")
    return jsonify({
        "messages": messages,
        "pinned_message": pinned,
        "peer_online": is_online,
        "peer_last_seen": last_seen_text,
        "peer_typing": _is_peer_typing(peer_row, request_id),
    })


@app.route("/api/chats/<int:request_id>/messages", methods=["POST"])
@require_auth
def send_message(request_id):
    conn = get_db()
    req_row = conn.execute("SELECT * FROM exchange_requests WHERE id = ?", (request_id,)).fetchone()
    if not req_row or req_row["status"] != "accepted" or g.current_user_id not in (req_row["sender_id"], req_row["receiver_id"]):
        conn.close()
        return jsonify({"error": "Active conversation not found"}), 404

    receiver_id = req_row["receiver_id"] if req_row["sender_id"] == g.current_user_id else req_row["sender_id"]
    is_blocked = conn.execute(
        "SELECT 1 FROM blocked_users WHERE (blocker_id = ? AND blocked_id = ?) OR (blocker_id = ? AND blocked_id = ?)",
        (g.current_user_id, receiver_id, receiver_id, g.current_user_id),
    ).fetchone()
    if is_blocked:
        conn.close()
        return jsonify({"error": "Messaging is blocked between you and this user"}), 403
    content = ""
    msg_type = "text"
    attachment_path = ""
    attachment_name = ""
    reply_to_id = None

    if request.content_type and "multipart/form-data" in request.content_type:
        content = (request.form.get("content") or "").strip()
        raw_reply = request.form.get("reply_to_id")
        if raw_reply and str(raw_reply).isdigit():
            reply_to_id = int(raw_reply)
        file = request.files.get("file")
        if file and file.filename:
            kind = _allowed_file(file.filename, file.mimetype)
            if not kind:
                conn.close()
                return jsonify({"error": "Unsupported file type"}), 400
            requested_type = (request.form.get("msg_type") or "").strip().lower()
            if requested_type == "voice" and kind == "voice":
                kind = "voice"
            safe_name = secure_filename(file.filename) or "voice_message.webm"
            unique_name = f"{uuid.uuid4().hex}_{safe_name}"
            file.save(os.path.join(app.config["UPLOAD_FOLDER"], unique_name))
            msg_type = kind
            attachment_path = f"/api/uploads/{unique_name}"
            attachment_name = safe_name
            if not content:
                content = "Voice message" if kind == "voice" else f"Shared {kind}: {safe_name}"
    else:
        data = request.get_json(silent=True) or {}
        content = (data.get("content") or "").strip()
        msg_type = data.get("msg_type") or "text"
        if data.get("reply_to_id"):
            reply_to_id = int(data["reply_to_id"])

    if not content and not attachment_path:
        conn.close()
        return jsonify({"error": "Message content or attachment required"}), 400

    _touch_presence(conn, g.current_user_id)
    conn.execute("UPDATE users SET is_typing_to = NULL WHERE id = ?", (g.current_user_id,))
    cur = conn.execute(
        """
        INSERT INTO messages (request_id, sender_id, receiver_id, content, msg_type, attachment_path, attachment_name, reply_to_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (request_id, g.current_user_id, receiver_id, content, msg_type, attachment_path, attachment_name, reply_to_id),
    )
    msg_id = cur.lastrowid
    conn.commit()
    row = conn.execute(
        "SELECT m.*, u.name AS sender_name, u.avatar_color AS sender_color FROM messages m JOIN users u ON u.id = m.sender_id WHERE m.id = ?",
        (msg_id,),
    ).fetchone()
    conn.close()
    return jsonify({"message": _serialize_message(row)}), 201


@app.route("/api/chats/<int:request_id>/typing", methods=["POST"])
@require_auth
def update_typing_status(request_id):
    data = request.get_json(silent=True) or {}
    is_typing = bool(data.get("is_typing"))
    conn = get_db()
    _touch_presence(conn, g.current_user_id)
    conn.execute(
        "UPDATE users SET is_typing_to = ?, typing_updated_at = ? WHERE id = ?",
        (request_id if is_typing else None, datetime.utcnow().isoformat(), g.current_user_id),
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.route("/api/chats/<int:request_id>/messages/<int:message_id>", methods=["PUT"])
@require_auth
def edit_message(request_id, message_id):
    data = request.get_json(silent=True) or {}
    new_content = (data.get("content") or "").strip()
    if not new_content:
        return jsonify({"error": "Message content cannot be empty"}), 400
    conn = get_db()
    msg = conn.execute("SELECT * FROM messages WHERE id = ? AND request_id = ?", (message_id, request_id)).fetchone()
    if not msg:
        conn.close()
        return jsonify({"error": "Message not found"}), 404
    if msg["sender_id"] != g.current_user_id:
        conn.close()
        return jsonify({"error": "Only the sender can edit this message"}), 403
    if msg["msg_type"] != "text" or msg["attachment_name"] == "deleted":
        conn.close()
        return jsonify({"error": "Only active text messages can be edited"}), 400
    conn.execute(
        "UPDATE messages SET content = ?, is_edited = 1, edited_at = ? WHERE id = ?",
        (new_content, datetime.utcnow().isoformat(), message_id),
    )
    conn.commit()
    row = conn.execute(
        "SELECT m.*, u.name AS sender_name, u.avatar_color AS sender_color FROM messages m JOIN users u ON u.id = m.sender_id WHERE m.id = ?",
        (message_id,),
    ).fetchone()
    conn.close()
    return jsonify({"message": _serialize_message(row)})


@app.route("/api/chats/<int:request_id>/messages/<int:message_id>/react", methods=["POST"])
@require_auth
def react_to_message(request_id, message_id):
    data = request.get_json(silent=True) or {}
    emoji = (data.get("emoji") or "").strip()[:8]
    if not emoji:
        return jsonify({"error": "Emoji required"}), 400
    conn = get_db()
    req_row = conn.execute("SELECT * FROM exchange_requests WHERE id = ?", (request_id,)).fetchone()
    if not req_row or g.current_user_id not in (req_row["sender_id"], req_row["receiver_id"]):
        conn.close()
        return jsonify({"error": "Conversation not found"}), 404
    msg = conn.execute("SELECT * FROM messages WHERE id = ? AND request_id = ?", (message_id, request_id)).fetchone()
    if not msg:
        conn.close()
        return jsonify({"error": "Message not found"}), 404
    try:
        reactions = json.loads(msg["reactions_json"] or "{}")
        if not isinstance(reactions, dict):
            reactions = {}
    except Exception:
        reactions = {}
    users = reactions.get(emoji, [])
    if g.current_user_id in users:
        users = [uid for uid in users if uid != g.current_user_id]
    else:
        users.append(g.current_user_id)
    if users:
        reactions[emoji] = users
    else:
        reactions.pop(emoji, None)
    conn.execute("UPDATE messages SET reactions_json = ? WHERE id = ?", (json.dumps(reactions), message_id))
    conn.commit()
    conn.close()
    return jsonify({"id": message_id, "reactions": reactions})


@app.route("/api/chats/<int:request_id>/messages/<int:message_id>/pin", methods=["POST"])
@require_auth
def toggle_pin_message(request_id, message_id):
    conn = get_db()
    req_row = conn.execute("SELECT * FROM exchange_requests WHERE id = ?", (request_id,)).fetchone()
    if not req_row or g.current_user_id not in (req_row["sender_id"], req_row["receiver_id"]):
        conn.close()
        return jsonify({"error": "Conversation not found"}), 404
    msg = conn.execute("SELECT is_pinned FROM messages WHERE id = ? AND request_id = ?", (message_id, request_id)).fetchone()
    if not msg:
        conn.close()
        return jsonify({"error": "Message not found"}), 404
    new_val = 0 if msg["is_pinned"] else 1
    if new_val == 1:
        conn.execute("UPDATE messages SET is_pinned = 0 WHERE request_id = ?", (request_id,))
    conn.execute("UPDATE messages SET is_pinned = ? WHERE id = ?", (new_val, message_id))
    conn.commit()
    conn.close()
    return jsonify({"id": message_id, "is_pinned": new_val})


@app.route("/api/chats/<int:request_id>/messages/<int:message_id>/star", methods=["POST"])
@require_auth
def toggle_star_message(request_id, message_id):
    conn = get_db()
    req_row = conn.execute("SELECT * FROM exchange_requests WHERE id = ?", (request_id,)).fetchone()
    if not req_row or g.current_user_id not in (req_row["sender_id"], req_row["receiver_id"]):
        conn.close()
        return jsonify({"error": "Conversation not found"}), 404
    msg = conn.execute("SELECT is_starred FROM messages WHERE id = ? AND request_id = ?", (message_id, request_id)).fetchone()
    if not msg:
        conn.close()
        return jsonify({"error": "Message not found"}), 404
    new_val = 0 if msg["is_starred"] else 1
    conn.execute("UPDATE messages SET is_starred = ? WHERE id = ?", (new_val, message_id))
    conn.commit()
    conn.close()
    return jsonify({"id": message_id, "is_starred": new_val})


@app.route("/api/chats/<int:request_id>/messages/<int:message_id>/forward", methods=["POST"])
@require_auth
def forward_message(request_id, message_id):
    data = request.get_json(silent=True) or {}
    target_req_id = int(data.get("target_request_id") or 0)
    conn = get_db()
    src = conn.execute("SELECT * FROM messages WHERE id = ? AND request_id = ?", (message_id, request_id)).fetchone()
    target_req = conn.execute("SELECT * FROM exchange_requests WHERE id = ? AND status = 'accepted'", (target_req_id,)).fetchone()
    if not src or not target_req or g.current_user_id not in (target_req["sender_id"], target_req["receiver_id"]):
        conn.close()
        return jsonify({"error": "Invalid source message or target chat"}), 404
    receiver_id = target_req["receiver_id"] if target_req["sender_id"] == g.current_user_id else target_req["sender_id"]
    cur = conn.execute(
        """
        INSERT INTO messages (request_id, sender_id, receiver_id, content, msg_type, attachment_path, attachment_name, is_forwarded)
        VALUES (?, ?, ?, ?, ?, ?, ?, 1)
        """,
        (target_req_id, g.current_user_id, receiver_id, src["content"], src["msg_type"], src["attachment_path"], src["attachment_name"]),
    )
    conn.commit()
    conn.close()
    return jsonify({"forwarded_id": cur.lastrowid, "target_request_id": target_req_id}), 201


@app.route("/api/chats/<int:request_id>/search")
@require_auth
def search_chat_messages(request_id):
    q = (request.args.get("q") or "").strip().lower()
    conn = get_db()
    req_row = conn.execute("SELECT * FROM exchange_requests WHERE id = ?", (request_id,)).fetchone()
    if not req_row or g.current_user_id not in (req_row["sender_id"], req_row["receiver_id"]):
        conn.close()
        return jsonify({"error": "Conversation not found"}), 404
    rows = conn.execute(
        """
        SELECT m.*, u.name AS sender_name, u.avatar_color AS sender_color
        FROM messages m JOIN users u ON u.id = m.sender_id
        WHERE m.request_id = ? AND LOWER(m.content) LIKE ?
        ORDER BY m.id DESC LIMIT 50
        """,
        (request_id, f"%{q}%"),
    ).fetchall()
    conn.close()
    return jsonify({"messages": [_serialize_message(r) for r in rows]})


@app.route("/api/chats/<int:request_id>/info")
@require_auth
def chat_peer_info(request_id):
    conn = get_db()
    req_row = conn.execute("SELECT * FROM exchange_requests WHERE id = ?", (request_id,)).fetchone()
    if not req_row or g.current_user_id not in (req_row["sender_id"], req_row["receiver_id"]):
        conn.close()
        return jsonify({"error": "Conversation not found"}), 404
    peer_id = req_row["receiver_id"] if req_row["sender_id"] == g.current_user_id else req_row["sender_id"]
    peer = _serialize_user(conn, peer_id, include_email=False)
    is_online, last_seen_text = _format_presence(peer.get("last_seen_at") if peer else "")
    peer["is_online"] = is_online
    peer["last_seen_text"] = last_seen_text
    media = conn.execute(
        """
        SELECT id, msg_type, content, attachment_path, attachment_name, created_at
        FROM messages
        WHERE request_id = ? AND attachment_path != '' AND attachment_name != 'deleted'
        ORDER BY id DESC LIMIT 30
        """,
        (request_id,),
    ).fetchall()
    conn.close()
    return jsonify({"peer": peer, "shared_media": [dict(m) for m in media]})


@app.route("/api/calls/history")
@require_auth
def call_history():
    conn = get_db()
    rows = conn.execute(
        """
        SELECT m.id, m.request_id, m.sender_id, m.receiver_id, m.content, m.attachment_path, m.attachment_name AS call_type, m.created_at,
               u.id AS peer_id, u.name AS peer_name, u.avatar_color AS peer_color,
               CASE WHEN u.share_phone = 1 THEN u.phone ELSE '' END AS peer_phone
        FROM messages m
        JOIN users u ON u.id = CASE WHEN m.sender_id = ? THEN m.receiver_id ELSE m.sender_id END
        WHERE (m.sender_id = ? OR m.receiver_id = ?) AND m.msg_type = 'call'
        ORDER BY m.id DESC LIMIT 40
        """,
        (g.current_user_id, g.current_user_id, g.current_user_id),
    ).fetchall()
    conn.close()
    items = []
    for r in rows:
        item = dict(r)
        item["direction"] = "outgoing" if item["sender_id"] == g.current_user_id else "incoming"
        items.append(item)
    return jsonify({"calls": items})


@app.route("/api/chats/<int:request_id>/messages/<int:message_id>", methods=["DELETE"])
@require_auth
def delete_message_for_everyone(request_id, message_id):
    conn = get_db()
    req_row = conn.execute("SELECT * FROM exchange_requests WHERE id = ?", (request_id,)).fetchone()
    if not req_row or g.current_user_id not in (req_row["sender_id"], req_row["receiver_id"]):
        conn.close()
        return jsonify({"error": "Conversation not found"}), 404

    msg = conn.execute(
        "SELECT * FROM messages WHERE id = ? AND request_id = ?", (message_id, request_id)
    ).fetchone()
    if not msg:
        conn.close()
        return jsonify({"error": "Message not found"}), 404
    if msg["sender_id"] != g.current_user_id:
        conn.close()
        return jsonify({"error": "Only the sender can delete a message for everyone"}), 403

    # Delete the underlying uploaded audio/file from disk permanently
    attach_path = msg["attachment_path"] or ""
    if attach_path.startswith("/api/uploads/"):
        fname = os.path.basename(attach_path[len("/api/uploads/"):])
        full_path = os.path.join(app.config["UPLOAD_FOLDER"], fname)
        upload_root = os.path.abspath(app.config["UPLOAD_FOLDER"])
        if fname and os.path.abspath(full_path).startswith(upload_root + os.sep) and os.path.exists(full_path):
            try:
                os.remove(full_path)
            except OSError:
                pass

    tombstone = "🚫 This voice message was deleted" if msg["msg_type"] == "voice" else "🚫 This message was deleted"
    conn.execute(
        """
        UPDATE messages
        SET content = ?, msg_type = 'text', attachment_path = '', attachment_name = 'deleted'
        WHERE id = ?
        """,
        (tombstone, message_id),
    )
    conn.commit()
    conn.close()
    return jsonify({"deleted": message_id, "scope": "everyone", "content": tombstone})


@app.route("/api/uploads/<path:filename>")
def serve_upload(filename):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    mime_map = {
        "webm": "audio/webm",
        "ogg": "audio/ogg",
        "m4a": "audio/mp4",
        "mp3": "audio/mpeg",
        "wav": "audio/wav",
        "aac": "audio/aac",
        "mp4": "video/mp4",
        "mov": "video/quicktime",
        "mkv": "video/x-matroska",
    }
    if ext in mime_map:
        return send_from_directory(app.config["UPLOAD_FOLDER"], filename, mimetype=mime_map[ext])
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)


# ---------- Module 5B (Phase 2): Study Groups, 24h Status, Chat Management ----------

@app.route("/api/chats/<int:request_id>/settings", methods=["POST"])
@require_auth
def update_chat_settings(request_id):
    data = request.get_json(silent=True) or {}
    conn = get_db()
    existing = conn.execute(
        "SELECT is_archived, is_muted FROM chat_settings WHERE user_id = ? AND request_id = ?",
        (g.current_user_id, request_id),
    ).fetchone()
    is_arch = existing["is_archived"] if existing else 0
    is_mute = existing["is_muted"] if existing else 0
    if "is_archived" in data:
        is_arch = 1 if data["is_archived"] else 0
    if "is_muted" in data:
        is_mute = 1 if data["is_muted"] else 0
    conn.execute(
        """
        INSERT INTO chat_settings (user_id, request_id, is_archived, is_muted)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(user_id, request_id) DO UPDATE SET
            is_archived = excluded.is_archived,
            is_muted = excluded.is_muted
        """,
        (g.current_user_id, request_id, is_arch, is_mute),
    )
    conn.commit()
    conn.close()
    return jsonify({"request_id": request_id, "is_archived": is_arch, "is_muted": is_mute})


@app.route("/api/chats/<int:request_id>/clear", methods=["POST"])
@require_auth
def clear_chat_history(request_id):
    conn = get_db()
    req_row = conn.execute("SELECT * FROM exchange_requests WHERE id = ?", (request_id,)).fetchone()
    if not req_row or g.current_user_id not in (req_row["sender_id"], req_row["receiver_id"]):
        conn.close()
        return jsonify({"error": "Conversation not found"}), 404
    files = conn.execute(
        "SELECT attachment_path FROM messages WHERE request_id = ? AND attachment_path LIKE '/api/uploads/%'",
        (request_id,),
    ).fetchall()
    upload_root = os.path.abspath(app.config["UPLOAD_FOLDER"])
    for frow in files:
        fname = os.path.basename(frow["attachment_path"][len("/api/uploads/"):])
        full_path = os.path.join(app.config["UPLOAD_FOLDER"], fname)
        if fname and os.path.abspath(full_path).startswith(upload_root + os.sep) and os.path.exists(full_path):
            try:
                os.remove(full_path)
            except OSError:
                pass
    conn.execute("DELETE FROM messages WHERE request_id = ?", (request_id,))
    conn.commit()
    conn.close()
    return jsonify({"cleared": True, "request_id": request_id})


@app.route("/api/users/<int:user_id>/block", methods=["POST"])
@require_auth
def block_user(user_id):
    if user_id == g.current_user_id:
        return jsonify({"error": "Cannot block yourself"}), 400
    conn = get_db()
    conn.execute(
        "INSERT OR IGNORE INTO blocked_users (blocker_id, blocked_id) VALUES (?, ?)",
        (g.current_user_id, user_id),
    )
    conn.commit()
    conn.close()
    return jsonify({"blocked": True, "user_id": user_id})


@app.route("/api/users/<int:user_id>/block", methods=["DELETE"])
@require_auth
def unblock_user(user_id):
    conn = get_db()
    conn.execute(
        "DELETE FROM blocked_users WHERE blocker_id = ? AND blocked_id = ?",
        (g.current_user_id, user_id),
    )
    conn.commit()
    conn.close()
    return jsonify({"blocked": False, "user_id": user_id})


@app.route("/api/users/<int:user_id>/report", methods=["POST"])
@require_auth
def report_user(user_id):
    data = request.get_json(silent=True) or {}
    reason = (data.get("reason") or "Inappropriate behavior").strip()[:120]
    details = (data.get("details") or "").strip()[:500]
    conn = get_db()
    conn.execute(
        "INSERT INTO user_reports (reporter_id, reported_id, reason, details) VALUES (?, ?, ?, ?)",
        (g.current_user_id, user_id, reason, details),
    )
    conn.commit()
    conn.close()
    return jsonify({"reported": True, "user_id": user_id}), 201


@app.route("/api/groups", methods=["GET"])
@require_auth
def list_groups():
    conn = get_db()
    rows = conn.execute(
        """
        SELECT sg.*,
               (SELECT COUNT(*) FROM study_group_members gm WHERE gm.group_id = sg.id) AS member_count,
               (SELECT role FROM study_group_members gm WHERE gm.group_id = sg.id AND gm.user_id = ?) AS my_role,
               (SELECT content FROM study_group_messages m WHERE m.group_id = sg.id ORDER BY m.id DESC LIMIT 1) AS last_message,
               (SELECT created_at FROM study_group_messages m WHERE m.group_id = sg.id ORDER BY m.id DESC LIMIT 1) AS last_message_at
        FROM study_groups sg
        ORDER BY COALESCE(last_message_at, sg.created_at) DESC
        """,
        (g.current_user_id,),
    ).fetchall()
    conn.close()
    my_groups, discover = [], []
    for r in rows:
        item = dict(r)
        info = _meeting_info(f"group-{item['id']}", audio_only=False)
        item["meeting_id"] = info["meeting_id"]
        item["meeting_page_url"] = info["page_path"]
        item["call_room_url"] = info["embed_url"]
        if item["my_role"]:
            my_groups.append(item)
        else:
            discover.append(item)
    return jsonify({"my_groups": my_groups, "discover_groups": discover})


@app.route("/api/groups", methods=["POST"])
@require_auth
def create_group():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    description = (data.get("description") or "").strip()
    skill_tag = (data.get("skill_tag") or "General").strip()
    avatar_color = (data.get("avatar_color") or "#6D28D9").strip()
    if not name:
        return jsonify({"error": "Group name is required"}), 400
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO study_groups (name, description, skill_tag, created_by, avatar_color) VALUES (?, ?, ?, ?, ?)",
        (name, description, skill_tag, g.current_user_id, avatar_color),
    )
    gid = cur.lastrowid
    conn.execute(
        "INSERT INTO study_group_members (group_id, user_id, role) VALUES (?, ?, 'admin')",
        (gid, g.current_user_id),
    )
    conn.execute(
        "INSERT INTO study_group_messages (group_id, sender_id, content, msg_type) VALUES (?, ?, ?, 'text')",
        (gid, g.current_user_id, f"Created study group '{name}' for {skill_tag}! Welcome everyone."),
    )
    conn.commit()
    grp = dict(conn.execute("SELECT * FROM study_groups WHERE id = ?", (gid,)).fetchone())
    conn.close()
    return jsonify({"group": grp}), 201


@app.route("/api/groups/<int:group_id>/join", methods=["POST"])
@require_auth
def join_group(group_id):
    conn = get_db()
    if not conn.execute("SELECT id FROM study_groups WHERE id = ?", (group_id,)).fetchone():
        conn.close()
        return jsonify({"error": "Group not found"}), 404
    conn.execute(
        "INSERT OR IGNORE INTO study_group_members (group_id, user_id, role) VALUES (?, ?, 'member')",
        (group_id, g.current_user_id),
    )
    conn.commit()
    conn.close()
    return jsonify({"joined": True, "group_id": group_id})


@app.route("/api/groups/<int:group_id>/leave", methods=["POST"])
@require_auth
def leave_group(group_id):
    conn = get_db()
    conn.execute(
        "DELETE FROM study_group_members WHERE group_id = ? AND user_id = ?",
        (group_id, g.current_user_id),
    )
    conn.commit()
    conn.close()
    return jsonify({"left": True, "group_id": group_id})


@app.route("/api/groups/<int:group_id>/members", methods=["GET"])
@require_auth
def group_members(group_id):
    conn = get_db()
    rows = conn.execute(
        """
        SELECT gm.user_id, gm.role, gm.joined_at, u.name, u.avatar_color, u.college, u.department
        FROM study_group_members gm JOIN users u ON u.id = gm.user_id
        WHERE gm.group_id = ?
        ORDER BY CASE gm.role WHEN 'admin' THEN 0 ELSE 1 END, u.name ASC
        """,
        (group_id,),
    ).fetchall()
    my_mem = conn.execute(
        "SELECT role FROM study_group_members WHERE group_id = ? AND user_id = ?",
        (group_id, g.current_user_id),
    ).fetchone()
    # Users available to add (not yet in group)
    non_members = conn.execute(
        """
        SELECT id, name, avatar_color, college FROM users
        WHERE id NOT IN (SELECT user_id FROM study_group_members WHERE group_id = ?)
        ORDER BY name ASC LIMIT 30
        """,
        (group_id,),
    ).fetchall()
    conn.close()
    return jsonify({
        "members": [dict(r) for r in rows],
        "my_role": my_mem["role"] if my_mem else None,
        "available_users": [dict(u) for u in non_members],
    })


@app.route("/api/groups/<int:group_id>/members", methods=["POST"])
@require_auth
def add_group_member(group_id):
    data = request.get_json(silent=True) or {}
    uid = int(data.get("user_id") or 0)
    conn = get_db()
    me_mem = conn.execute(
        "SELECT role FROM study_group_members WHERE group_id = ? AND user_id = ?",
        (group_id, g.current_user_id),
    ).fetchone()
    if not me_mem or me_mem["role"] != "admin":
        conn.close()
        return jsonify({"error": "Only group admins can add members"}), 403
    conn.execute(
        "INSERT OR IGNORE INTO study_group_members (group_id, user_id, role) VALUES (?, ?, 'member')",
        (group_id, uid),
    )
    conn.commit()
    conn.close()
    return jsonify({"added": True, "user_id": uid}), 201


@app.route("/api/groups/<int:group_id>/members/<int:user_id>", methods=["DELETE"])
@require_auth
def remove_group_member(group_id, user_id):
    conn = get_db()
    me_mem = conn.execute(
        "SELECT role FROM study_group_members WHERE group_id = ? AND user_id = ?",
        (group_id, g.current_user_id),
    ).fetchone()
    if not me_mem or me_mem["role"] != "admin":
        conn.close()
        return jsonify({"error": "Only group admins can remove members"}), 403
    conn.execute(
        "DELETE FROM study_group_members WHERE group_id = ? AND user_id = ?",
        (group_id, user_id),
    )
    conn.commit()
    conn.close()
    return jsonify({"removed": True, "user_id": user_id})


@app.route("/api/groups/<int:group_id>/messages", methods=["GET"])
@require_auth
def get_group_messages(group_id):
    conn = get_db()
    is_mem = conn.execute(
        "SELECT 1 FROM study_group_members WHERE group_id = ? AND user_id = ?",
        (group_id, g.current_user_id),
    ).fetchone()
    if not is_mem:
        conn.close()
        return jsonify({"error": "Join this group to read messages"}), 403
    rows = conn.execute(
        """
        SELECT m.*, u.name AS sender_name, u.avatar_color AS sender_color
        FROM study_group_messages m JOIN users u ON u.id = m.sender_id
        WHERE m.group_id = ?
        ORDER BY m.id ASC
        """,
        (group_id,),
    ).fetchall()
    conn.close()
    return jsonify({"messages": [dict(r) for r in rows]})


@app.route("/api/groups/<int:group_id>/messages", methods=["POST"])
@require_auth
def send_group_message(group_id):
    conn = get_db()
    is_mem = conn.execute(
        "SELECT 1 FROM study_group_members WHERE group_id = ? AND user_id = ?",
        (group_id, g.current_user_id),
    ).fetchone()
    if not is_mem:
        conn.close()
        return jsonify({"error": "Join this group to send messages"}), 403

    content, msg_type, attachment_path, attachment_name = "", "text", "", ""
    if request.content_type and "multipart/form-data" in request.content_type:
        content = (request.form.get("content") or "").strip()
        file = request.files.get("file")
        if file and file.filename:
            kind = _allowed_file(file.filename, file.mimetype)
            if not kind:
                conn.close()
                return jsonify({"error": "Unsupported file type"}), 400
            safe_name = secure_filename(file.filename) or "attachment"
            unique_name = f"{uuid.uuid4().hex}_{safe_name}"
            file.save(os.path.join(app.config["UPLOAD_FOLDER"], unique_name))
            msg_type = kind
            attachment_path = f"/api/uploads/{unique_name}"
            attachment_name = safe_name
            if not content:
                content = f"Shared {kind}: {safe_name}"
    else:
        data = request.get_json(silent=True) or {}
        content = (data.get("content") or "").strip()
    if not content and not attachment_path:
        conn.close()
        return jsonify({"error": "Message content required"}), 400

    cur = conn.execute(
        "INSERT INTO study_group_messages (group_id, sender_id, content, msg_type, attachment_path, attachment_name) VALUES (?, ?, ?, ?, ?, ?)",
        (group_id, g.current_user_id, content, msg_type, attachment_path, attachment_name),
    )
    conn.commit()
    msg = dict(conn.execute(
        "SELECT m.*, u.name AS sender_name, u.avatar_color AS sender_color FROM study_group_messages m JOIN users u ON u.id = m.sender_id WHERE m.id = ?",
        (cur.lastrowid,),
    ).fetchone())
    conn.close()
    return jsonify({"message": msg}), 201


@app.route("/api/groups/<int:group_id>/call", methods=["POST"])
@require_auth
def start_group_call(group_id):
    conn = get_db()
    grp = conn.execute("SELECT * FROM study_groups WHERE id = ?", (group_id,)).fetchone()
    if not grp:
        conn.close()
        return jsonify({"error": "Group not found"}), 404
    info = _meeting_info(f"group-{group_id}", audio_only=False)
    meeting_link = info["page_path"] + f"?title={quote(grp['name'])}"
    cur = conn.execute(
        "INSERT INTO study_group_messages (group_id, sender_id, content, msg_type, attachment_path, attachment_name) VALUES (?, ?, ?, 'call', ?, 'video')",
        (group_id, g.current_user_id, f"Started a Group Study Call for {grp['name']} (Meeting ID: {info['meeting_id']})", meeting_link),
    )
    conn.commit()
    msg = dict(conn.execute(
        "SELECT m.*, u.name AS sender_name, u.avatar_color AS sender_color FROM study_group_messages m JOIN users u ON u.id = m.sender_id WHERE m.id = ?",
        (cur.lastrowid,),
    ).fetchone())
    conn.close()
    return jsonify({
        "message": msg,
        "meeting_id": info["meeting_id"],
        "room_name": info["room_name"],
        "meeting_page_url": meeting_link,
        "call_room_url": info["embed_url"],
    }), 201


@app.route("/api/status", methods=["GET"])
@require_auth
def list_statuses():
    conn = get_db()
    now_iso = datetime.utcnow().isoformat()
    # Auto-remove statuses expired after 24 hours
    expired = conn.execute("SELECT media_path FROM statuses WHERE expires_at <= ?", (now_iso,)).fetchall()
    upload_root = os.path.abspath(app.config["UPLOAD_FOLDER"])
    for e in expired:
        mp = e["media_path"] or ""
        if mp.startswith("/api/uploads/"):
            fname = os.path.basename(mp[len("/api/uploads/"):])
            full_path = os.path.join(app.config["UPLOAD_FOLDER"], fname)
            if fname and os.path.abspath(full_path).startswith(upload_root + os.sep) and os.path.exists(full_path):
                try:
                    os.remove(full_path)
                except OSError:
                    pass
    conn.execute("DELETE FROM statuses WHERE expires_at <= ?", (now_iso,))
    conn.commit()

    # Accepted match peer ids for 'matches'-only status visibility
    matched_rows = conn.execute(
        """
        SELECT CASE WHEN sender_id = ? THEN receiver_id ELSE sender_id END AS pid
        FROM exchange_requests WHERE (sender_id = ? OR receiver_id = ?) AND status = 'accepted'
        """,
        (g.current_user_id, g.current_user_id, g.current_user_id),
    ).fetchall()
    matched_ids = {r["pid"] for r in matched_rows}

    rows = conn.execute(
        """
        SELECT s.*, u.name AS user_name, u.avatar_color AS user_color, u.college AS user_college
        FROM statuses s JOIN users u ON u.id = s.user_id
        WHERE s.expires_at > ?
        ORDER BY s.id DESC
        """,
        (now_iso,),
    ).fetchall()
    conn.close()
    visible = []
    for r in rows:
        item = dict(r)
        if item["visibility"] == "matches" and item["user_id"] != g.current_user_id and item["user_id"] not in matched_ids:
            continue
        visible.append(item)
    return jsonify({"statuses": visible})


@app.route("/api/status", methods=["POST"])
@require_auth
def create_status():
    from datetime import timedelta
    expires_at = (datetime.utcnow() + timedelta(hours=24)).isoformat()
    status_type, content, media_path, bg_color, visibility = "text", "", "", "#6D28D9", "all"

    if request.content_type and "multipart/form-data" in request.content_type:
        content = (request.form.get("content") or "").strip()[:300]
        bg_color = (request.form.get("bg_color") or "#6D28D9").strip()
        visibility = (request.form.get("visibility") or "all").strip()
        file = request.files.get("file")
        if file and file.filename:
            kind = _allowed_file(file.filename, file.mimetype)
            if kind not in ("image", "video"):
                return jsonify({"error": "Status supports images or videos only"}), 400
            safe_name = secure_filename(file.filename) or "status"
            unique_name = f"{uuid.uuid4().hex}_{safe_name}"
            file.save(os.path.join(app.config["UPLOAD_FOLDER"], unique_name))
            status_type = kind
            media_path = f"/api/uploads/{unique_name}"
    else:
        data = request.get_json(silent=True) or {}
        content = (data.get("content") or "").strip()[:300]
        bg_color = (data.get("bg_color") or "#6D28D9").strip()
        visibility = (data.get("visibility") or "all").strip()

    if visibility not in ("all", "matches"):
        visibility = "all"
    if not content and not media_path:
        return jsonify({"error": "Status text or media is required"}), 400

    conn = get_db()
    cur = conn.execute(
        "INSERT INTO statuses (user_id, status_type, content, media_path, bg_color, visibility, expires_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (g.current_user_id, status_type, content, media_path, bg_color, visibility, expires_at),
    )
    conn.commit()
    st = dict(conn.execute(
        "SELECT s.*, u.name AS user_name, u.avatar_color AS user_color FROM statuses s JOIN users u ON u.id = s.user_id WHERE s.id = ?",
        (cur.lastrowid,),
    ).fetchone())
    conn.close()
    return jsonify({"status": st}), 201


@app.route("/api/status/<int:status_id>", methods=["DELETE"])
@require_auth
def delete_status(status_id):
    conn = get_db()
    row = conn.execute("SELECT * FROM statuses WHERE id = ?", (status_id,)).fetchone()
    if not row or row["user_id"] != g.current_user_id:
        conn.close()
        return jsonify({"error": "Status not found"}), 404
    mp = row["media_path"] or ""
    if mp.startswith("/api/uploads/"):
        fname = os.path.basename(mp[len("/api/uploads/"):])
        full_path = os.path.join(app.config["UPLOAD_FOLDER"], fname)
        if os.path.exists(full_path):
            try:
                os.remove(full_path)
            except OSError:
                pass
    conn.execute("DELETE FROM statuses WHERE id = ?", (status_id,))
    conn.commit()
    conn.close()
    return jsonify({"deleted": status_id})


# ---------- Module 6: Learning Session Booking ----------

@app.route("/api/sessions", methods=["GET"])
@require_auth
def list_sessions():
    conn = get_db()
    rows = conn.execute(
        """
        SELECT s.*,
               sk.name AS skill_name, sk.category AS skill_category,
               tu.name AS teacher_name, tu.avatar_color AS teacher_color,
               CASE WHEN tu.share_phone = 1 THEN tu.phone ELSE '' END AS teacher_phone,
               lu.name AS learner_name, lu.avatar_color AS learner_color,
               CASE WHEN lu.share_phone = 1 THEN lu.phone ELSE '' END AS learner_phone,
               EXISTS(SELECT 1 FROM reviews r WHERE r.session_id = s.id AND r.reviewer_id = ?) AS reviewed_by_me
        FROM sessions s
        JOIN skills sk ON sk.id = s.skill_id
        JOIN users tu ON tu.id = s.teacher_id
        JOIN users lu ON lu.id = s.learner_id
        WHERE s.teacher_id = ? OR s.learner_id = ?
        ORDER BY s.session_date DESC, s.session_time DESC
        """,
        (g.current_user_id, g.current_user_id, g.current_user_id),
    ).fetchall()
    conn.close()
    return jsonify({"sessions": [dict(r) for r in rows]})


@app.route("/api/sessions", methods=["POST"])
@require_auth
def create_session():
    data = request.get_json(silent=True) or {}
    teacher_id = int(data.get("teacher_id") or 0)
    learner_id = int(data.get("learner_id") or 0)
    skill_id = int(data.get("skill_id") or 0)
    title = (data.get("title") or "").strip()
    session_date = (data.get("session_date") or "").strip()
    session_time = (data.get("session_time") or "").strip()
    duration_minutes = int(data.get("duration_minutes") or 60)
    mode = (data.get("mode") or "Online").strip()
    location_or_link = (data.get("location_or_link") or "").strip()
    notes = (data.get("notes") or "").strip()
    request_id = data.get("request_id") or None

    if not teacher_id or not learner_id or not skill_id or not title or not session_date or not session_time:
        return jsonify({"error": "Teacher, learner, skill, title, date, and time are required"}), 400
    if g.current_user_id not in (teacher_id, learner_id):
        return jsonify({"error": "You must be either the teacher or learner"}), 403
    if mode not in ("Online", "Offline", "Phone Call"):
        mode = "Online"
    if mode == "Phone Call" and not location_or_link and request_id:
        location_or_link = f"https://meet.ffmuc.net/skillswap-lesson-{request_id}#config.startWithVideoMuted=true"

    conn = get_db()
    cur = conn.execute(
        """
        INSERT INTO sessions
        (request_id, teacher_id, learner_id, skill_id, title, session_date, session_time,
         duration_minutes, mode, location_or_link, notes, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'scheduled')
        """,
        (request_id, teacher_id, learner_id, skill_id, title, session_date, session_time,
         duration_minutes, mode, location_or_link, notes),
    )
    sid = cur.lastrowid

    if request_id:
        other_id = learner_id if teacher_id == g.current_user_id else teacher_id
        conn.execute(
            "INSERT INTO messages (request_id, sender_id, receiver_id, content, msg_type) VALUES (?, ?, ?, ?, 'session')",
            (request_id, g.current_user_id, other_id,
             f"Scheduled session: {title} on {session_date} at {session_time} ({duration_minutes} mins, {mode})"),
        )

    conn.commit()
    row = dict(conn.execute(
        """
        SELECT s.*, sk.name AS skill_name, tu.name AS teacher_name, lu.name AS learner_name
        FROM sessions s JOIN skills sk ON sk.id = s.skill_id
        JOIN users tu ON tu.id = s.teacher_id JOIN users lu ON lu.id = s.learner_id
        WHERE s.id = ?
        """,
        (sid,),
    ).fetchone())
    conn.close()
    return jsonify({"session": row}), 201


@app.route("/api/sessions/<int:session_id>/status", methods=["POST"])
@require_auth
def update_session_status(session_id):
    data = request.get_json(silent=True) or {}
    new_status = (data.get("status") or "").strip().lower()
    if new_status not in ("completed", "cancelled"):
        return jsonify({"error": "status must be 'completed' or 'cancelled'"}), 400

    conn = get_db()
    s = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
    if not s or g.current_user_id not in (s["teacher_id"], s["learner_id"]):
        conn.close()
        return jsonify({"error": "Session not found"}), 404

    points_awarded_now = 0
    if new_status == "completed" and s["status"] != "completed" and not s["points_awarded"]:
        _award_points(conn, s["teacher_id"], 50, f"Completed teaching session: {s['title']}", "session")
        _award_points(conn, s["learner_id"], 50, f"Completed learning session: {s['title']}", "session")
        # Check "teach 5 students" bonus
        taught_count = conn.execute(
            "SELECT COUNT(DISTINCT learner_id) AS c FROM sessions WHERE teacher_id = ? AND status = 'completed'",
            (s["teacher_id"],),
        ).fetchone()["c"]
        if taught_count == 5:
            _award_points(conn, s["teacher_id"], 100, "Bonus: Taught 5 unique students!", "bonus")
        conn.execute("UPDATE sessions SET status = 'completed', points_awarded = 1 WHERE id = ?", (session_id,))
        points_awarded_now = 50
    else:
        conn.execute("UPDATE sessions SET status = ? WHERE id = ?", (new_status, session_id))

    conn.commit()
    conn.close()
    return jsonify({"id": session_id, "status": new_status, "points_awarded": points_awarded_now})


# ---------- Module 7: Skill Progress Tracking ----------

@app.route("/api/progress", methods=["GET"])
@require_auth
def get_progress():
    conn = get_db()
    rows = conn.execute(
        """
        SELECT p.*, s.name AS skill_name, s.category AS skill_category
        FROM progress_topics p
        JOIN skills s ON s.id = p.skill_id
        WHERE p.user_id = ?
        ORDER BY s.name ASC, p.id ASC
        """,
        (g.current_user_id,),
    ).fetchall()
    conn.close()

    grouped = {}
    for r in rows:
        item = dict(r)
        key = item["skill_id"]
        if key not in grouped:
            grouped[key] = {
                "skill_id": key,
                "skill_name": item["skill_name"],
                "skill_category": item["skill_category"],
                "topics": [],
                "overall_percent": 0,
            }
        grouped[key]["topics"].append(item)

    groups = list(grouped.values())
    for grp in groups:
        if grp["topics"]:
            grp["overall_percent"] = round(sum(t["percent"] for t in grp["topics"]) / len(grp["topics"]))

    return jsonify({"groups": groups, "topics": [dict(r) for r in rows]})


@app.route("/api/progress", methods=["POST"])
@require_auth
def add_progress_topic():
    data = request.get_json(silent=True) or {}
    skill_id = int(data.get("skill_id") or 0)
    topic_name = (data.get("topic_name") or "").strip()
    percent = max(0, min(100, int(data.get("percent") or 0)))
    if not skill_id or not topic_name:
        return jsonify({"error": "skill_id and topic_name are required"}), 400

    is_done = 1 if percent >= 100 else 0
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO progress_topics (user_id, skill_id, topic_name, percent, is_completed, reward_claimed) VALUES (?, ?, ?, ?, ?, ?)",
        (g.current_user_id, skill_id, topic_name, percent, is_done, 0),
    )
    tid = cur.lastrowid
    pts_earned = 0
    if is_done:
        _award_points(conn, g.current_user_id, 30, f"Completed learning goal: {topic_name}", "goal")
        conn.execute("UPDATE progress_topics SET reward_claimed = 1 WHERE id = ?", (tid,))
        pts_earned = 30
    conn.commit()
    topic = dict(conn.execute("SELECT * FROM progress_topics WHERE id = ?", (tid,)).fetchone())
    conn.close()
    return jsonify({"topic": topic, "points_awarded": pts_earned}), 201


@app.route("/api/progress/<int:topic_id>", methods=["PUT"])
@require_auth
def update_progress_topic(topic_id):
    data = request.get_json(silent=True) or {}
    percent = max(0, min(100, int(data.get("percent", 0))))
    is_done = 1 if percent >= 100 else 0
    conn = get_db()
    existing = conn.execute(
        "SELECT * FROM progress_topics WHERE id = ? AND user_id = ?", (topic_id, g.current_user_id)
    ).fetchone()
    if not existing:
        conn.close()
        return jsonify({"error": "Topic not found"}), 404

    pts_earned = 0
    reward_claimed = existing["reward_claimed"]
    if is_done and not reward_claimed:
        _award_points(conn, g.current_user_id, 30, f"Completed learning goal: {existing['topic_name']}", "goal")
        reward_claimed = 1
        pts_earned = 30

    conn.execute(
        "UPDATE progress_topics SET percent = ?, is_completed = ?, reward_claimed = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (percent, is_done, reward_claimed, topic_id),
    )
    conn.commit()
    topic = dict(conn.execute("SELECT * FROM progress_topics WHERE id = ?", (topic_id,)).fetchone())
    conn.close()
    return jsonify({"topic": topic, "points_awarded": pts_earned})


@app.route("/api/progress/<int:topic_id>", methods=["DELETE"])
@require_auth
def delete_progress_topic(topic_id):
    conn = get_db()
    conn.execute("DELETE FROM progress_topics WHERE id = ? AND user_id = ?", (topic_id, g.current_user_id))
    conn.commit()
    conn.close()
    return jsonify({"deleted": topic_id})


# ---------- Module 8: Rating & Feedback ----------

@app.route("/api/reviews", methods=["GET"])
@require_auth
def list_reviews():
    user_id = int(request.args.get("user_id") or g.current_user_id)
    conn = get_db()
    received = conn.execute(
        """
        SELECT r.*, u.name AS reviewer_name, u.avatar_color AS reviewer_color, s.title AS session_title
        FROM reviews r
        JOIN users u ON u.id = r.reviewer_id
        LEFT JOIN sessions s ON s.id = r.session_id
        WHERE r.reviewee_id = ?
        ORDER BY r.created_at DESC
        """,
        (user_id,),
    ).fetchall()
    given = conn.execute(
        """
        SELECT r.*, u.name AS reviewee_name, u.avatar_color AS reviewee_color, s.title AS session_title
        FROM reviews r
        JOIN users u ON u.id = r.reviewee_id
        LEFT JOIN sessions s ON s.id = r.session_id
        WHERE r.reviewer_id = ?
        ORDER BY r.created_at DESC
        """,
        (user_id,),
    ).fetchall()
    conn.close()
    return jsonify({"received": [dict(r) for r in received], "given": [dict(r) for r in given]})


@app.route("/api/reviews", methods=["POST"])
@require_auth
def create_review():
    data = request.get_json(silent=True) or {}
    session_id = data.get("session_id") or None
    reviewee_id = int(data.get("reviewee_id") or 0)
    teaching = max(1, min(5, int(data.get("teaching_rating") or 5)))
    comm = max(1, min(5, int(data.get("communication_rating") or 5)))
    overall = max(1, min(5, int(data.get("overall_rating") or 5)))
    comment = (data.get("comment") or "").strip()

    if not reviewee_id or reviewee_id == g.current_user_id:
        return jsonify({"error": "Valid reviewee_id is required"}), 400

    conn = get_db()
    if session_id:
        dup = conn.execute(
            "SELECT id FROM reviews WHERE session_id = ? AND reviewer_id = ?",
            (session_id, g.current_user_id),
        ).fetchone()
        if dup:
            conn.close()
            return jsonify({"error": "You already reviewed this session"}), 409

    cur = conn.execute(
        """
        INSERT INTO reviews (session_id, reviewer_id, reviewee_id, teaching_rating, communication_rating, overall_rating, comment)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (session_id, g.current_user_id, reviewee_id, teaching, comm, overall, comment),
    )
    rid = cur.lastrowid
    if overall >= 4:
        _award_points(conn, reviewee_id, 20, "Received positive peer feedback", "review")
    _check_and_unlock_badges(conn, reviewee_id)
    conn.commit()
    conn.close()
    return jsonify({"id": rid, "points_awarded_to_peer": 20 if overall >= 4 else 0}), 201


# ---------- Module 9: Rewards, Badges & Leaderboard ----------

@app.route("/api/rewards")
@require_auth
def get_rewards():
    conn = get_db()
    _check_and_unlock_badges(conn, g.current_user_id)
    conn.commit()
    user = conn.execute("SELECT points FROM users WHERE id = ?", (g.current_user_id,)).fetchone()
    tx = conn.execute(
        "SELECT * FROM point_transactions WHERE user_id = ? ORDER BY id DESC LIMIT 30",
        (g.current_user_id,),
    ).fetchall()
    badges = conn.execute(
        """
        SELECT b.*,
               CASE WHEN ub.id IS NOT NULL THEN 1 ELSE 0 END AS unlocked,
               ub.earned_at
        FROM badges b
        LEFT JOIN user_badges ub ON ub.badge_id = b.id AND ub.user_id = ?
        ORDER BY unlocked DESC, b.threshold_points ASC
        """,
        (g.current_user_id,),
    ).fetchall()
    rank = conn.execute(
        "SELECT COUNT(*) + 1 AS r FROM users WHERE points > ?", (user["points"],)
    ).fetchone()["r"]
    conn.close()
    return jsonify({
        "points": user["points"],
        "rank": rank,
        "transactions": [dict(t) for t in tx],
        "badges": [dict(b) for b in badges],
    })


@app.route("/api/leaderboard")
@require_auth
def leaderboard():
    college = (request.args.get("college") or "").strip().lower()
    conn = get_db()
    rows = conn.execute(
        """
        SELECT u.id, u.name, u.college, u.department, u.avatar_color, u.points, u.role_type,
               (SELECT COUNT(*) FROM sessions s WHERE s.teacher_id = u.id AND s.status = 'completed') AS sessions_taught,
               (SELECT COUNT(*) FROM user_badges ub WHERE ub.user_id = u.id) AS badge_count,
               (SELECT COALESCE(AVG(r.overall_rating), 4.5) FROM reviews r WHERE r.reviewee_id = u.id) AS avg_rating
        FROM users u
        ORDER BY u.points DESC, sessions_taught DESC
        LIMIT 30
        """
    ).fetchall()
    conn.close()
    data = [dict(r) for r in rows]
    if college:
        data = [x for x in data if college in (x.get("college") or "").lower()]
    for idx, item in enumerate(data, start=1):
        item["rank"] = idx
        item["avg_rating"] = round(float(item["avg_rating"] or 4.5), 1)
    return jsonify({"leaderboard": data})


# ---------- Module 10: Certificate Generation ----------

@app.route("/api/certificates", methods=["GET"])
@require_auth
def list_certificates():
    conn = get_db()
    certs = conn.execute(
        """
        SELECT c.*, s.name AS skill_name, s.category AS skill_category, u.name AS user_name
        FROM certificates c
        JOIN skills s ON s.id = c.skill_id
        JOIN users u ON u.id = c.user_id
        WHERE c.user_id = ?
        ORDER BY c.issued_at DESC
        """,
        (g.current_user_id,),
    ).fetchall()

    # Skills eligible to generate certificates (any skill with >=1 completed session or 100% progress)
    eligible = conn.execute(
        """
        SELECT DISTINCT sk.id AS skill_id, sk.name AS skill_name, sk.category,
               (SELECT COUNT(*) FROM sessions s WHERE s.skill_id = sk.id AND (s.teacher_id = ? OR s.learner_id = ?) AND s.status = 'completed') AS completed_sessions
        FROM skills sk
        WHERE sk.id IN (
            SELECT skill_id FROM sessions WHERE (teacher_id = ? OR learner_id = ?) AND status = 'completed'
            UNION
            SELECT skill_id FROM progress_topics WHERE user_id = ? AND is_completed = 1
        )
        """,
        (g.current_user_id, g.current_user_id, g.current_user_id, g.current_user_id, g.current_user_id),
    ).fetchall()
    conn.close()
    return jsonify({
        "certificates": [dict(c) for c in certs],
        "eligible_skills": [dict(e) for e in eligible],
    })


@app.route("/api/certificates/generate", methods=["POST"])
@require_auth
def generate_certificate():
    data = request.get_json(silent=True) or {}
    skill_id = int(data.get("skill_id") or 0)
    if not skill_id:
        return jsonify({"error": "skill_id is required"}), 400

    conn = get_db()
    existing = conn.execute(
        "SELECT * FROM certificates WHERE user_id = ? AND skill_id = ?",
        (g.current_user_id, skill_id),
    ).fetchone()
    if existing:
        row = dict(conn.execute(
            "SELECT c.*, s.name AS skill_name, u.name AS user_name FROM certificates c JOIN skills s ON s.id = c.skill_id JOIN users u ON u.id = c.user_id WHERE c.id = ?",
            (existing["id"],),
        ).fetchone())
        conn.close()
        return jsonify({"certificate": row})

    cnt = conn.execute(
        "SELECT COUNT(*) AS c FROM sessions WHERE skill_id = ? AND (teacher_id = ? OR learner_id = ?) AND status = 'completed'",
        (skill_id, g.current_user_id, g.current_user_id),
    ).fetchone()["c"]
    peer = conn.execute(
        """
        SELECT u.name FROM sessions s
        JOIN users u ON u.id = CASE WHEN s.teacher_id = ? THEN s.learner_id ELSE s.teacher_id END
        WHERE s.skill_id = ? AND (s.teacher_id = ? OR s.learner_id = ?) AND s.status = 'completed'
        LIMIT 1
        """,
        (g.current_user_id, skill_id, g.current_user_id, g.current_user_id),
    ).fetchone()
    goal_done = conn.execute(
        "SELECT COUNT(*) AS c FROM progress_topics WHERE user_id = ? AND skill_id = ? AND is_completed = 1",
        (g.current_user_id, skill_id),
    ).fetchone()["c"]

    if cnt == 0 and goal_done == 0:
        conn.close()
        return jsonify({"error": "Complete at least 1 session or learning goal for this skill first"}), 400

    sk = conn.execute("SELECT name FROM skills WHERE id = ?", (skill_id,)).fetchone()
    if not sk:
        conn.close()
        return jsonify({"error": "Skill not found"}), 404

    code = f"SS-{datetime.now().year}-{sk['name'][:2].upper()}-{secrets.randbelow(8999) + 1000}"
    cur = conn.execute(
        "INSERT INTO certificates (certificate_code, user_id, skill_id, sessions_completed, issued_by_peer) VALUES (?, ?, ?, ?, ?)",
        (code, g.current_user_id, skill_id, max(cnt, 1), peer["name"] if peer else "SkillSwap Learning Goal"),
    )
    conn.commit()
    cert = dict(conn.execute(
        "SELECT c.*, s.name AS skill_name, u.name AS user_name FROM certificates c JOIN skills s ON s.id = c.skill_id JOIN users u ON u.id = c.user_id WHERE c.id = ?",
        (cur.lastrowid,),
    ).fetchone())
    conn.close()
    return jsonify({"certificate": cert}), 201


@app.route("/api/certificates/<certificate_code>/view")
def view_certificate(certificate_code):
    conn = get_db()
    cert = conn.execute(
        """
        SELECT c.*, s.name AS skill_name, s.category AS skill_category,
               u.name AS user_name, u.college AS user_college
        FROM certificates c
        JOIN skills s ON s.id = c.skill_id
        JOIN users u ON u.id = c.user_id
        WHERE c.certificate_code = ?
        """,
        (certificate_code,),
    ).fetchone()
    conn.close()
    if not cert:
        return "Certificate not found", 404
    issued_date = html_escape((cert["issued_at"] or "")[:10])
    safe_code = html_escape(cert["certificate_code"])
    safe_user = html_escape(cert["user_name"])
    safe_skill = html_escape(cert["skill_name"])
    safe_peer = html_escape(cert["issued_by_peer"])
    sessions_cnt = int(cert["sessions_completed"] or 1)
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>SkillSwap Certificate - {safe_code}</title>
<style>
  body {{ margin:0; padding:40px; background:#0f172a; font-family:'Segoe UI',system-ui,sans-serif; display:flex; flex-direction:column; align-items:center; justify-content:center; min-height:100vh; }}
  .cert {{ width:920px; max-width:95vw; background:linear-gradient(135deg,#ffffff 0%,#f8fafc 100%); border-radius:20px; padding:56px 64px; box-shadow:0 30px 70px rgba(0,0,0,0.45); border:10px solid #4f46e5; position:relative; text-align:center; box-sizing:border-box; }}
  .inner-border {{ position:absolute; inset:14px; border:2px dashed #c7d2fe; border-radius:10px; pointer-events:none; }}
  .badge {{ display:inline-block; background:#eef2ff; color:#4f46e5; font-weight:700; letter-spacing:2px; font-size:12px; padding:8px 20px; border-radius:99px; text-transform:uppercase; }}
  h1 {{ font-size:40px; margin:20px 0 8px; color:#0f172a; letter-spacing:-0.5px; }}
  .sub {{ color:#64748b; font-size:16px; margin-bottom:28px; }}
  .name {{ font-size:42px; font-weight:800; color:#4f46e5; margin:10px 0; border-bottom:2px solid #e2e8f0; display:inline-block; padding:0 28px 8px; }}
  .skill {{ font-size:26px; font-weight:700; color:#0d9488; margin:18px 0 8px; }}
  .meta {{ color:#475569; font-size:15px; line-height:1.7; max-width:650px; margin:0 auto 36px; }}
  .footer {{ display:flex; justify-content:space-between; align-items:flex-end; margin-top:32px; padding-top:20px; border-top:1px solid #e2e8f0; font-size:13px; color:#64748b; }}
  .sig {{ font-weight:700; color:#0f172a; font-size:15px; margin-bottom:4px; }}
  .disclaimer {{ margin-top:24px; font-size:11px; color:#94a3b8; font-style:italic; }}
  .print-btn {{ margin-top:24px; background:#4f46e5; color:#fff; border:none; padding:12px 28px; border-radius:10px; font-size:15px; font-weight:600; cursor:pointer; }}
  @media print {{ body {{ background:#fff; padding:0; }} .print-btn {{ display:none; }} .cert {{ box-shadow:none; width:100%; }} }}
</style>
</head>
<body>
  <div class="cert">
    <div class="inner-border"></div>
    <div class="badge">SkillSwap &bull; Peer Learning Platform</div>
    <h1>Certificate of Participation</h1>
    <div class="sub">This proudly certifies that</div>
    <div class="name">{safe_user}</div>
    <div class="skill">{safe_skill}</div>
    <div class="meta">
      has actively participated in peer-to-peer skill exchange learning on <strong>SkillSwap</strong>
      ({sessions_cnt} verified session{'s' if sessions_cnt != 1 else ''} / milestone completed)
      in collaboration with <strong>{safe_peer}</strong>.
    </div>
    <div class="footer">
      <div style="text-align:left"><div class="sig">{issued_date}</div><div>Date Issued</div></div>
      <div><div class="sig">{safe_code}</div><div>Certificate ID</div></div>
      <div style="text-align:right"><div class="sig">SkillSwap Community</div><div>Platform Verification</div></div>
    </div>
    <div class="disclaimer">
      Note: This is a SkillSwap platform-issued participation/completion certificate recognizing peer skill exchange activity. It is not an officially accredited academic qualification.
    </div>
  </div>
  <button class="print-btn" onclick="window.print()">Print / Save as PDF</button>
</body>
</html>"""
    return Response(html, mimetype="text/html")


# ---------- Dashboard Overview ----------

@app.route("/api/dashboard")
@require_auth
def dashboard():
    conn = get_db()
    me_user = _serialize_user(conn, g.current_user_id, include_email=True)
    other_ids = [r["id"] for r in conn.execute("SELECT id FROM users WHERE id != ?", (g.current_user_id,)).fetchall()]
    top_matches = []
    for oid in other_ids:
        cand = _serialize_user(conn, oid, include_email=False)
        top_matches.append({"user": cand, "match": compute_match_score(me_user, cand)})
    top_matches.sort(key=lambda x: (x["match"]["is_mutual"], x["match"]["score"]), reverse=True)

    pending_incoming = conn.execute(
        "SELECT COUNT(*) AS c FROM exchange_requests WHERE receiver_id = ? AND status = 'pending'",
        (g.current_user_id,),
    ).fetchone()["c"]
    unread_msgs = conn.execute(
        "SELECT COUNT(*) AS c FROM messages WHERE receiver_id = ? AND is_read = 0",
        (g.current_user_id,),
    ).fetchone()["c"]
    upcoming_sessions = conn.execute(
        """
        SELECT s.*, sk.name AS skill_name,
               tu.name AS teacher_name, lu.name AS learner_name
        FROM sessions s
        JOIN skills sk ON sk.id = s.skill_id
        JOIN users tu ON tu.id = s.teacher_id
        JOIN users lu ON lu.id = s.learner_id
        WHERE (s.teacher_id = ? OR s.learner_id = ?) AND s.status = 'scheduled'
        ORDER BY s.session_date ASC, s.session_time ASC
        LIMIT 4
        """,
        (g.current_user_id, g.current_user_id),
    ).fetchall()
    badge_count = conn.execute(
        "SELECT COUNT(*) AS c FROM user_badges WHERE user_id = ?", (g.current_user_id,)
    ).fetchone()["c"]
    conn.close()
    return jsonify({
        "user": me_user,
        "stats": {
            "points": me_user["points"],
            "completed_sessions": me_user["completed_sessions"],
            "pending_requests": pending_incoming,
            "unread_messages": unread_msgs,
            "badges_unlocked": badge_count,
            "avg_rating": me_user["avg_rating"],
        },
        "top_matches": top_matches[:4],
        "upcoming_sessions": [dict(s) for s in upcoming_sessions],
        "ai_engine": "scikit-learn TF-IDF + Cosine" if SKLEARN_AVAILABLE else "Pure-Python TF Cosine",
    })


if __name__ == "__main__":
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "true").lower() == "true"
    print(f"SkillSwap running on http://localhost:{port} (AI Engine: {'scikit-learn TF-IDF' if SKLEARN_AVAILABLE else 'Pure-Python TF Cosine'})")
    app.run(host=host, port=port, debug=debug)
