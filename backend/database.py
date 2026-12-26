import os
import sqlite3
import json
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash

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

    # Provide sample demo phone numbers for quick testing where missing
    demo_phones = [
        ("vignesh@skillswap.app", "+91 90000 10001"),
        ("priya@skillswap.app", "+91 90000 10002"),
        ("karthik@skillswap.app", "+91 90000 10003"),
        ("ananya@skillswap.app", "+91 90000 10004"),
        ("rohan@skillswap.app", "+91 90000 10005"),
        ("meera@skillswap.app", "+91 90000 10006"),
        ("arvind@skillswap.app", "+91 90000 10007"),
        ("divya@skillswap.app", "+91 90000 10008"),
        ("sanjay@skillswap.app", "+91 90000 10009"),
        ("neha@skillswap.app", "+91 90000 10010"),
    ]
    for email, phone in demo_phones:
        conn.execute(
            "UPDATE users SET phone = ? WHERE email = ? AND (phone IS NULL OR phone = '')",
            (phone, email),
        )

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

    # Seed sample study groups if empty
    if conn.execute("SELECT COUNT(*) AS c FROM study_groups").fetchone()["c"] == 0:
        u_rows = {r["email"]: r["id"] for r in conn.execute("SELECT id, email FROM users").fetchall()}
        v_id = u_rows.get("vignesh@skillswap.app")
        p_id = u_rows.get("priya@skillswap.app")
        r_id = u_rows.get("rohan@skillswap.app")
        s_id = u_rows.get("sanjay@skillswap.app")
        if v_id and p_id:
            cur = conn.execute(
                "INSERT INTO study_groups (name, description, skill_tag, created_by, avatar_color) VALUES (?, ?, ?, ?, ?)",
                ("Python Learners Club", "Daily Python practice, mini-projects, and Q&A for beginners and mentors.", "Python Programming", v_id, "#6D28D9"),
            )
            g1 = cur.lastrowid
            members_g1 = [(g1, v_id, "admin"), (g1, p_id, "member")]
            if r_id:
                members_g1.append((g1, r_id, "member"))
            if s_id:
                members_g1.append((g1, s_id, "member"))
            conn.executemany("INSERT OR IGNORE INTO study_group_members (group_id, user_id, role) VALUES (?, ?, ?)", members_g1)
            conn.execute(
                "INSERT INTO study_group_messages (group_id, sender_id, content, msg_type) VALUES (?, ?, ?, 'text')",
                (g1, v_id, "Welcome to Python Learners Club! Drop your questions or share a mini-project here."),
            )
            if p_id:
                conn.execute(
                    "INSERT INTO study_group_messages (group_id, sender_id, content, msg_type) VALUES (?, ?, ?, 'text')",
                    (g1, p_id, "Happy to be here! Would love a quick walkthrough on functions & lists this week."),
                )

            cur2 = conn.execute(
                "INSERT INTO study_groups (name, description, skill_tag, created_by, avatar_color) VALUES (?, ?, ?, ?, ?)",
                ("UI/UX Design Circle", "Share Figma mockups, get peer critiques, and learn mobile app design together.", "UI/UX Design", p_id, "#9333EA"),
            )
            g2 = cur2.lastrowid
            conn.executemany(
                "INSERT OR IGNORE INTO study_group_members (group_id, user_id, role) VALUES (?, ?, ?)",
                [(g2, p_id, "admin"), (g2, v_id, "member")],
            )
            conn.execute(
                "INSERT INTO study_group_messages (group_id, sender_id, content, msg_type) VALUES (?, ?, ?, 'text')",
                (g2, p_id, "Welcome to UI/UX Design Circle! Post your Figma links anytime for friendly feedback."),
            )

    # Seed sample 24h status updates if empty
    if conn.execute("SELECT COUNT(*) AS c FROM statuses").fetchone()["c"] == 0:
        u_rows = {r["email"]: r["id"] for r in conn.execute("SELECT id, email FROM users").fetchall()}
        exp = (datetime.utcnow() + timedelta(hours=24)).isoformat()
        if "priya@skillswap.app" in u_rows:
            conn.execute(
                "INSERT INTO statuses (user_id, status_type, content, bg_color, visibility, expires_at) VALUES (?, 'text', ?, ?, 'all', ?)",
                (u_rows["priya@skillswap.app"], "Hosting a Figma Auto-Layout critique today at 5 PM! Join me 🎨", "#7C3AED", exp),
            )
        if "vignesh@skillswap.app" in u_rows:
            conn.execute(
                "INSERT INTO statuses (user_id, status_type, content, bg_color, visibility, expires_at) VALUES (?, 'text', ?, ?, 'all', ?)",
                (u_rows["vignesh@skillswap.app"], "Open for Python & Flask API swaps this week! DM anytime 🐍🚀", "#0D9488", exp),
            )

    conn.commit()


def init_db(seed=True):
    conn = get_db()
    conn.executescript(SCHEMA_SQL)
    conn.commit()
    if seed:
        cur = conn.execute("SELECT COUNT(*) AS c FROM users")
        if cur.fetchone()["c"] == 0:
            seed_data(conn)
    _migrate_schema(conn)
    conn.close()


def seed_data(conn):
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

    demo_pw = generate_password_hash("demo123")
    users_seed = [
        (
            "Vignesh Kumar", "vignesh@skillswap.app", demo_pw, "Student",
            "PSG College of Technology", "Computer Science", "3rd Year", "Coimbatore",
            "CS student passionate about Python, SQL, and building practical apps. Excited to learn clean UI/UX & Figma design!",
            "Full-Stack Developer", "Weekdays Evening,Weekends Morning", "Both", "#4F46E5", 1, 230
        ),
        (
            "Priya Darshini", "priya@skillswap.app", demo_pw, "Student",
            "PSG College of Technology", "Visual Communication", "3rd Year", "Coimbatore",
            "UI/UX & Figma enthusiast who loves crafting minimal mobile interfaces. Looking to learn Python and data fundamentals.",
            "Product Designer", "Weekdays Evening,Weekends Morning", "Both", "#EC4899", 1, 260
        ),
        (
            "Karthik Raja", "karthik@skillswap.app", demo_pw, "Student",
            "Anna University", "Information Technology", "4th Year", "Chennai",
            "Android developer using Kotlin & Jetpack Compose. Want to improve public speaking and system-level ML skills.",
            "Android Engineer", "Weekends Afternoon,Weekdays Night", "Online", "#0EA5E9", 1, 310
        ),
        (
            "Ananya Sharma", "ananya@skillswap.app", demo_pw, "Student",
            "Christ University", "Commerce", "2nd Year", "Bengaluru",
            "Finance & Excel geek who can simplify accounting and dashboards. Hoping to pick up SQL and Power BI.",
            "Business Analyst", "Weekdays Evening,Weekends Evening", "Online", "#10B981", 1, 180
        ),
        (
            "Rohan Mehta", "rohan@skillswap.app", demo_pw, "Working Professional",
            "Independent Learner", "Data Engineering", "Alumni", "Hyderabad",
            "Working data analyst happy to mentor SQL, Power BI, and Machine Learning in exchange for Video Editing & Photoshop.",
            "ML Engineer", "Weekends Morning,Weekends Afternoon", "Online", "#F59E0B", 1, 420
        ),
        (
            "Meera Nair", "meera@skillswap.app", demo_pw, "Student",
            "Loyola College", "Media Studies", "2nd Year", "Chennai",
            "Short-film editor & photographer. Teaching Premiere/CapCut and Photoshop; eager to learn Canva & Digital Marketing.",
            "Creative Director", "Weekdays Evening,Weekends Morning", "Both", "#8B5CF6", 1, 195
        ),
        (
            "Arvind Subramanian", "arvind@skillswap.app", demo_pw, "Student",
            "SRM Institute", "Computer Science", "4th Year", "Chennai",
            "Java, C++ & DSA mentor preparing for placements. Looking to trade coding prep for UI/UX and resume reviews.",
            "Software Engineer", "Weekdays Night,Weekends Evening", "Online", "#14B8A6", 1, 290
        ),
        (
            "Divya Krishnan", "divya@skillswap.app", demo_pw, "Student",
            "Stella Maris College", "English Literature", "3rd Year", "Chennai",
            "Content writer and debate club captain. I love helping peers with Spoken English, writing, and interviews.",
            "Content Strategist", "Weekdays Evening,Weekends Afternoon", "Both", "#F43F5E", 1, 215
        ),
        (
            "Sanjay Patel", "sanjay@skillswap.app", demo_pw, "Learner",
            "Open Community", "Web Development", "Self-Taught", "Ahmedabad",
            "Frontend builder teaching React.js & JavaScript. Would love to learn Flask APIs, Python, and Guitar basics!",
            "Full-Stack Developer", "Weekdays Evening,Weekends Morning", "Online", "#6366F1", 0, 140
        ),
        (
            "Neha Verma", "neha@skillswap.app", demo_pw, "Student",
            "IIT Madras BS", "Data Science", "2nd Year", "Pune",
            "Data science enthusiast exploring Pandas & Machine Learning. Looking to exchange ML basics for Figma & Photoshop.",
            "Data Scientist", "Weekends Morning,Weekdays Night", "Online", "#06B6D4", 1, 175
        ),
    ]
    conn.executemany(
        """
        INSERT INTO users
        (name, email, password_hash, role_type, college, department, year_of_study, city, bio,
         career_goal, availability, preferred_mode, avatar_color, is_verified, points)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        users_seed,
    )
    user_map = {
        row["email"]: row["id"]
        for row in conn.execute("SELECT id, email FROM users").fetchall()
    }

    user_skills_seed = [
        # Vignesh
        ("vignesh@skillswap.app", "Python Programming", "teach", "Advanced", "Core Python, scripts, OOP, mini-projects"),
        ("vignesh@skillswap.app", "SQL & Databases", "teach", "Intermediate", "Joins, indexing, schema design"),
        ("vignesh@skillswap.app", "Power BI", "teach", "Intermediate", "Interactive KPI dashboards"),
        ("vignesh@skillswap.app", "Flask & REST APIs", "teach", "Intermediate", "Building clean JSON APIs"),
        ("vignesh@skillswap.app", "UI/UX Design", "learn", "Beginner", "Want to design cleaner mobile apps"),
        ("vignesh@skillswap.app", "Figma", "learn", "Beginner", "Wireframes and component libraries"),
        ("vignesh@skillswap.app", "React.js", "learn", "Beginner", "Modern frontend skills"),
        # Priya
        ("priya@skillswap.app", "UI/UX Design", "teach", "Advanced", "Research, wireframing, usability testing"),
        ("priya@skillswap.app", "Figma", "teach", "Advanced", "Auto-layout, prototyping, design systems"),
        ("priya@skillswap.app", "Adobe Photoshop", "teach", "Intermediate", "Posters, photo retouching"),
        ("priya@skillswap.app", "Canva Design", "teach", "Advanced", "Pitch decks & social graphics"),
        ("priya@skillswap.app", "Python Programming", "learn", "Beginner", "Want to automate tasks and learn coding"),
        ("priya@skillswap.app", "Data Analysis (Pandas)", "learn", "Beginner", "For UX research metrics"),
        # Karthik
        ("karthik@skillswap.app", "Kotlin & Android", "teach", "Advanced", "Jetpack Compose, Retrofit, MVVM"),
        ("karthik@skillswap.app", "Java Programming", "teach", "Advanced", "Core Java & OOP"),
        ("karthik@skillswap.app", "Public Speaking", "learn", "Beginner", "Tech talks and interviews"),
        ("karthik@skillswap.app", "Machine Learning", "learn", "Beginner", "On-device ML apps"),
        # Ananya
        ("ananya@skillswap.app", "Excel & Spreadsheets", "teach", "Advanced", "XLOOKUP, Pivot tables, macros"),
        ("ananya@skillswap.app", "Accounting & Finance", "teach", "Intermediate", "Basics, GST, financial statements"),
        ("ananya@skillswap.app", "SQL & Databases", "learn", "Beginner", "Querying analytics datasets"),
        ("ananya@skillswap.app", "Power BI", "learn", "Beginner", "Visualizing financial KPIs"),
        # Rohan
        ("rohan@skillswap.app", "Machine Learning", "teach", "Advanced", "Scikit-learn, regression, NLP"),
        ("rohan@skillswap.app", "Data Analysis (Pandas)", "teach", "Advanced", "EDA, visualization, pipelines"),
        ("rohan@skillswap.app", "SQL & Databases", "teach", "Advanced", "Window functions & optimization"),
        ("rohan@skillswap.app", "Video Editing", "learn", "Beginner", "YouTube tutorials & reels"),
        ("rohan@skillswap.app", "Adobe Photoshop", "learn", "Beginner", "Thumbnails & banners"),
        # Meera
        ("meera@skillswap.app", "Video Editing", "teach", "Advanced", "CapCut, DaVinci Resolve, transitions"),
        ("meera@skillswap.app", "Photography", "teach", "Advanced", "Composition, lighting, Lightroom"),
        ("meera@skillswap.app", "Adobe Photoshop", "teach", "Intermediate", "Color grading & cutouts"),
        ("meera@skillswap.app", "Digital Marketing", "learn", "Beginner", "Growing creator channels"),
        ("meera@skillswap.app", "Machine Learning", "learn", "Beginner", "Curious about creative AI tools"),
        # Arvind
        ("arvind@skillswap.app", "Java Programming", "teach", "Advanced", "OOP, collections, Spring basics"),
        ("arvind@skillswap.app", "C++ & DSA", "teach", "Advanced", "Trees, graphs, DP for placements"),
        ("arvind@skillswap.app", "Resume & Interview Prep", "learn", "Intermediate", "Behavioral rounds & storytelling"),
        ("arvind@skillswap.app", "UI/UX Design", "learn", "Beginner", "Improving portfolio projects"),
        # Divya
        ("divya@skillswap.app", "Spoken English", "teach", "Advanced", "Fluency, vocabulary, confidence"),
        ("divya@skillswap.app", "Content Writing", "teach", "Advanced", "Blogs, UX copy, storytelling"),
        ("divya@skillswap.app", "Public Speaking", "teach", "Advanced", "Debates & stage confidence"),
        ("divya@skillswap.app", "Resume & Interview Prep", "teach", "Intermediate", "ATS-friendly resumes"),
        ("divya@skillswap.app", "Digital Marketing", "learn", "Beginner", "SEO & social growth"),
        ("divya@skillswap.app", "Canva Design", "learn", "Beginner", "Visual posts for blogs"),
        # Sanjay
        ("sanjay@skillswap.app", "React.js", "teach", "Intermediate", "Hooks, components, routing"),
        ("sanjay@skillswap.app", "JavaScript", "teach", "Advanced", "ES6+, async/await, DOM"),
        ("sanjay@skillswap.app", "Python Programming", "learn", "Beginner", "Backend transition"),
        ("sanjay@skillswap.app", "Flask & REST APIs", "learn", "Beginner", "Full-stack projects"),
        ("sanjay@skillswap.app", "Guitar Basics", "learn", "Beginner", "Weekend hobby"),
        # Neha
        ("neha@skillswap.app", "Data Analysis (Pandas)", "teach", "Intermediate", "Cleaning & charting"),
        ("neha@skillswap.app", "Machine Learning", "teach", "Intermediate", "Supervised learning basics"),
        ("neha@skillswap.app", "Figma", "learn", "Beginner", "Dashboard layouts"),
        ("neha@skillswap.app", "Adobe Photoshop", "learn", "Beginner", "Presentation graphics"),
    ]
    conn.executemany(
        """
        INSERT OR IGNORE INTO user_skills (user_id, skill_id, skill_type, proficiency, description)
        VALUES (?, ?, ?, ?, ?)
        """,
        [(user_map[e], skill_map[s], t, p, d) for e, s, t, p, d in user_skills_seed],
    )

    v_id = user_map["vignesh@skillswap.app"]
    p_id = user_map["priya@skillswap.app"]
    a_id = user_map["ananya@skillswap.app"]
    s_id = user_map["sanjay@skillswap.app"]
    d_id = user_map["divya@skillswap.app"]
    r_id = user_map["rohan@skillswap.app"]

    # Seed exchange requests
    conn.execute(
        """
        INSERT INTO exchange_requests (sender_id, receiver_id, teach_skill_id, learn_skill_id, message, match_score, status)
        VALUES (?, ?, ?, ?, ?, ?, 'accepted')
        """,
        (v_id, p_id, skill_map["Python Programming"], skill_map["UI/UX Design"],
         "Hi Priya! I can teach you Python from basics to automation. Would love to learn UI/UX & Figma from you!", 94.0),
    )
    req_vp = conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]

    conn.execute(
        """
        INSERT INTO exchange_requests (sender_id, receiver_id, teach_skill_id, learn_skill_id, message, match_score, status)
        VALUES (?, ?, ?, ?, ?, ?, 'pending')
        """,
        (s_id, v_id, skill_map["React.js"], skill_map["Flask & REST APIs"],
         "Hey Vignesh! I build React frontends and saw you teach Flask APIs. Want to swap?", 86.0),
    )
    conn.execute(
        """
        INSERT INTO exchange_requests (sender_id, receiver_id, teach_skill_id, learn_skill_id, message, match_score, status)
        VALUES (?, ?, ?, ?, ?, ?, 'pending')
        """,
        (a_id, v_id, skill_map["Excel & Spreadsheets"], skill_map["Power BI"],
         "Hi! I'd love to learn Power BI dashboards and can share advanced Excel techniques.", 79.0),
    )

    # Seed chat messages for Vignesh <-> Priya
    msgs = [
        (req_vp, v_id, p_id, "Hey Priya! Thanks for accepting the swap request. Ready to start this week?", "text"),
        (req_vp, p_id, v_id, "Hi Vignesh! Yes, super excited! Let's start with Python variables & loops on Tuesday evening.", "text"),
        (req_vp, v_id, p_id, "Awesome. I'll prep a short practice notebook. Could we do Figma auto-layout on Thursday?", "text"),
        (req_vp, p_id, v_id, "Sounds great! I'll share my starter wireframe kit before the session.", "text"),
    ]
    conn.executemany(
        "INSERT INTO messages (request_id, sender_id, receiver_id, content, msg_type) VALUES (?, ?, ?, ?, ?)",
        msgs,
    )

    # Seed sessions
    today = datetime.now()
    future_1 = (today + timedelta(days=2)).strftime("%Y-%m-%d")
    future_2 = (today + timedelta(days=4)).strftime("%Y-%m-%d")
    past_1 = (today - timedelta(days=5)).strftime("%Y-%m-%d")
    past_2 = (today - timedelta(days=10)).strftime("%Y-%m-%d")

    sessions_seed = [
        (req_vp, v_id, p_id, skill_map["Python Programming"], "Python Basics & Loops", past_2, "18:00", 60, "Offline", "Main Library Room 204", "Covered syntax, lists, loops", "completed", 1),
        (req_vp, p_id, v_id, skill_map["UI/UX Design"], "Wireframing & User Flows", past_1, "17:30", 60, "Offline", "Design Lab Studio B", "Created low-fidelity app screens", "completed", 1),
        (req_vp, v_id, p_id, skill_map["Python Programming"], "Functions & File Handling", future_1, "18:00", 60, "Online", "https://meet.jit.si/skillswap-vp-01", "Build a mini CSV script together", "scheduled", 0),
        (req_vp, p_id, v_id, skill_map["Figma"], "Figma Auto-Layout & Components", future_2, "17:00", 60, "Online", "https://meet.jit.si/skillswap-vp-02", "Build reusable card components", "scheduled", 0),
    ]
    conn.executemany(
        """
        INSERT INTO sessions
        (request_id, teacher_id, learner_id, skill_id, title, session_date, session_time,
         duration_minutes, mode, location_or_link, notes, status, points_awarded)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        sessions_seed,
    )

    # Seed progress topics for Vignesh
    progress_seed = [
        (v_id, skill_map["UI/UX Design"], "Design Thinking & User Research", 100, 1, 1),
        (v_id, skill_map["UI/UX Design"], "Wireframing & Information Architecture", 75, 0, 0),
        (v_id, skill_map["UI/UX Design"], "Visual Hierarchy & Typography", 35, 0, 0),
        (v_id, skill_map["Figma"], "Frames, Grids & Constraints", 60, 0, 0),
        (v_id, skill_map["Figma"], "Auto-Layout & Interactive Prototypes", 25, 0, 0),
        (p_id, skill_map["Python Programming"], "Python Basics & Variables", 100, 1, 1),
        (p_id, skill_map["Python Programming"], "Functions & Modules", 70, 0, 0),
        (p_id, skill_map["Python Programming"], "Intro to Pandas & Data", 30, 0, 0),
    ]
    conn.executemany(
        """
        INSERT INTO progress_topics (user_id, skill_id, topic_name, percent, is_completed, reward_claimed)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        progress_seed,
    )

    # Seed reviews
    reviews_seed = [
        (1, p_id, v_id, 5, 5, 5, "Vignesh explained Python loops with real examples. Super patient and clear!"),
        (2, v_id, p_id, 5, 4, 5, "Loved Priya's wireframing walkthrough. Immediately improved my project layouts."),
        (None, d_id, r_id, 5, 5, 5, "Rohan broke down SQL window functions effortlessly."),
        (None, a_id, p_id, 5, 5, 5, "Priya gave super practical Figma tips in one hour."),
    ]
    conn.executemany(
        """
        INSERT INTO reviews
        (session_id, reviewer_id, reviewee_id, teaching_rating, communication_rating, overall_rating, comment)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        reviews_seed,
    )

    # Seed point transactions
    tx_seed = [
        (v_id, 50, "Completed teaching session: Python Basics & Loops", "session"),
        (v_id, 50, "Completed learning session: Wireframing & User Flows", "session"),
        (v_id, 20, "Received 5-star feedback from Priya", "review"),
        (v_id, 30, "Completed goal: Design Thinking & User Research", "goal"),
        (v_id, 80, "Early community contributor bonus", "bonus"),
        (p_id, 50, "Completed teaching session: Wireframing & User Flows", "session"),
        (p_id, 50, "Completed learning session: Python Basics & Loops", "session"),
        (p_id, 20, "Received 5-star feedback from Vignesh", "review"),
        (p_id, 30, "Completed goal: Python Basics & Variables", "goal"),
        (p_id, 110, "Community design mentor bonus", "bonus"),
    ]
    conn.executemany(
        "INSERT INTO point_transactions (user_id, points, reason, category) VALUES (?, ?, ?, ?)",
        tx_seed,
    )

    # Seed badges earned
    badge_map = {
        row["code"]: row["id"]
        for row in conn.execute("SELECT id, code FROM badges").fetchall()
    }
    user_badges_seed = [
        (v_id, badge_map["first_swap"]),
        (v_id, badge_map["rising_mentor"]),
        (v_id, badge_map["five_star"]),
        (v_id, badge_map["polyglot"]),
        (p_id, badge_map["first_swap"]),
        (p_id, badge_map["rising_mentor"]),
        (p_id, badge_map["five_star"]),
        (p_id, badge_map["polyglot"]),
        (r_id, badge_map["community_pillar"]),
        (r_id, badge_map["top_teacher"]),
    ]
    conn.executemany(
        "INSERT OR IGNORE INTO user_badges (user_id, badge_id) VALUES (?, ?)",
        user_badges_seed,
    )

    # Seed certificate
    conn.execute(
        """
        INSERT OR IGNORE INTO certificates (certificate_code, user_id, skill_id, sessions_completed, issued_by_peer)
        VALUES (?, ?, ?, ?, ?)
        """,
        ("SS-2026-PY-1001", v_id, skill_map["Python Programming"], 1, "Priya Darshini"),
    )
    conn.execute(
        """
        INSERT OR IGNORE INTO certificates (certificate_code, user_id, skill_id, sessions_completed, issued_by_peer)
        VALUES (?, ?, ?, ?, ?)
        """,
        ("SS-2026-UX-1002", p_id, skill_map["UI/UX Design"], 1, "Vignesh Kumar"),
    )
    conn.commit()
