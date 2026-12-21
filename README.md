# SkillSwap — Give One Skill, Learn Another

A full-stack **peer-to-peer skill exchange platform** built with:
- **Backend & REST API:** Python Flask + SQLite
- **AI Smart Matching Engine:** `scikit-learn` TF-IDF + Cosine Similarity (with pure-Python fallback) + mutual complementarity + availability + career-goal alignment + trust score + campus/city context
- **Web Application:** Responsive modern SPA served directly by Flask (all 10 modules, zero external CDN dependencies)
- **Android Application:** Native Kotlin + Jetpack Compose + Material 3 + Retrofit connected to the same Flask REST API

Open registration is enabled — students, mentors, working professionals, and self-learners from anywhere can join and swap skills without paying money.

---

## Project Structure

```text
e:\skill swap\
├── backend/
│   ├── app.py                  # Flask server, REST API (all 10 modules) + Web routes
│   ├── auth.py                 # Signed Bearer token & cookie auth (itsdangerous)
│   ├── database.py             # SQLite schema + automatic demo seed data (10 users, 26 skills)
│   ├── matcher.py              # AI Smart Matching, Skill Recommendations & Gap Analysis
│   ├── requirements.txt
│   ├── .env.example
│   ├── templates/index.html    # Web application layout
│   └── static/
│       ├── styles.css          # Modern responsive UI theme
│       └── app.js              # Full client logic for all 10 modules
├── android/                    # Android Studio Kotlin + Jetpack Compose project
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   ├── gradle/libs.versions.toml
│   └── app/
│       ├── build.gradle.kts
│       └── src/main/
│           ├── AndroidManifest.xml
│           ├── res/xml/network_security_config.xml
│           └── java/com/skillswap/app/
│               ├── MainActivity.kt
│               ├── data/model/Models.kt
│               ├── data/remote/SkillSwapApi.kt
│               ├── data/remote/ApiClient.kt
│               ├── data/local/TokenManager.kt
│               └── ui/
│                   ├── theme/Theme.kt
│                   └── screens/ (Auth, Home, Explore, Requests, Chat, SessionsProgress, RewardsProfile)
├── start_backend.bat           # Quick Windows launcher
└── README.md
```

---

## All 10 Implemented Modules

1. **Open Registration & Login:** Sign up as Student, Learner, Working Professional, or Mentor. Optional college/department/year fields; `.edu`/`.ac.in` emails receive verified status.
2. **Student Skill Profile:** Manage *What I Can Teach* (with proficiency level) and *What I Want to Learn*, add custom skills, availability slots, learning mode (`Online`/`Offline`/`Both`), bio, and career goal.
3. **AI Smart Skill Matching:** Explainable 0–100% compatibility score breakdown:
   - Mutual Skill Complementarity (50%)
   - Schedule & Mode Overlap (18%)
   - Career Goal Similarity (12%)
   - Trust & Peer Rating (12%)
   - Campus / City Context (8%)
   - Includes **Voice Search** (Web), **AI Skill Recommendations**, and **AI Skill Gap Analysis** against 10 career role blueprints.
4. **Skill Exchange Requests:** Send personalized swap requests specifying skills to trade; Incoming / Sent / Active tabs; Accept unlocks chat & session booking.
5. **Chat System:** Polling peer chat with text messages, session notification cards, and safe image/document file sharing.
6. **Learning Session Booking:** Schedule Online or Offline sessions with skill, date, time, duration, meeting link/campus location, and completion workflow.
7. **Skill Progress Tracking:** Per-skill topic progress sliders (`0–100%`) with automatic `+30 pts` reward upon completing a goal.
8. **Rating & Feedback:** 1–5 star ratings for Teaching Quality, Communication, and Overall Experience (4–5 stars award `+20 pts` to the peer and update AI trust scores).
9. **Skill Points, Badges & Leaderboard:** Points ledger (`+50` session, `+20` positive review, `+30` goal, `+100` teach 5 unique students), 7 unlockable badges, and global ranking leaderboard.
10. **Certificate Generation:** Generate printable/PDF-ready HTML participation certificates with unique verification IDs and peer details *(clearly marked as platform-issued participation certificates, not officially accredited qualifications)*.

---

## Demo Accounts (Password: `demo123`)

| Name | Email | Teaches | Wants to Learn |
| --- | --- | --- | --- |
| Vignesh Kumar | `vignesh@skillswap.app` | Python, SQL, Power BI, Flask | UI/UX Design, Figma, React.js |
| Priya Darshini | `priya@skillswap.app` | UI/UX, Figma, Photoshop, Canva | Python, Data Analysis (Pandas) |
| Rohan Mehta | `rohan@skillswap.app` | Machine Learning, Pandas, SQL | Video Editing, Photoshop |
| Sanjay Patel | `sanjay@skillswap.app` | React.js, JavaScript | Python, Flask, Guitar Basics |

*(Plus 6 more seeded peers for rich matching and leaderboard data!)*

---

## How to Run the Flask Backend & Web App

1. Install **Python 3.11+** (ensure *"Add Python to PATH"* is checked).
2. Open a terminal in `e:\skill swap\backend`:
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   copy .env.example .env
   python app.py
   ```
3. Open **http://localhost:5000** in your browser.
   - SQLite database (`backend/skillswap.db`) is auto-created and seeded on first launch.
   - Alternatively, double-click `start_backend.bat` once Python is installed.

---

## How to Run the Android App

1. Start the Flask backend first (`python app.py`).
2. Open **Android Studio** → **Open** → select `e:\skill swap\android`.
3. Let Gradle sync (it downloads Compose, Material 3, Navigation, Retrofit, and OkHttp dependencies automatically).
4. Run on an **Android Emulator** (`API 26+`):
   - Default API URL is `http://10.0.2.2:5000/` which automatically routes to your PC's `localhost:5000`.
5. Running on a **physical Android phone**:
   - Connect your phone and PC to the same Wi-Fi network.
   - Find your PC's IPv4 address using `ipconfig` (e.g., `192.168.1.5`).
   - On the app's Sign In screen, tap **Configure Backend Server URL** and enter `http://192.168.1.5:5000/`.
