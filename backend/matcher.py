"""
AI-Based Smart Skill Matching Engine for SkillSwap.

Uses TF-IDF vectorization + cosine similarity (scikit-learn when installed,
with an equivalent pure-Python fallback) combined with a curated skill
taxonomy, mutual teach/learn complementarity, availability overlap,
career-goal similarity, trust/rating score, and optional location context.
"""
import math
import re
from collections import Counter

try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    SKLEARN_AVAILABLE = True
except Exception:
    SKLEARN_AVAILABLE = False


# Semantic clusters so related skills still earn strong partial similarity
SKILL_CLUSTERS = {
    "python": {"python programming", "flask & rest apis", "machine learning", "data analysis (pandas)", "automation", "scripting"},
    "web_frontend": {"javascript", "react.js", "ui/ux design", "figma", "html", "css"},
    "mobile": {"kotlin & android", "java programming", "ui/ux design", "figma"},
    "data": {"sql & databases", "power bi", "excel & spreadsheets", "data analysis (pandas)", "machine learning", "accounting & finance"},
    "design": {"ui/ux design", "figma", "adobe photoshop", "canva design", "photography", "video editing"},
    "communication": {"public speaking", "content writing", "spoken english", "resume & interview prep", "digital marketing"},
    "backend": {"python programming", "flask & rest apis", "java programming", "sql & databases", "c++ & dsa"},
}

# Career-goal blueprints for AI Skill Gap Analysis
CAREER_BLUEPRINTS = {
    "Full-Stack Developer": [
        "Python Programming", "JavaScript", "React.js", "Flask & REST APIs", "SQL & Databases", "UI/UX Design"
    ],
    "Data Scientist": [
        "Python Programming", "SQL & Databases", "Data Analysis (Pandas)", "Machine Learning", "Power BI", "Excel & Spreadsheets"
    ],
    "UI/UX Designer": [
        "UI/UX Design", "Figma", "Adobe Photoshop", "Canva Design", "Content Writing", "Public Speaking"
    ],
    "Product Designer": [
        "UI/UX Design", "Figma", "Canva Design", "Data Analysis (Pandas)", "Content Writing", "Public Speaking"
    ],
    "Android Engineer": [
        "Kotlin & Android", "Java Programming", "UI/UX Design", "Figma", "Flask & REST APIs", "SQL & Databases"
    ],
    "Business Analyst": [
        "Excel & Spreadsheets", "SQL & Databases", "Power BI", "Data Analysis (Pandas)", "Accounting & Finance", "Public Speaking"
    ],
    "Software Engineer": [
        "C++ & DSA", "Java Programming", "Python Programming", "SQL & Databases", "Resume & Interview Prep"
    ],
    "Creative Director": [
        "Video Editing", "Photography", "Adobe Photoshop", "Canva Design", "Digital Marketing", "Content Writing"
    ],
    "ML Engineer": [
        "Python Programming", "Machine Learning", "Data Analysis (Pandas)", "SQL & Databases", "Flask & REST APIs", "C++ & DSA"
    ],
    "Digital Marketer": [
        "Digital Marketing", "Content Writing", "Canva Design", "Video Editing", "Data Analysis (Pandas)", "Public Speaking"
    ],
}


def _tokenize(text):
    if not text:
        return []
    return re.findall(r"[a-z0-9\+#]+", text.lower())


def _pure_python_cosine(text_a, text_b):
    """Lightweight TF-cosine fallback if scikit-learn is unavailable."""
    tokens_a = _tokenize(text_a)
    tokens_b = _tokenize(text_b)
    if not tokens_a or not tokens_b:
        return 0.0
    ca, cb = Counter(tokens_a), Counter(tokens_b)
    common = set(ca.keys()) & set(cb.keys())
    if not common:
        return 0.0
    dot = sum(ca[k] * cb[k] for k in common)
    mag_a = math.sqrt(sum(v * v for v in ca.values()))
    mag_b = math.sqrt(sum(v * v for v in cb.values()))
    if mag_a == 0 or mag_b == 0:
        return 0.0
    return dot / (mag_a * mag_b)


def text_similarity(text_a, text_b):
    """Compute TF-IDF cosine similarity between two free-text skill/profile descriptions."""
    a = (text_a or "").strip()
    b = (text_b or "").strip()
    if not a or not b:
        return 0.0
    if SKLEARN_AVAILABLE:
        try:
            vec = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
            mat = vec.fit_transform([a, b])
            score = float(cosine_similarity(mat[0:1], mat[1:2])[0][0])
            return max(0.0, min(1.0, score))
        except Exception:
            pass
    return _pure_python_cosine(a, b)


def _skill_set_alignment(teach_skills, learn_skills):
    """
    Measures how well `teach_skills` satisfies `learn_skills`.
    Returns (score_0_to_1, exact_matches_list, related_matches_list).
    """
    if not teach_skills or not learn_skills:
        return 0.0, [], []

    teach_names = {s["name"].lower(): s for s in teach_skills}
    learn_names = {s["name"].lower(): s for s in learn_skills}

    exact = []
    for lname, lobj in learn_names.items():
        if lname in teach_names:
            exact.append(lobj["name"])

    # Cluster / semantic partial matches
    related = []
    for lname, lobj in learn_names.items():
        if lobj["name"] in exact:
            continue
        for _, members in SKILL_CLUSTERS.items():
            if lname in members:
                for tname in teach_names:
                    if tname in members and tname != lname:
                        related.append(f"{teach_names[tname]['name']} ~ {lobj['name']}")
                        break
                if related and related[-1].endswith(lobj["name"]):
                    break

    # TF-IDF similarity over skill names + tags + category
    teach_corpus = " ".join(
        f"{s['name']} {s.get('category', '')} {s.get('tags', '')} {s.get('description', '')}"
        for s in teach_skills
    )
    learn_corpus = " ".join(
        f"{s['name']} {s.get('category', '')} {s.get('tags', '')} {s.get('description', '')}"
        for s in learn_skills
    )
    tfidf_sim = text_similarity(teach_corpus, learn_corpus)

    # Combine exact hit ratio, related ratio, and TF-IDF semantic score
    denom = max(1, len(learn_skills))
    exact_ratio = min(1.0, len(exact) / denom)
    # Strong credit even for 1 clear mutual skill match
    exact_boost = min(1.0, len(exact) * 0.65)
    related_boost = min(0.45, len(related) * 0.22)

    score = min(1.0, 0.55 * max(exact_ratio, exact_boost) + 0.25 * tfidf_sim + 0.20 * related_boost)
    return score, exact, related[:3]


def _availability_overlap(avail_a, avail_b, mode_a, mode_b):
    set_a = {x.strip().lower() for x in (avail_a or "").split(",") if x.strip()}
    set_b = {x.strip().lower() for x in (avail_b or "").split(",") if x.strip()}
    if not set_a or not set_b:
        slot_score = 0.5
    else:
        overlap = len(set_a & set_b)
        slot_score = min(1.0, overlap / max(1, min(len(set_a), len(set_b))))

    ma = (mode_a or "Both").lower()
    mb = (mode_b or "Both").lower()
    if ma == "both" or mb == "both" or ma == mb:
        mode_score = 1.0
    else:
        mode_score = 0.25

    return 0.65 * slot_score + 0.35 * mode_score


def compute_match_score(user_a, user_b):
    """
    Calculate AI-driven compatibility score between `user_a` (viewer) and `user_b` (candidate).
    Each user dict expects: bio, career_goal, availability, preferred_mode, college, city,
    avg_rating, completed_sessions, teach_skills[], learn_skills[].
    """
    a_to_b_score, a_teaches_b, a_rel = _skill_set_alignment(
        user_a.get("teach_skills", []), user_b.get("learn_skills", [])
    )
    b_to_a_score, b_teaches_a, b_rel = _skill_set_alignment(
        user_b.get("teach_skills", []), user_a.get("learn_skills", [])
    )

    is_mutual_exact = bool(a_teaches_b and b_teaches_a)
    if is_mutual_exact:
        # Mutual exact swaps get a strong harmonic-mean boost
        mutual_score = min(1.0, 0.5 * (a_to_b_score + b_to_a_score) + 0.25)
    elif a_teaches_b or b_teaches_a:
        mutual_score = 0.55 * max(a_to_b_score, b_to_a_score) + 0.35 * min(a_to_b_score, b_to_a_score)
    else:
        mutual_score = 0.5 * (a_to_b_score + b_to_a_score)

    availability_score = _availability_overlap(
        user_a.get("availability"), user_b.get("availability"),
        user_a.get("preferred_mode"), user_b.get("preferred_mode"),
    )

    # Profile/goal NLP similarity
    profile_a = f"{user_a.get('career_goal', '')} {user_a.get('bio', '')} {user_a.get('department', '')}"
    profile_b = f"{user_b.get('career_goal', '')} {user_b.get('bio', '')} {user_b.get('department', '')}"
    goal_score = text_similarity(profile_a, profile_b)
    if user_a.get("career_goal") and user_a.get("career_goal").lower() == (user_b.get("career_goal") or "").lower():
        goal_score = max(goal_score, 0.85)

    # Trust score (rating + activity)
    avg_rating = float(user_b.get("avg_rating") or 4.0)
    completed = int(user_b.get("completed_sessions") or 0)
    trust_score = min(1.0, (avg_rating / 5.0) * 0.75 + min(1.0, completed / 5.0) * 0.25)

    # Context bonus (same college or same city facilitates offline sessions)
    context_score = 0.4
    if user_a.get("college") and user_b.get("college") and user_a["college"].lower() == user_b["college"].lower():
        if user_a["college"].lower() not in {"independent learner", "open community", ""}:
            context_score = 1.0
    elif user_a.get("city") and user_b.get("city") and user_a["city"].lower() == user_b["city"].lower():
        context_score = 0.8

    weighted = (
        0.50 * mutual_score
        + 0.18 * availability_score
        + 0.12 * goal_score
        + 0.12 * trust_score
        + 0.08 * context_score
    )
    final_pct = round(max(12.0, min(99.0, weighted * 100.0)), 1)

    reasons = []
    if is_mutual_exact:
        reasons.append(f"Mutual swap: You teach {', '.join(a_teaches_b[:2])} ↔ They teach {', '.join(b_teaches_a[:2])}")
    elif b_teaches_a:
        reasons.append(f"They can teach you {', '.join(b_teaches_a[:2])}")
    elif a_teaches_b:
        reasons.append(f"You can mentor them in {', '.join(a_teaches_b[:2])}")
    elif a_rel or b_rel:
        reasons.append("Strong related skill cluster match")
    if context_score >= 0.8:
        label = "Same campus" if context_score == 1.0 else "Same city"
        reasons.append(f"{label} — great for offline or online sessions")
    if availability_score >= 0.75:
        reasons.append("Great schedule & learning mode overlap")

    return {
        "score": final_pct,
        "is_mutual": is_mutual_exact,
        "engine": "scikit-learn TF-IDF + Cosine" if SKLEARN_AVAILABLE else "Pure-Python TF Cosine",
        "you_teach_them": a_teaches_b,
        "they_teach_you": b_teaches_a,
        "related_matches": list(dict.fromkeys(a_rel + b_rel))[:4],
        "breakdown": {
            "skill_fit": round(mutual_score * 100),
            "availability": round(availability_score * 100),
            "goal_alignment": round(goal_score * 100),
            "trust_rating": round(trust_score * 100),
            "context_fit": round(context_score * 100),
        },
        "reasons": reasons[:3],
    }


def analyze_skill_gap(user, all_skills, all_candidates):
    """
    Compare a user's current teach skills + career goal against role blueprints
    and return missing skills plus top mentors who can teach them.
    """
    goal = (user.get("career_goal") or "").strip()
    blueprint_name = goal if goal in CAREER_BLUEPRINTS else None

    if not blueprint_name:
        # Pick best matching career blueprint via TF-IDF
        best_score = -1.0
        profile_text = f"{goal} {user.get('department', '')} " + " ".join(
            s["name"] for s in user.get("teach_skills", []) + user.get("learn_skills", [])
        )
        for role, reqs in CAREER_BLUEPRINTS.items():
            sim = text_similarity(profile_text, f"{role} {' '.join(reqs)}")
            if sim > best_score:
                best_score = sim
                blueprint_name = role

    required = CAREER_BLUEPRINTS.get(blueprint_name, CAREER_BLUEPRINTS["Full-Stack Developer"])
    have_teach = {s["name"].lower() for s in user.get("teach_skills", [])}
    want_learn = {s["name"].lower() for s in user.get("learn_skills", [])}
    skill_lookup = {s["name"].lower(): s for s in all_skills}

    matched = [s for s in required if s.lower() in have_teach]
    in_progress = [s for s in required if s.lower() not in have_teach and s.lower() in want_learn]
    missing = [s for s in required if s.lower() not in have_teach and s.lower() not in want_learn]

    recommendations = []
    for skill_name in missing + in_progress:
        mentors = [
            {"id": c["id"], "name": c["name"], "avatar_color": c["avatar_color"], "avg_rating": c.get("avg_rating", 4.5)}
            for c in all_candidates
            if any(ts["name"].lower() == skill_name.lower() for ts in c.get("teach_skills", []))
        ][:3]
        sk = skill_lookup.get(skill_name.lower(), {})
        recommendations.append({
            "skill_id": sk.get("id"),
            "skill_name": skill_name,
            "category": sk.get("category", "General"),
            "status": "learning" if skill_name in in_progress else "missing",
            "mentors": mentors,
        })

    readiness = round((len(matched) / max(1, len(required))) * 100)
    return {
        "target_role": blueprint_name,
        "readiness_percent": readiness,
        "required_skills": required,
        "matched_skills": matched,
        "in_progress_skills": in_progress,
        "missing_skills": missing,
        "recommendations": recommendations,
    }


def recommend_skills_for_user(user, all_skills):
    """Recommend new skills to learn based on user's current interests & related clusters."""
    existing = {s["name"].lower() for s in user.get("teach_skills", []) + user.get("learn_skills", [])}
    profile_text = " ".join(
        [user.get("career_goal", ""), user.get("bio", ""), user.get("department", "")]
        + [s["name"] + " " + s.get("tags", "") for s in user.get("teach_skills", []) + user.get("learn_skills", [])]
    )
    scored = []
    for sk in all_skills:
        if sk["name"].lower() in existing:
            continue
        sk_text = f"{sk['name']} {sk['category']} {sk.get('tags', '')}"
        sim = text_similarity(profile_text, sk_text)
        # Cluster adjacency bonus
        bonus = 0.0
        for _, members in SKILL_CLUSTERS.items():
            if sk["name"].lower() in members and (existing & members):
                bonus = 0.25
                break
        total = min(0.99, sim + bonus)
        scored.append({
            "id": sk["id"],
            "name": sk["name"],
            "category": sk["category"],
            "relevance": round(max(18, total * 100)),
        })
    scored.sort(key=lambda x: x["relevance"], reverse=True)
    return scored[:6]
