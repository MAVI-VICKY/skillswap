import os
import sqlite3
import json
from datetime import datetime, timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DATABASE_PATH", os.path.join(BASE_DIR, "skillswap.db"))
if not os.path.isabs(DB_PATH):
    DB_PATH = os.path.join(BASE_DIR, DB_PATH)

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role_type TEXT DEFAULT 'Student', -- Student, Mentor, Working Professional, Learner
    college TEXT DEFAULT '',
    department TEXT DEFAULT '',
    year_of_study TEXT DEFAULT '',
    city TEXT DEFAULT '',
    bio TEXT DEFAULT '',
    career_goal TEXT DEFAULT '',
    availability TEXT DEFAULT 'Weekdays Evening', -- comma-separated slots
    preferred_mode TEXT DEFAULT 'Both', -- Online, Offline, Both
    avatar_color TEXT DEFAULT '#4F46E5',
    avatar_url TEXT DEFAULT '',
    phone TEXT DEFAULT '',
    share_phone INTEGER DEFAULT 1,
    is_verified INTEGER DEFAULT 0,
    points INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS skills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    category TEXT NOT NULL,
    tags TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS user_skills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    skill_id INTEGER NOT NULL,
    skill_type TEXT NOT NULL CHECK (skill_type IN ('teach', 'learn')),
    proficiency TEXT DEFAULT 'Intermediate', -- Beginner, Intermediate, Advanced
    description TEXT DEFAULT '',
    UNIQUE(user_id, skill_id, skill_type),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (skill_id) REFERENCES skills(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS exchange_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sender_id INTEGER NOT NULL,
    receiver_id INTEGER NOT NULL,
    teach_skill_id INTEGER,
    learn_skill_id INTEGER,
    message TEXT DEFAULT '',
    match_score REAL DEFAULT 0.0,
    status TEXT DEFAULT 'pending' CHECK (status IN ('pending', 'accepted', 'rejected', 'cancelled')),
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (sender_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (receiver_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (teach_skill_id) REFERENCES skills(id) ON DELETE SET NULL,
    FOREIGN KEY (learn_skill_id) REFERENCES skills(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id INTEGER NOT NULL,
    sender_id INTEGER NOT NULL,
    receiver_id INTEGER NOT NULL,
    content TEXT DEFAULT '',
    msg_type TEXT DEFAULT 'text' CHECK (msg_type IN ('text', 'image', 'document', 'session', 'call', 'voice')),
    attachment_path TEXT DEFAULT '',
    attachment_name TEXT DEFAULT '',
    is_read INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (request_id) REFERENCES exchange_requests(id) ON DELETE CASCADE,
    FOREIGN KEY (sender_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (receiver_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id INTEGER,
    teacher_id INTEGER NOT NULL,
    learner_id INTEGER NOT NULL,
    skill_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    session_date TEXT NOT NULL,
    session_time TEXT NOT NULL,
    duration_minutes INTEGER DEFAULT 60,
    mode TEXT DEFAULT 'Online' CHECK (mode IN ('Online', 'Offline', 'Phone Call')),
    location_or_link TEXT DEFAULT '',
    notes TEXT DEFAULT '',
    status TEXT DEFAULT 'scheduled' CHECK (status IN ('scheduled', 'completed', 'cancelled')),
    points_awarded INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (request_id) REFERENCES exchange_requests(id) ON DELETE SET NULL,
    FOREIGN KEY (teacher_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (learner_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (skill_id) REFERENCES skills(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS progress_topics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    skill_id INTEGER NOT NULL,
    topic_name TEXT NOT NULL,
    percent INTEGER DEFAULT 0 CHECK (percent >= 0 AND percent <= 100),
    is_completed INTEGER DEFAULT 0,
    reward_claimed INTEGER DEFAULT 0,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (skill_id) REFERENCES skills(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER,
    reviewer_id INTEGER NOT NULL,
    reviewee_id INTEGER NOT NULL,
    teaching_rating INTEGER NOT NULL CHECK (teaching_rating BETWEEN 1 AND 5),
    communication_rating INTEGER NOT NULL CHECK (communication_rating BETWEEN 1 AND 5),
    overall_rating INTEGER NOT NULL CHECK (overall_rating BETWEEN 1 AND 5),
    comment TEXT DEFAULT '',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE SET NULL,
    FOREIGN KEY (reviewer_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (reviewee_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS point_transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    points INTEGER NOT NULL,
    reason TEXT NOT NULL,
    category TEXT DEFAULT 'general',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS badges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    icon TEXT NOT NULL,
    threshold_points INTEGER DEFAULT 0,
    criteria_type TEXT DEFAULT 'points'
);

CREATE TABLE IF NOT EXISTS user_badges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    badge_id INTEGER NOT NULL,
    earned_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, badge_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (badge_id) REFERENCES badges(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS certificates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    certificate_code TEXT UNIQUE NOT NULL,
    user_id INTEGER NOT NULL,
    skill_id INTEGER NOT NULL,
    sessions_completed INTEGER DEFAULT 0,
    issued_by_peer TEXT DEFAULT 'SkillSwap Community',
    issued_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (skill_id) REFERENCES skills(id) ON DELETE CASCADE
);
"""


def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def _migrate_schema(conn):
    """Safely upgrade existing SQLite databases with call, voice, and WhatsApp Phase 1 chat features."""
    user_cols = {r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()}
    if "phone" not in user_cols:
        conn.execute("ALTER TABLE users ADD COLUMN phone TEXT DEFAULT ''")
    if "share_phone" not in user_cols:
        conn.execute("ALTER TABLE users ADD COLUMN share_phone INTEGER DEFAULT 1")
    if "last_seen_at" not in user_cols:
        conn.execute("ALTER TABLE users ADD COLUMN last_seen_at TEXT DEFAULT ''")
    if "is_typing_to" not in user_cols:
        conn.execute("ALTER TABLE users ADD COLUMN is_typing_to INTEGER DEFAULT NULL")
    if "typing_updated_at" not in user_cols:
        conn.execute("ALTER TABLE users ADD COLUMN typing_updated_at TEXT DEFAULT ''")

    # Upgrade messages CHECK constraint to allow 'call' and 'voice'
    msg_sql_row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='messages'"
    ).fetchone()
    if msg_sql_row and "'voice'" not in (msg_sql_row["sql"] or ""):
        conn.execute("PRAGMA foreign_keys = OFF;")
        conn.execute("""
            CREATE TABLE messages_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_id INTEGER NOT NULL,
                sender_id INTEGER NOT NULL,
                receiver_id INTEGER NOT NULL,
                content TEXT DEFAULT '',
                msg_type TEXT DEFAULT 'text' CHECK (msg_type IN ('text', 'image', 'document', 'session', 'call', 'voice')),
                attachment_path TEXT DEFAULT '',
                attachment_name TEXT DEFAULT '',
                is_read INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (request_id) REFERENCES exchange_requests(id) ON DELETE CASCADE,
                FOREIGN KEY (sender_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (receiver_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)
        conn.execute("INSERT INTO messages_new SELECT * FROM messages")
        conn.execute("DROP TABLE messages")
        conn.execute("ALTER TABLE messages_new RENAME TO messages")
        conn.execute("PRAGMA foreign_keys = ON;")

    # Add Phase 1 WhatsApp message columns safely
    msg_cols = {r["name"] for r in conn.execute("PRAGMA table_info(messages)").fetchall()}
    if "reply_to_id" not in msg_cols:
        conn.execute("ALTER TABLE messages ADD COLUMN reply_to_id INTEGER DEFAULT NULL")
    if "is_edited" not in msg_cols:
        conn.execute("ALTER TABLE messages ADD COLUMN is_edited INTEGER DEFAULT 0")
    if "edited_at" not in msg_cols:
        conn.execute("ALTER TABLE messages ADD COLUMN edited_at TEXT DEFAULT ''")
    if "is_pinned" not in msg_cols:
        conn.execute("ALTER TABLE messages ADD COLUMN is_pinned INTEGER DEFAULT 0")
    if "is_starred" not in msg_cols:
        conn.execute("ALTER TABLE messages ADD COLUMN is_starred INTEGER DEFAULT 0")
    if "is_forwarded" not in msg_cols:
        conn.execute("ALTER TABLE messages ADD COLUMN is_forwarded INTEGER DEFAULT 0")
    if "delivered_at" not in msg_cols:
        conn.execute("ALTER TABLE messages ADD COLUMN delivered_at TEXT DEFAULT ''")
    if "reactions_json" not in msg_cols:
        conn.execute("ALTER TABLE messages ADD COLUMN reactions_json TEXT DEFAULT '{}'")

    # Upgrade sessions CHECK constraint to allow 'Phone Call'
    sess_sql_row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='sessions'"
    ).fetchone()
    if sess_sql_row and "'Phone Call'" not in (sess_sql_row["sql"] or ""):
        conn.execute("PRAGMA foreign_keys = OFF;")
        conn.execute("""
            CREATE TABLE sessions_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_id INTEGER,
                teacher_id INTEGER NOT NULL,
                learner_id INTEGER NOT NULL,
                skill_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                session_date TEXT NOT NULL,
                session_time TEXT NOT NULL,
                duration_minutes INTEGER DEFAULT 60,
                mode TEXT DEFAULT 'Online' CHECK (mode IN ('Online', 'Offline', 'Phone Call')),
                location_or_link TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                status TEXT DEFAULT 'scheduled' CHECK (status IN ('scheduled', 'completed', 'cancelled')),
                points_awarded INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (request_id) REFERENCES exchange_requests(id) ON DELETE SET NULL,
                FOREIGN KEY (teacher_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (learner_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (skill_id) REFERENCES skills(id) ON DELETE CASCADE
            )
        """)
        conn.execute("INSERT INTO sessions_new SELECT * FROM sessions")
        conn.execute("DROP TABLE sessions")
        conn.execute("ALTER TABLE sessions_new RENAME TO sessions")
        conn.execute("PRAGMA foreign_keys = ON;")

    # Phase 2 tables: Study Groups, 24h Status Updates, Chat Settings, Block & Report
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS study_groups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT DEFAULT '',
            skill_tag TEXT DEFAULT 'General',
            created_by INTEGER NOT NULL,
            avatar_color TEXT DEFAULT '#6D28D9',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS study_group_members (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            role TEXT DEFAULT 'member' CHECK (role IN ('admin', 'member')),
            joined_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(group_id, user_id),
            FOREIGN KEY (group_id) REFERENCES study_groups(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS study_group_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            sender_id INTEGER NOT NULL,
            content TEXT DEFAULT '',
            msg_type TEXT DEFAULT 'text' CHECK (msg_type IN ('text', 'image', 'video', 'document', 'voice', 'call')),
            attachment_path TEXT DEFAULT '',
            attachment_name TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (group_id) REFERENCES study_groups(id) ON DELETE CASCADE,
            FOREIGN KEY (sender_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS statuses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            status_type TEXT DEFAULT 'text' CHECK (status_type IN ('text', 'image', 'video')),
            content TEXT DEFAULT '',
            media_path TEXT DEFAULT '',
            bg_color TEXT DEFAULT '#6D28D9',
            visibility TEXT DEFAULT 'all' CHECK (visibility IN ('all', 'matches')),
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            expires_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS chat_settings (
            user_id INTEGER NOT NULL,
            request_id INTEGER NOT NULL,
            is_archived INTEGER DEFAULT 0,
            is_muted INTEGER DEFAULT 0,
            PRIMARY KEY (user_id, request_id),
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (request_id) REFERENCES exchange_requests(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS blocked_users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            blocker_id INTEGER NOT NULL,
            blocked_id INTEGER NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(blocker_id, blocked_id),
            FOREIGN KEY (blocker_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (blocked_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS user_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            reporter_id INTEGER NOT NULL,
            reported_id INTEGER NOT NULL,
            reason TEXT NOT NULL,
            details TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (reporter_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (reported_id) REFERENCES users(id) ON DELETE CASCADE
        );
    """)

    # Ensure catalog rows (skills & badges) exist; no fake demo users/groups/statuses are seeded.
    conn.commit()


def init_db(seed=True):
    conn = get_db()
    conn.executescript(SCHEMA_SQL)
    conn.commit()
    _migrate_schema(conn)
    if seed:
        seed_catalog(conn)
    conn.close()


def seed_catalog(conn):
    """Seed only the master skills catalog and unlockable achievement badges (no demo users)."""
    skills_seed = [
        ("Python Programming", "Programming", "python coding scripting backend automation data science"),
        ("Java Programming", "Programming", "java oop spring android backend"),
        ("JavaScript", "Programming", "js frontend web nodejs react"),
        ("React.js", "Programming", "react frontend spa hooks ui web"),
        ("Kotlin & Android", "Programming", "android kotlin mobile compose app"),
        ("Flask & REST APIs", "Programming", "flask python api backend web"),
        ("C++ & DSA", "Programming", "cpp algorithms data structures competitive coding"),
        ("SQL & Databases", "Database", "sql mysql sqlite postgresql database queries"),
        ("Power BI", "Data & AI", "powerbi visualization dashboard analytics bi"),
        ("Machine Learning", "Data & AI", "ml ai sklearn models prediction python"),
        ("Data Analysis (Pandas)", "Data & AI", "pandas numpy data cleaning analytics excel python"),
        ("UI/UX Design", "Design", "ui ux user interface experience wireframe prototype"),
        ("Figma", "Design", "figma ui prototype design system mockup"),
        ("Adobe Photoshop", "Design", "photoshop image editing graphic poster design"),
        ("Canva Design", "Design", "canva posters slides social media graphics"),
        ("Video Editing", "Media", "premiere capcut davinci reels video editing"),
        ("Photography", "Media", "camera composition lighting portraits editing"),
        ("Excel & Spreadsheets", "Business", "excel formulas pivot tables finance accounting"),
        ("Accounting & Finance", "Business", "accounting tally bookkeeping finance gst"),
        ("Digital Marketing", "Business", "seo social media ads marketing branding"),
        ("Public Speaking", "Communication", "presentation confidence communication stage speaking"),
        ("Content Writing", "Communication", "writing blogging copywriting storytelling english"),
        ("Resume & Interview Prep", "Communication", "career resume linkedin interview placement"),
        ("Tamil Speaking", "Languages", "tamil language conversation culture"),
        ("Spoken English", "Languages", "english fluency grammar conversation"),
        ("Guitar Basics", "Creative", "music guitar chords acoustic songs"),
    ]
    conn.executemany(
        "INSERT OR IGNORE INTO skills (name, category, tags) VALUES (?, ?, ?)",
        skills_seed,
    )
    skill_map = {
        row["name"]: row["id"]
        for row in conn.execute("SELECT id, name FROM skills").fetchall()
    }

    badges_seed = [
        ("first_swap", "First Swap", "Complete your first skill exchange session", "handshake", 50, "sessions_completed:1"),
        ("rising_mentor", "Rising Mentor", "Earn 150 SkillSwap points by helping peers", "star", 150, "points:150"),
        ("top_teacher", "Top Mentor", "Teach 5 completed learning sessions", "trophy", 250, "taught:5"),
        ("goal_crusher", "Goal Crusher", "Complete 3 learning progress milestones", "target", 90, "goals:3"),
        ("five_star", "5-Star Guide", "Receive a 5-star teaching rating", "award", 100, "five_star:1"),
        ("polyglot", "Multi-Skill Explorer", "List 3+ skills you can teach", "layers", 60, "teach_count:3"),
        ("community_pillar", "Community Pillar", "Reach 400+ total SkillSwap points", "crown", 400, "points:400"),
    ]
    conn.executemany(
        "INSERT OR IGNORE INTO badges (code, name, description, icon, threshold_points, criteria_type) VALUES (?, ?, ?, ?, ?, ?)",
        badges_seed,
    )

    conn.commit()
