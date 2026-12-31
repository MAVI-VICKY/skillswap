const state = {
  user: null,
  token: localStorage.getItem("skillswap_token") || null,
  view: "home",
  skills: [],
  categories: [],
  careerGoals: [],
  activeChatId: null,
  chatPollTimer: null,
  reqTab: "incoming",
  rewardsTab: "badges",
  matchFilters: { q: "", category: "", mode: "all", mutual_only: false },
};
window.state = state;

const AVAILABILITY_SLOTS = [
  "Weekdays Morning",
  "Weekdays Evening",
  "Weekdays Night",
  "Weekends Morning",
  "Weekends Afternoon",
  "Weekends Evening",
];

const BADGE_ICONS = {
  handshake: "🤝",
  star: "⭐",
  trophy: "🏆",
  target: "🎯",
  award: "🥇",
  layers: "🧩",
  crown: "👑",
};

// ---------- Helpers ----------

function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function initials(name) {
  if (!name) return "U";
  const parts = name.trim().split(/\s+/);
  return ((parts[0]?.[0] || "") + (parts[1]?.[0] || "")).toUpperCase() || name[0].toUpperCase();
}

function avatarHtml(name, color, avatarUrl, sizeCls = "") {
  const cls = `avatar ${sizeCls}`.trim();
  if (avatarUrl) {
    return `<div class="${cls}" style="background:${esc(color || "#6D28D9")};overflow:hidden"><img src="${esc(avatarUrl)}" alt="${esc(name)}" /></div>`;
  }
  return `<div class="${cls}" style="background:${esc(color || "#6D28D9")}">${esc(initials(name))}</div>`;
}

function toast(msg, type = "info") {
  const wrap = document.getElementById("toast-container");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = msg;
  wrap.appendChild(el);
  setTimeout(() => el.remove(), 3500);
}

async function api(path, opts = {}) {
  const headers = opts.headers ? { ...opts.headers } : {};
  if (state.token) headers["Authorization"] = `Bearer ${state.token}`;
  if (!(opts.body instanceof FormData) && opts.body && typeof opts.body === "object") {
    headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(opts.body);
  }
  const res = await fetch(path, { ...opts, headers, credentials: "include" });
  const data = await res.json().catch(() => ({}));
  if (res.status === 401 && !path.includes("/auth/login")) {
    handleLogout(true);
    throw new Error("Please sign in again.");
  }
  if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
  return data;
}

function openModal(title, bodyHtml) {
  document.getElementById("modal-title").textContent = title;
  document.getElementById("modal-body").innerHTML = bodyHtml;
  document.getElementById("modal-overlay").classList.remove("hidden");
}

function closeModal() {
  document.getElementById("modal-overlay").classList.add("hidden");
}

function closeModalOnBackdrop(e) {
  if (e.target.id === "modal-overlay") closeModal();
}

function scoreClass(score) {
  if (score >= 75) return "score-high";
  if (score >= 50) return "score-mid";
  return "score-low";
}

function starsHtml(rating) {
  const r = Math.round(Number(rating || 0));
  return "★".repeat(r) + "☆".repeat(Math.max(0, 5 - r));
}

// ---------- Boot & Auth ----------

async function boot() {
  await loadSkillsCatalog();
  try {
    // Check either localStorage token or HttpOnly session cookie
    const res = await fetch("/api/auth/me", {
      headers: state.token ? { Authorization: `Bearer ${state.token}` } : {},
      credentials: "include",
    });
    if (res.ok) {
      const data = await res.json();
      if (data?.user) {
        state.user = data.user;
        showApp();
        return;
      }
    }
  } catch {}
  state.token = null;
  state.user = null;
  localStorage.removeItem("skillswap_token");
  showAuth();
}

async function loadSkillsCatalog() {
  try {
    const data = await api("/api/skills");
    state.skills = data.skills || [];
    state.categories = data.categories || [];
    state.careerGoals = data.career_goals || [];
  } catch (e) {
    console.error("Failed to load skills:", e);
  }
}

async function loadDemoAccounts() {
  // Demo accounts removed for fresh production experience
  const grid = document.getElementById("demo-accounts-grid");
  if (grid) grid.innerHTML = "";
}

function setAuthFeedback(formType, msg, kind = "error") {
  const el = document.getElementById(formType === "login" ? "login-feedback" : "register-feedback");
  if (!el) return;
  if (!msg) {
    el.classList.add("hidden");
    el.textContent = "";
    return;
  }
  el.textContent = msg;
  el.className = `auth-feedback ${kind}`;
}

function togglePassword(inputId, btn) {
  const inp = document.getElementById(inputId);
  if (!inp) return;
  const showing = inp.type === "text";
  inp.type = showing ? "password" : "text";
  if (btn) {
    btn.textContent = showing ? "👁" : "🙈";
    btn.setAttribute("aria-label", showing ? "Show password" : "Hide password");
  }
}

function validatePasswordMatch() {
  const pwEl = document.getElementById("reg-password");
  const cfEl = document.getElementById("reg-confirm-password");
  const errEl = document.getElementById("reg-confirm-error");
  const btn = document.getElementById("register-submit-btn");
  if (!pwEl || !cfEl || !errEl || !btn) return true;

  const pw = pwEl.value || "";
  const cf = cfEl.value || "";

  if (!cf) {
    cfEl.classList.remove("input-error", "input-success");
    errEl.textContent = "";
    errEl.classList.add("hidden");
    btn.disabled = true;
    return false;
  }

  if (pw !== cf) {
    cfEl.classList.add("input-error");
    cfEl.classList.remove("input-success");
    errEl.textContent = "Passwords do not match";
    errEl.classList.remove("hidden");
    btn.disabled = true;
    return false;
  }

  if (!pw) {
    btn.disabled = true;
    return false;
  }

  cfEl.classList.remove("input-error");
  cfEl.classList.add("input-success");
  errEl.textContent = "";
  errEl.classList.add("hidden");
  btn.disabled = false;
  return true;
}

function switchAuthTab(tab, keepFeedback = false) {
  const isLogin = tab === "login";
  document.getElementById("tab-login").classList.toggle("active", isLogin);
  document.getElementById("tab-register").classList.toggle("active", !isLogin);
  document.getElementById("login-form").classList.toggle("hidden", !isLogin);
  document.getElementById("register-form").classList.toggle("hidden", isLogin);
  if (!keepFeedback) {
    setAuthFeedback("login", "");
    setAuthFeedback("register", "");
  }
}

function _isValidEmail(email) {
  return /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email);
}

async function handleLogin(e) {
  if (e && e.preventDefault) e.preventDefault();
  setAuthFeedback("login", "");
  const email = (document.getElementById("login-email").value || "").trim().toLowerCase();
  const password = document.getElementById("login-password").value || "";

  if (!email || !password) {
    setAuthFeedback("login", "Email address and password are required.", "error");
    return;
  }
  if (!_isValidEmail(email)) {
    setAuthFeedback("login", "Please enter a valid email address.", "error");
    return;
  }

  const btn = document.getElementById("login-submit-btn");
  if (btn) { btn.disabled = true; btn.innerHTML = `<span class="btn-spinner"></span> Signing in...`; }
  try {
    const res = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({ email, password }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const errMsg = data.error || "Invalid email or password.";
      setAuthFeedback("login", errMsg, "error");
      toast(errMsg, "error");
      return;
    }
    state.token = data.token;
    state.user = data.user;
    localStorage.setItem("skillswap_token", data.token);
    document.getElementById("login-password").value = "";
    toast(`Welcome back, ${data.user.name.split(" ")[0]}!`, "success");
    showApp();
  } catch {
    setAuthFeedback("login", "Network error. Please try again.", "error");
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = "Sign In"; }
  }
}

async function handleRegister(e) {
  e.preventDefault();
  setAuthFeedback("register", "");

  const name = (document.getElementById("reg-name").value || "").trim();
  const email = (document.getElementById("reg-email").value || "").trim().toLowerCase();
  const password = document.getElementById("reg-password").value || "";
  const confirmPassword = document.getElementById("reg-confirm-password").value || "";

  if (!name || !email || !password || !confirmPassword) {
    setAuthFeedback("register", "Please fill in Full Name, Email, Password, and Confirm Password.", "error");
    return;
  }
  if (name.length < 2) {
    setAuthFeedback("register", "Full Name must be at least 2 characters.", "error");
    return;
  }
  if (!_isValidEmail(email)) {
    setAuthFeedback("register", "Please enter a valid email address.", "error");
    return;
  }
  if (password.length < 6) {
    setAuthFeedback("register", "Password must be at least 6 characters.", "error");
    return;
  }
  if (password !== confirmPassword) {
    validatePasswordMatch();
    setAuthFeedback("register", "Passwords do not match", "error");
    return;
  }

  const btn = document.getElementById("register-submit-btn");
  if (btn) { btn.disabled = true; btn.innerHTML = `<span class="btn-spinner"></span> Creating account...`; }
  try {
    const res = await fetch("/api/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({
        name,
        email,
        password,
        confirm_password: confirmPassword,
        role_type: document.getElementById("reg-role").value,
        college: document.getElementById("reg-college").value.trim(),
        city: document.getElementById("reg-city").value.trim(),
        department: document.getElementById("reg-dept").value.trim(),
        career_goal: document.getElementById("reg-goal").value,
      }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const errMsg = data.error || "Registration failed. Please try again.";
      setAuthFeedback("register", errMsg, "error");
      toast(errMsg, "error");
      return;
    }

    // Clear form, redirect to Sign In tab with email prefilled (never auto-login)
    document.getElementById("register-form").reset();
    validatePasswordMatch();
    document.getElementById("login-email").value = email;
    document.getElementById("login-password").value = "";
    const okMsg = data.message || "Registration successful! Please sign in with your email and password.";
    switchAuthTab("login", true);
    setAuthFeedback("login", okMsg, "success");
    toast(okMsg, "success");
    document.getElementById("login-password").focus();
  } catch {
    setAuthFeedback("register", "Network error. Please try again.", "error");
  } finally {
    validatePasswordMatch();
    if (btn) btn.textContent = "Create Free Account";
  }
}

async function handleLogout(silent = false) {
  stopChatPolling();
  try {
    if (!silent) await fetch("/api/auth/logout", { method: "POST", credentials: "include" });
  } catch {}
  state.token = null;
  state.user = null;
  state.view = "home";
  localStorage.removeItem("skillswap_token");
  const pw = document.getElementById("login-password");
  if (pw) pw.value = "";
  showAuth();
  switchAuthTab("login");
  if (!silent) {
    setAuthFeedback("login", "You have been signed out.", "info");
    toast("Signed out successfully.", "info");
  }
}

function showAuth() {
  document.getElementById("auth-screen").classList.remove("hidden");
  document.getElementById("app-shell").classList.add("hidden");
}

function showApp() {
  if (!state.user) {
    showAuth();
    return;
  }
  document.getElementById("auth-screen").classList.add("hidden");
  document.getElementById("app-shell").classList.remove("hidden");
  updateShellUser();
  navigate(state.view || "home");
}

function updateShellUser() {
  if (!state.user) return;
  document.getElementById("topbar-points").textContent = state.user.points ?? 0;
  document.getElementById("sidebar-user").innerHTML = `
    ${avatarHtml(state.user.name, state.user.avatar_color, state.user.avatar_url, "sm")}
    <div>
      <strong>${esc(state.user.name)}</strong>
      <span>${esc(state.user.role_type)} • ${esc(state.user.city || "Global")}</span>
    </div>`;
}

function stopChatPolling() {
  if (state.chatPollTimer) {
    clearInterval(state.chatPollTimer);
    state.chatPollTimer = null;
  }
  cancelVoiceRecording(true);
}

const VIEW_META = {
  home: ["Dashboard", "Your skill exchange snapshot"],
  explore: ["AI Smart Matches", "Intelligent compatibility powered by TF-IDF & skill graphs"],
  requests: ["Exchange Requests", "Manage incoming, sent, and active swaps"],
  chat: ["Messages", "Discuss topics, share notes, and arrange sessions"],
  sessions: ["Learning Sessions", "Schedule online or offline peer mentoring sessions"],
  progress: ["Progress Tracker", "Track milestones and earn +30 pts per completed goal"],
  rewards: ["Rewards & Certificates", "Points, badges, leaderboard & participation certificates"],
  "my-skills": ["My Skills", "Manage the skills you teach and want to learn"],
  notifications: ["Notifications", "Live updates on requests, messages, sessions & badges"],
  profile: ["My Skill Profile", "Update what you can teach and what you want to learn"],
  settings: ["Settings", "Privacy, session mode, accessibility & account security"],
};

const TAB_ORDER = ["home", "explore", "requests", "chat", "profile"];
const tabScrollPositions = {};
let navSeq = 0;

async function navigate(view, opts = {}) {
  if (!state.user) {
    showAuth();
    switchAuthTab("login");
    return;
  }

  const prevView = state.view;
  const seq = ++navSeq;
  const isSame = prevView === view && !opts.force;
  const container = document.getElementById("view-container");
  const shell = document.getElementById("app-shell");

  // Save previous tab scroll position
  if (prevView && container && container.dataset.loaded === "1") {
    tabScrollPositions[prevView] = window.scrollY || 0;
  }

  // Determine directional slide animation with circular wrap (Profile -> Home = forward, Home -> Profile = backward)
  const prevIdx = TAB_ORDER.indexOf(prevView);
  const nextIdx = TAB_ORDER.indexOf(view);
  let dir = "forward";
  if (prevIdx !== -1 && nextIdx !== -1 && prevIdx !== nextIdx) {
    if (prevIdx === TAB_ORDER.length - 1 && nextIdx === 0) dir = "forward";
    else if (prevIdx === 0 && nextIdx === TAB_ORDER.length - 1) dir = "backward";
    else dir = nextIdx > prevIdx ? "forward" : "backward";
  }

  state.view = view;
  stopChatPolling();

  if (shell) shell.dataset.activeTab = view;
  document.querySelectorAll(".nav-item, .mnav-item").forEach((b) => {
    b.classList.toggle("active", b.dataset.view === view);
  });
  if (window.SkillSwapMotion?.updateMobileNavIndicator) {
    window.SkillSwapMotion.updateMobileNavIndicator(view);
  }

  const [title, sub] = VIEW_META[view] || ["SkillSwap", ""];
  const titleEl = document.getElementById("page-title");
  const subEl = document.getElementById("page-subtitle");
  titleEl.textContent = title;
  subEl.textContent = sub;
  if (window.SkillSwapMotion?.animateTopbarTitle) {
    window.SkillSwapMotion.animateTopbarTitle(titleEl, subEl);
  }

  // Launch simultaneous AnimatePresence-style outgoing ghost slide (zero white flash, non-blocking)
  if (!isSame && container && container.dataset.loaded === "1" && window.SkillSwapMotion?.launchCrossSlide) {
    window.SkillSwapMotion.launchCrossSlide(container, dir);
  }

  // Always show incoming view layer immediately with shimmer skeleton while fresh data loads
  container.classList.remove("tab-exit-left", "tab-exit-right", "tab-enter-left", "tab-enter-right", "view-slide-in-right", "view-slide-in-left");
  container.innerHTML = window.SkillSwapMotion ? window.SkillSwapMotion.skeleton(view) : `<div class="empty-state">Loading...</div>`;
  if (!isSame && window.SkillSwapMotion?.playTabEnter) {
    window.SkillSwapMotion.playTabEnter(container, dir);
  }

  try {
    if (view === "home") await renderHome(container);
    else if (view === "explore") await renderExplore(container);
    else if (view === "requests") await renderRequests(container);
    else if (view === "chat") await renderChat(container, opts.requestId);
    else if (view === "sessions") await renderSessions(container);
    else if (view === "progress") await renderProgress(container);
    else if (view === "rewards") await renderRewards(container);
    else if (view === "my-skills") await renderMySkills(container);
    else if (view === "notifications") await renderNotifications(container);
    else if (view === "profile") await renderProfile(container);
    else if (view === "settings") await renderSettings(container);
    if (seq !== navSeq) return;
    container.dataset.loaded = "1";
    if (window.SkillSwapMotion) {
      window.SkillSwapMotion.onViewRendered(container, view);
    }
    const targetY = prevView === view ? (window.scrollY || 0) : (tabScrollPositions[view] || 0);
    window.scrollTo({ top: targetY, behavior: "auto" });
  } catch (err) {
    if (seq !== navSeq) return;
    container.innerHTML = `<div class="card"><p style="color:var(--red)">${esc(err.message)}</p></div>`;
  }
}

function updateBadges(pendingReq = 0, unreadMsg = 0) {
  const p = Number(pendingReq || 0);
  const m = Number(unreadMsg || 0);
  const rb = document.getElementById("nav-req-badge");
  if (rb) { rb.textContent = p; rb.classList.toggle("hidden", !p); }
  const mb = document.getElementById("nav-msg-badge");
  if (mb) { mb.textContent = m; mb.classList.toggle("hidden", !m); }
  const mrb = document.getElementById("mnav-req-badge");
  if (mrb) { mrb.textContent = p; mrb.classList.toggle("hidden", !p); }
  const mmb = document.getElementById("mnav-msg-badge");
  if (mmb) { mmb.textContent = m; mmb.classList.toggle("hidden", !m); }
  if (typeof updateNotifBadges === "function") updateNotifBadges(p + m);
}

// ---------- VIEW: HOME DASHBOARD ----------

async function renderHome(container) {
  const data = await api("/api/dashboard");
  state.user = data.user;
  updateShellUser();
  updateBadges(data.stats.pending_requests, data.stats.unread_messages);

  const s = data.stats;
  container.innerHTML = `
    <div class="welcome-banner">
      <div>
        <h2>Hello, ${esc(state.user.name.split(" ")[0])}! 👋</h2>
        <p>${esc(state.user.teach_skills.length)} skills you teach • ${esc(state.user.learn_skills.length)} skills you're learning • Goal: <strong>${esc(state.user.career_goal || "Explore")}</strong></p>
      </div>
      <div class="banner-badge">🤖 ${esc(data.ai_engine)}</div>
    </div>

    <div class="grid-4" style="margin-bottom:18px">
      <div class="stat-card">
        <div class="stat-icon" style="background:var(--amber-soft)">⚡</div>
        <div><div class="stat-val">${s.points}</div><div class="stat-label">SkillSwap Points</div></div>
      </div>
      <div class="stat-card">
        <div class="stat-icon" style="background:var(--primary-soft)">🎓</div>
        <div><div class="stat-val">${s.completed_sessions}</div><div class="stat-label">Completed Sessions</div></div>
      </div>
      <div class="stat-card">
        <div class="stat-icon" style="background:var(--teal-soft)">⇄</div>
        <div><div class="stat-val">${s.pending_requests}</div><div class="stat-label">Pending Requests</div></div>
      </div>
      <div class="stat-card">
        <div class="stat-icon" style="background:var(--green-soft)">⭐</div>
        <div><div class="stat-val">${Number(s.avg_rating).toFixed(1)}</div><div class="stat-label">Peer Rating (${s.badges_unlocked} badges)</div></div>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-header">
          <h3>🔥 Top AI Skill Matches</h3>
          <button class="btn btn-ghost btn-sm" onclick="navigate('explore')">View All →</button>
        </div>
        <div class="stack">
          ${data.top_matches
            .map((item) => {
              const u = item.user;
              const m = item.match;
              return `
              <div class="between" style="padding:12px;border:1px solid var(--border);border-radius:12px;flex-wrap:nowrap">
                <div class="row" style="flex:1;min-width:0;flex-wrap:nowrap">
                  <div class="avatar" style="background:${esc(u.avatar_color)}">${esc(initials(u.name))}</div>
                  <div style="min-width:0">
                    <strong style="display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(u.name)}</strong>
                    <div class="small muted" style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(u.college || u.role_type)} • ${m.is_mutual ? "Mutual Swap ✨" : "Smart Match"}</div>
                  </div>
                </div>
                <div class="row" style="flex-shrink:0;flex-wrap:nowrap">
                  <span class="chip ${m.score >= 75 ? "chip-mutual" : "chip-teach"}">${m.score}% match</span>
                  <button class="btn btn-primary btn-sm" onclick="openMatchModal(${u.id})">Inspect</button>
                </div>
              </div>`;
            })
            .join("")}
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3>📅 Upcoming Sessions</h3>
          <button class="btn btn-ghost btn-sm" onclick="navigate('sessions')">Manage →</button>
        </div>
        ${
          data.upcoming_sessions.length
            ? `<div class="stack">${data.upcoming_sessions
                .map(
                  (sess) => `
              <div style="padding:12px;border:1px solid var(--border);border-radius:12px">
                <div class="between">
                  <strong>${esc(sess.title)}</strong>
                  <span class="chip ${sess.mode === "Online" ? "chip-learn" : "chip-teach"}">${esc(sess.mode)}</span>
                </div>
                <div class="small muted" style="margin-top:4px">
                  ${esc(sess.skill_name)} • ${esc(sess.session_date)} at ${esc(sess.session_time)} (${sess.duration_minutes}m)
                </div>
                <div class="small" style="margin-top:4px">Teacher: <strong>${esc(sess.teacher_name)}</strong> → Learner: <strong>${esc(sess.learner_name)}</strong></div>
              </div>`
                )
                .join("")}</div>`
            : `<div class="empty-state"><span class="emoji">📆</span>No upcoming sessions scheduled.<br/><button class="btn btn-outline btn-sm" style="margin-top:10px" onclick="navigate('sessions')">Schedule One</button></div>`
        }
      </div>
    </div>
  `;
}

// ---------- VIEW: EXPLORE & AI SMART MATCHES ----------

async function renderExplore(container) {
  container.innerHTML = `
    <div class="filter-bar">
      <div class="search-input-wrap">
        <input id="match-q" type="text" placeholder="Search skills, names, colleges, or goals..." value="${esc(state.matchFilters.q)}" onkeydown="if(event.key==='Enter')loadMatches()" />
      </div>
      <select id="match-category" onchange="loadMatches()">
        <option value="">All Categories</option>
        ${state.categories.map((c) => `<option value="${esc(c)}" ${state.matchFilters.category === c ? "selected" : ""}>${esc(c)}</option>`).join("")}
      </select>
      <select id="match-mode" onchange="loadMatches()">
        <option value="all">Any Mode</option>
        <option value="online" ${state.matchFilters.mode === "online" ? "selected" : ""}>Online</option>
        <option value="offline" ${state.matchFilters.mode === "offline" ? "selected" : ""}>Offline</option>
      </select>
      <label class="toggle-label">
        <input type="checkbox" id="match-mutual" ${state.matchFilters.mutual_only ? "checked" : ""} onchange="loadMatches()" /> Mutual Only
      </label>
      <button class="btn btn-primary btn-sm" onclick="loadMatches()">Search</button>
    </div>

    <div class="tabs">
      <button class="tab-btn active" id="exp-tab-matches" onclick="switchExplorePanel('matches')">Smart Matches</button>
      <button class="tab-btn" id="exp-tab-gap" onclick="switchExplorePanel('gap')">AI Skill Gap Analysis</button>
      <button class="tab-btn" id="exp-tab-recs" onclick="switchExplorePanel('recs')">AI Skill Recommendations</button>
    </div>

    <div id="explore-panel-body"></div>
  `;
  await loadMatches();
}

function clearExploreFilters() {
  const qEl = document.getElementById("match-q");
  const cEl = document.getElementById("match-category");
  const mEl = document.getElementById("match-mode");
  const muEl = document.getElementById("match-mutual");
  if (qEl) qEl.value = "";
  if (cEl) cEl.value = "";
  if (mEl) mEl.value = "all";
  if (muEl) muEl.checked = false;
  state.matchFilters = { q: "", category: "", mode: "all", mutual_only: false };
  loadMatches();
}

function copyInviteLink() {
  const url = window.location.origin;
  if (navigator.clipboard?.writeText) {
    navigator.clipboard.writeText(url).then(() => toast("Invite link copied! Share it with friends.", "success")).catch(() => toast(url));
  } else {
    toast(url);
  }
}

async function switchExplorePanel(panel) {
  document.getElementById("exp-tab-matches").classList.toggle("active", panel === "matches");
  document.getElementById("exp-tab-gap").classList.toggle("active", panel === "gap");
  document.getElementById("exp-tab-recs").classList.toggle("active", panel === "recs");
  if (panel === "matches") await loadMatches();
  else if (panel === "gap") await loadSkillGapPanel();
  else await loadRecommendationsPanel();
}

async function loadMatches() {
  const panel = document.getElementById("explore-panel-body");
  if (!panel) return;
  const q = document.getElementById("match-q")?.value.trim() || "";
  const category = document.getElementById("match-category")?.value || "";
  const mode = document.getElementById("match-mode")?.value || "all";
  const mutual_only = document.getElementById("match-mutual")?.checked || false;
  state.matchFilters = { q, category, mode, mutual_only };

  const params = new URLSearchParams({ q, category, mode, mutual_only: mutual_only ? "1" : "0" });
  const data = await api(`/api/matches?${params.toString()}`);

  if (!data.matches.length) {
    const hasFilters = Boolean(q || category || mode !== "all" || mutual_only);
    panel.innerHTML = hasFilters
      ? `<div class="card empty-state">
          <span class="emoji">🔍</span>
          <strong>No matching peers found.</strong>
          <p class="small muted" style="margin:6px 0 14px">Try clearing your search or filters to see all available members.</p>
          <button class="btn btn-outline btn-sm" onclick="clearExploreFilters()">Clear Filters</button>
        </div>`
      : `<div class="card empty-state">
          <span class="emoji">👥</span>
          <strong>No other SkillSwap members yet!</strong>
          <p class="small muted" style="margin:6px 0 14px">As soon as classmates sign up and add their skills, AI Smart Matches will appear here automatically.</p>
          <div class="row" style="justify-content:center">
            <button class="btn btn-primary btn-sm" onclick="copyInviteLink()">📋 Copy Invite Link</button>
            <button class="btn btn-outline btn-sm" onclick="loadMatches()">↻ Refresh</button>
          </div>
        </div>`;
    return;
  }

  panel.innerHTML = `
    <div class="small muted" style="margin-bottom:10px">Showing <strong>${data.total}</strong> peers ranked by <strong>${esc(data.engine)}</strong></div>
    <div class="grid-3">
      ${data.matches
        .map((item) => {
          const u = item.user;
          const m = item.match;
          const er = item.existing_request;
          let actionBtn = `<button class="btn btn-primary btn-sm" onclick="openSendRequestModal(${u.id})">Request Swap</button>`;
          if (er?.status === "accepted") {
            actionBtn = `<button class="btn btn-teal btn-sm" onclick="navigate('chat', {requestId: ${er.id}})">Message 💬</button>`;
          } else if (er?.status === "pending" && er.direction === "received") {
            actionBtn = `<button class="btn btn-teal btn-sm" onclick="respondFromAnywhere(${er.id}, 'accept')">Accept Swap</button>`;
          } else if (er?.status === "pending") {
            actionBtn = `<button class="btn btn-outline btn-sm" onclick="openMatchModal(${u.id})" title="View or cancel pending request">Pending</button>`;
          }

          return `
          <div class="match-card">
            <div class="between" style="align-items:flex-start">
              <div class="row">
                <div class="avatar" style="background:${esc(u.avatar_color)}">${esc(initials(u.name))}</div>
                <div>
                  <strong>${esc(u.name)}</strong>
                  <div class="small muted">${esc(u.role_type)} • ${esc(u.city || "Global")}</div>
                  <div class="small muted">${esc(u.college || "")}</div>
                </div>
              </div>
              <div class="score-ring ${scoreClass(m.score)}">${Math.round(m.score)}%<span>MATCH</span></div>
            </div>

            <div class="match-bar-track"><div class="match-bar-fill" style="width:${Math.min(100, Math.max(8, Math.round(m.score)))}%"></div></div>

            ${m.is_mutual ? `<span class="chip chip-mutual" style="align-self:flex-start">⇄ Mutual Skill Swap</span>` : ""}

            <div>
              <div class="small muted" style="margin-bottom:4px;font-weight:600">Can Teach:</div>
              <div class="row" style="gap:5px">
                ${u.teach_skills.slice(0, 4).map((s) => `<span class="chip chip-teach">${esc(s.name)}</span>`).join("")}
              </div>
            </div>

            <div>
              <div class="small muted" style="margin-bottom:4px;font-weight:600">Wants to Learn:</div>
              <div class="row" style="gap:5px">
                ${u.learn_skills.slice(0, 3).map((s) => `<span class="chip chip-learn">${esc(s.name)}</span>`).join("")}
              </div>
            </div>

            <ul class="reason-list">
              ${m.reasons.map((r) => `<li>• ${esc(r)}</li>`).join("")}
            </ul>

            <div class="between" style="margin-top:auto;padding-top:8px;border-top:1px solid var(--border)">
              <span class="small muted">⭐ ${u.avg_rating} • ${esc(u.preferred_mode)}</span>
              <div class="row" style="gap:6px">
                <button class="btn btn-outline btn-sm" onclick="openMatchModal(${u.id})">Why?</button>
                ${actionBtn}
              </div>
            </div>
          </div>`;
        })
        .join("")}
    </div>
  `;
}

async function loadSkillGapPanel(goalOverride = "") {
  const panel = document.getElementById("explore-panel-body");
  const qs = goalOverride ? `?goal=${encodeURIComponent(goalOverride)}` : "";
  const data = await api(`/api/ai/skill-gap${qs}`);
  const a = data.analysis;

  panel.innerHTML = `
    <div class="card" style="margin-bottom:16px">
      <div class="between">
        <div>
          <h3 style="margin:0 0 4px">🎯 Target Role: ${esc(a.target_role)}</h3>
          <p class="small muted">AI compares your current teaching skills against industry role blueprints.</p>
        </div>
        <select onchange="loadSkillGapPanel(this.value)" style="padding:8px 12px;border-radius:10px;border:1px solid var(--border)">
          ${data.available_roles.map((r) => `<option ${r === a.target_role ? "selected" : ""}>${esc(r)}</option>`).join("")}
        </select>
      </div>
      <div style="margin:16px 0 8px" class="between">
        <strong>Role Readiness</strong>
        <strong>${a.readiness_percent}%</strong>
      </div>
      <div class="progress-track"><div class="progress-fill" style="width:${a.readiness_percent}%"></div></div>
      <div class="row" style="margin-top:14px">
        ${a.matched_skills.map((s) => `<span class="chip chip-mutual">✓ ${esc(s)}</span>`).join("")}
        ${a.in_progress_skills.map((s) => `<span class="chip chip-amber">◐ ${esc(s)}</span>`).join("")}
        ${a.missing_skills.map((s) => `<span class="chip chip-red">○ ${esc(s)}</span>`).join("")}
      </div>
    </div>

    <div class="grid-2">
      ${a.recommendations
        .map(
          (rec) => `
        <div class="card">
          <div class="between">
            <div>
              <strong>${esc(rec.skill_name)}</strong>
              <div class="small muted">${esc(rec.category)} • ${rec.status === "learning" ? "In your learning list" : "Missing skill"}</div>
            </div>
            ${rec.status === "missing" && rec.skill_id ? `<button class="btn btn-outline btn-sm" onclick="quickAddLearnSkill(${rec.skill_id})">+ Add to Learn</button>` : `<span class="chip chip-amber">Targeted</span>`}
          </div>
          <div style="margin-top:12px">
            <div class="small muted" style="margin-bottom:6px">Peers who can teach this:</div>
            ${
              rec.mentors.length
                ? `<div class="row">${rec.mentors
                    .map(
                      (m) => `
                  <button class="demo-btn" onclick="openMatchModal(${m.id})">
                    <div class="avatar sm" style="background:${esc(m.avatar_color)}">${esc(initials(m.name))}</div>
                    <div><strong>${esc(m.name.split(" ")[0])}</strong><span>⭐ ${m.avg_rating}</span></div>
                  </button>`
                    )
                    .join("")}</div>`
                : `<span class="small muted">No mentors yet for this skill.</span>`
            }
          </div>
        </div>`
        )
        .join("")}
    </div>
  `;
}

async function loadRecommendationsPanel() {
  const panel = document.getElementById("explore-panel-body");
  const data = await api("/api/ai/recommendations");
  panel.innerHTML = `
    <div class="grid-3">
      ${data.recommendations
        .map(
          (r) => `
        <div class="card">
          <div class="between">
            <span class="chip chip-teach">${esc(r.category)}</span>
            <strong style="color:var(--teal)">${r.relevance}% fit</strong>
          </div>
          <h3 style="margin:12px 0 6px">${esc(r.name)}</h3>
          <p class="small muted" style="margin-bottom:14px">Recommended from your current skills, bio, and career goal similarity.</p>
          <button class="btn btn-teal btn-sm btn-block" onclick="quickAddLearnSkill(${r.id})">+ Add to "Want to Learn"</button>
        </div>`
        )
        .join("")}
    </div>
  `;
}

async function quickAddLearnSkill(skillId) {
  try {
    const data = await api("/api/profile/skills", {
      method: "POST",
      body: { skill_id: skillId, skill_type: "learn", proficiency: "Beginner" },
    });
    state.user = data.user;
    toast("Added to your Learning list!", "success");
    if (state.view === "explore") {
      const gapActive = document.getElementById("exp-tab-gap")?.classList.contains("active");
      if (gapActive) loadSkillGapPanel();
      else loadRecommendationsPanel();
    }
  } catch (err) {
    toast(err.message, "error");
  }
}

async function openMatchModal(userId) {
  const data = await api(`/api/users/${userId}`);
  const u = data.user;
  const m = data.match;
  const b = m.breakdown;
  const er = data.existing_request;

  const bar = (label, val) => `
    <div style="margin-bottom:10px">
      <div class="between small"><span>${label}</span><strong>${val}%</strong></div>
      <div class="progress-track"><div class="progress-fill" style="width:${val}%"></div></div>
    </div>`;

  let statusBanner = "";
  let footerAction = `<button class="btn btn-primary" onclick="closeModal();openSendRequestModal(${u.id})">Send Swap Request</button>`;
  if (er?.status === "accepted") {
    statusBanner = `<div style="background:var(--green-soft);border:1px solid #a7f3d0;color:#065f46;padding:10px 12px;border-radius:10px;margin-bottom:12px" class="small"><strong>✓ Active Skill Swap!</strong> You're already connected with ${esc(u.name.split(" ")[0])}.</div>`;
    footerAction = `<button class="btn btn-teal" onclick="closeModal();navigate('chat', {requestId:${er.id}})">Open Chat 💬</button>`;
  } else if (er?.status === "pending" && er.direction === "received") {
    statusBanner = `<div style="background:var(--amber-soft);border:1px solid #fde68a;color:#92400e;padding:10px 12px;border-radius:10px;margin-bottom:12px" class="small"><strong>⇄ ${esc(u.name.split(" ")[0])} already sent you a swap request!</strong><div style="margin-top:4px">"${esc(er.message || "")}"</div></div>`;
    footerAction = `<div class="row" style="gap:8px"><button class="btn btn-danger btn-sm" onclick="closeModal();respondFromAnywhere(${er.id}, 'reject')">Decline</button><button class="btn btn-teal" onclick="closeModal();respondFromAnywhere(${er.id}, 'accept')">Accept Swap</button></div>`;
  } else if (er?.status === "pending" && er.direction === "sent") {
    statusBanner = `<div style="background:var(--primary-soft);border:1px solid #c7d2fe;color:var(--primary-dark);padding:10px 12px;border-radius:10px;margin-bottom:12px" class="small"><strong>⏳ Request Already Sent.</strong> Waiting for ${esc(u.name.split(" ")[0])} to respond.</div>`;
    footerAction = `<button class="btn btn-danger btn-sm" onclick="closeModal();respondFromAnywhere(${er.id}, 'cancel')">Cancel Request</button>`;
  }

  openModal(
    `${u.name} — ${m.score}% AI Match`,
    `
    ${statusBanner}
    <div class="row" style="margin-bottom:16px">
      <div class="avatar lg" style="background:${esc(u.avatar_color)}">${esc(initials(u.name))}</div>
      <div>
        <strong style="font-size:17px">${esc(u.name)}</strong>
        <div class="small muted">${esc(u.role_type)} • ${esc(u.college || "Independent")}</div>
        <div class="small muted">${esc(u.department || "")} ${u.city ? "• " + esc(u.city) : ""} • ${esc(u.preferred_mode)}</div>
      </div>
    </div>
    <p style="margin:0 0 14px">${esc(u.bio || "No bio yet.")}</p>

    <div class="card" style="background:var(--surface-alt);margin-bottom:14px">
      <strong style="display:block;margin-bottom:10px">🤖 AI Compatibility Breakdown</strong>
      ${bar("Mutual Skill Complementarity (50%)", b.skill_fit)}
      ${bar("Schedule & Mode Overlap (18%)", b.availability)}
      ${bar("Career Goal Similarity (12%)", b.goal_alignment)}
      ${bar("Trust & Peer Rating (12%)", b.trust_rating)}
      ${bar("Campus / City Context (8%)", b.context_fit)}
    </div>

    <div style="margin-bottom:14px">
      <div class="small muted" style="font-weight:600;margin-bottom:4px">Available Slots:</div>
      <div class="row">${(u.availability_list || []).map((sl) => `<span class="chip chip-gray">${esc(sl)}</span>`).join("") || '<span class="small muted">Flexible</span>'}</div>
    </div>

    ${
      data.reviews.length
        ? `<div style="margin-bottom:14px"><strong class="small">Recent Reviews (${u.avg_rating} ⭐)</strong>
           ${data.reviews.slice(0, 3).map((r) => `<div class="small" style="padding:8px 0;border-bottom:1px solid var(--border)"><span class="stars">${starsHtml(r.overall_rating)}</span> <strong>${esc(r.reviewer_name)}</strong>: ${esc(r.comment)}</div>`).join("")}</div>`
        : ""
    }

    <div class="between">
      <button class="btn btn-outline" onclick="closeModal()">Close</button>
      ${footerAction}
    </div>
  `
  );
}

async function respondFromAnywhere(reqId, action) {
  try {
    await api(`/api/requests/${reqId}/respond`, { method: "POST", body: { action } });
    toast(
      action === "accept"
        ? "Swap accepted! Chat unlocked 💬"
        : action === "cancel"
        ? "Pending request cancelled."
        : "Request declined.",
      "success"
    );
    if (state.view === "explore") await loadMatches();
    else if (state.view === "home") await renderHome(document.getElementById("view-container"));
    else if (state.view === "requests") await renderRequests(document.getElementById("view-container"));
  } catch (err) {
    toast(err.message, "error");
  }
}

async function openSendRequestModal(receiverId) {
  const data = await api(`/api/users/${receiverId}`);
  if (data.existing_request) {
    await openMatchModal(receiverId);
    return;
  }
  const peer = data.user;
  const myTeach = state.user.teach_skills || [];
  const peerTeach = peer.teach_skills || [];

  openModal(
    `Request Skill Swap with ${peer.name.split(" ")[0]}`,
    `
    <form onsubmit="submitSwapRequest(event, ${peer.id})">
      <div class="form-group">
        <label>Skill I Will Teach</label>
        <select id="req-teach-skill">
          <option value="">Any of my skills</option>
          ${myTeach.map((s) => `<option value="${s.skill_id}">${esc(s.name)}</option>`).join("")}
        </select>
      </div>
      <div class="form-group">
        <label>Skill I Want to Learn from ${esc(peer.name.split(" ")[0])}</label>
        <select id="req-learn-skill">
          <option value="">Any of their skills</option>
          ${peerTeach.map((s) => `<option value="${s.skill_id}">${esc(s.name)}</option>`).join("")}
        </select>
      </div>
      <div class="form-group">
        <label>Personal Message</label>
        <textarea id="req-message" rows="3" required>Hi ${esc(peer.name.split(" ")[0])}! I'd love to exchange skills with you on SkillSwap. Let's schedule our first session!</textarea>
      </div>
      <div class="between">
        <button type="button" class="btn btn-outline" onclick="closeModal()">Cancel</button>
        <button type="submit" class="btn btn-primary">Send Request</button>
      </div>
    </form>
  `
  );
}

async function submitSwapRequest(e, receiverId) {
  e.preventDefault();
  try {
    await api("/api/requests", {
      method: "POST",
      body: {
        receiver_id: receiverId,
        teach_skill_id: document.getElementById("req-teach-skill").value || null,
        learn_skill_id: document.getElementById("req-learn-skill").value || null,
        message: document.getElementById("req-message").value.trim(),
      },
    });
    closeModal();
    toast("Swap request sent! 🚀", "success");
    if (state.view === "explore") loadMatches();
  } catch (err) {
    toast(err.message, "error");
  }
}

// ---------- VIEW: REQUESTS ----------

async function renderRequests(container) {
  const data = await api("/api/requests");
  updateBadges(data.incoming.length, 0);

  const tab = state.reqTab;
  const list = tab === "incoming" ? data.incoming : tab === "sent" ? data.sent : data.accepted;

  container.innerHTML = `
    <div class="tabs">
      <button class="tab-btn ${tab === "incoming" ? "active" : ""}" onclick="state.reqTab='incoming';renderRequests(document.getElementById('view-container'))">Incoming (${data.incoming.length})</button>
      <button class="tab-btn ${tab === "sent" ? "active" : ""}" onclick="state.reqTab='sent';renderRequests(document.getElementById('view-container'))">Sent (${data.sent.length})</button>
      <button class="tab-btn ${tab === "accepted" ? "active" : ""}" onclick="state.reqTab='accepted';renderRequests(document.getElementById('view-container'))">Active Swaps (${data.accepted.length})</button>
    </div>

    ${
      list.length
        ? `<div class="stack">${list
            .map((r) => {
              const isIncoming = r.receiver_id === state.user.id;
              const otherName = isIncoming ? r.sender_name : r.receiver_name;
              const otherColor = isIncoming ? r.sender_color : r.receiver_color;
              const otherCollege = isIncoming ? r.sender_college : r.receiver_college;
              return `
            <div class="card">
              <div class="between" style="align-items:flex-start">
                <div class="row">
                  <div class="avatar" style="background:${esc(otherColor)}">${esc(initials(otherName))}</div>
                  <div>
                    <strong>${esc(otherName)}</strong>
                    <div class="small muted">${esc(otherCollege || "Global Member")} • AI Match: <strong>${Math.round(r.match_score || 0)}%</strong></div>
                  </div>
                </div>
                <span class="chip ${r.status === "accepted" ? "chip-mutual" : r.status === "pending" ? "chip-amber" : "chip-gray"}">${esc(r.status.toUpperCase())}</span>
              </div>
              <div class="row" style="margin:10px 0">
                ${r.teach_skill_name ? `<span class="chip chip-teach">${esc(r.teach_skill_name)}</span>` : ""}
                ${r.teach_skill_name && r.learn_skill_name ? "<span>⇄</span>" : ""}
                ${r.learn_skill_name ? `<span class="chip chip-learn">${esc(r.learn_skill_name)}</span>` : ""}
              </div>
              <p style="margin:0 0 12px;color:#334155">"${esc(r.message)}"</p>
              <div class="row">
                ${
                  r.status === "pending" && isIncoming
                    ? `<button class="btn btn-teal btn-sm" onclick="respondReq(${r.id}, 'accept')">Accept Swap</button>
                       <button class="btn btn-danger btn-sm" onclick="respondReq(${r.id}, 'reject')">Decline</button>`
                    : ""
                }
                ${r.status === "pending" && !isIncoming ? `<button class="btn btn-outline btn-sm" onclick="respondReq(${r.id}, 'cancel')">Cancel Request</button>` : ""}
                ${r.status === "accepted" ? `<button class="btn btn-primary btn-sm" onclick="navigate('chat', {requestId:${r.id}})">Open Chat 💬</button><button class="btn btn-outline btn-sm" onclick="openScheduleModal(${r.id}, ${isIncoming ? r.sender_id : r.receiver_id}, '${esc(otherName)}')">Book Session 📅</button>` : ""}
              </div>
            </div>`;
            })
            .join("")}</div>`
        : `<div class="card empty-state"><span class="emoji">📬</span>No requests in this tab yet.</div>`
    }
  `;
}

async function respondReq(reqId, action) {
  try {
    await api(`/api/requests/${reqId}/respond`, { method: "POST", body: { action } });
    toast(action === "accept" ? "Swap accepted! Chat unlocked 💬" : `Request ${action}ed.`, "success");
    if (action === "accept") state.reqTab = "accepted";
    renderRequests(document.getElementById("view-container"));
  } catch (err) {
    toast(err.message, "error");
  }
}

// ---------- VIEW: WHATSAPP-STYLE SKILLSWAP CHAT (PHASE 1) ----------

const QUICK_EMOJIS = [
  "😊","😂","❤️","👍","🔥","👏","🎉","🙏","😍","😎","🤔","😮",
  "✨","💯","🚀","💡","📚","💻","🐍","🎨","🎯","📅","⏰","📞",
  "🎥","🖥️","🎙️","✅"
];

let chatTab = "chats"; // chats | groups | calls
let chatListCache = [];
let groupsCache = [];
let statusesCache = [];
let activeGroupId = null;
let showArchivedChats = false;
let chatReplyTo = null; // {id, sender_name, content}
let chatEditingId = null;
let chatStarredOnly = false;
let chatSearchQuery = "";
let lastTypingSentAt = 0;

function renderStatusStripHtml(statuses) {
  const seen = new Set();
  const unique = [];
  for (const s of statuses || []) {
    if (!seen.has(s.user_id)) { seen.add(s.user_id); unique.push(s); }
  }
  return `
    <div class="status-item" onclick="openPostStatusModal()">
      <div class="status-ring add"><div class="status-ring-inner" style="background:var(--primary)">+</div></div>
      <span class="status-label">My Status</span>
    </div>
    ${unique
      .map(
        (s) => `
      <div class="status-item" onclick="openStatusViewer(${s.id})">
        <div class="status-ring"><div class="status-ring-inner" style="background:${esc(s.user_color)}">${esc(initials(s.user_name))}</div></div>
        <span class="status-label">${esc(s.user_id === state.user.id ? "You" : s.user_name.split(" ")[0])}</span>
      </div>`
      )
      .join("")}
  `;
}

function renderChatListItems(chats) {
  const q = (document.getElementById("chat-list-search")?.value || "").trim().toLowerCase();
  const archivedCount = chats.filter((c) => c.is_archived).length;
  const visible = chats.filter((c) => (showArchivedChats ? c.is_archived : !c.is_archived));
  const filtered = q ? visible.filter((c) => c.peer_name.toLowerCase().includes(q) || (c.last_message || "").toLowerCase().includes(q)) : visible;
  const archBar = archivedCount
    ? `<div class="arch-toggle" onclick="showArchivedChats=!showArchivedChats;document.getElementById('chat-list-body').innerHTML=renderChatListItems(chatListCache)">
         <span>${showArchivedChats ? "← Back to Active Chats" : `📦 Archived (${archivedCount})`}</span>
       </div>`
    : "";
  if (!filtered.length) {
    return archBar + `<div class="empty-state" style="padding:28px 16px"><span class="emoji">🔍</span>${showArchivedChats ? "No archived chats." : "No matching chats."}</div>`;
  }
  return archBar + filtered
    .map(
      (c) => `
    <div class="chat-item ${!activeGroupId && c.request_id === state.activeChatId ? "active" : ""}" onclick="selectChat(${c.request_id})">
      <div class="avatar-wrap">
        <div class="avatar sm" style="background:${esc(c.peer_color)}">${esc(initials(c.peer_name))}</div>
        ${c.peer_online ? `<span class="online-dot" title="Online"></span>` : ""}
      </div>
      <div class="chat-item-meta">
        <div class="chat-item-top">
          <strong>${esc(c.peer_name)} ${c.is_muted ? "🔕" : ""}</strong>
          <span class="chat-item-time">${esc((c.last_message_at || "").slice(11, 16) || "")}</span>
        </div>
        <span class="chat-item-preview ${c.peer_typing ? "typing" : ""}">
          ${c.blocked_by_me ? "🚫 Blocked" : c.peer_typing ? "typing..." : esc(c.last_message || "Start swapping skills!")}
        </span>
      </div>
      ${c.unread_count > 0 && !c.is_muted ? `<span class="nav-badge">${c.unread_count}</span>` : ""}
    </div>`
    )
    .join("");
}

async function switchChatTab(tab) {
  chatTab = tab;
  document.querySelectorAll(".chat-tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === tab));
  const listEl = document.getElementById("chat-list-body");
  if (!listEl) return;

  if (tab === "chats") {
    listEl.innerHTML = renderChatListItems(chatListCache);
  } else if (tab === "groups") {
    listEl.innerHTML = `<div class="empty-state" style="padding:20px">Loading study groups...</div>`;
    try {
      const gdata = await api("/api/groups");
      groupsCache = [...(gdata.my_groups || []), ...(gdata.discover_groups || [])];
      const mine = gdata.my_groups || [];
      const disc = gdata.discover_groups || [];
      listEl.innerHTML = `
        <div style="padding:10px 12px;border-bottom:1px solid var(--border)">
          <button class="btn btn-primary btn-sm btn-block" onclick="openCreateGroupModal()">+ Create Study Group</button>
        </div>
        ${mine.length ? mine.map((g) => `
          <div class="chat-item ${activeGroupId === g.id ? "active" : ""}" onclick="openGroupChat(${g.id})">
            <div class="avatar sm" style="background:${esc(g.avatar_color)}">${esc(initials(g.name))}</div>
            <div class="chat-item-meta">
              <div class="chat-item-top">
                <strong>${esc(g.name)}</strong>
                <span class="group-badge">${g.my_role === "admin" ? "Admin" : `${g.member_count}`}</span>
              </div>
              <span class="chat-item-preview">${esc(g.last_message || g.skill_tag)}</span>
            </div>
          </div>`).join("") : `<div class="small muted" style="padding:12px">No groups joined yet.</div>`}
        ${disc.length ? `<div class="small muted" style="padding:10px 14px 4px;font-weight:700">Discover Study Groups</div>` + disc.map((g) => `
          <div class="chat-item" style="cursor:default">
            <div class="avatar sm" style="background:${esc(g.avatar_color)}">${esc(initials(g.name))}</div>
            <div class="chat-item-meta">
              <strong>${esc(g.name)}</strong>
              <span class="chat-item-preview">${esc(g.skill_tag)} • ${g.member_count} members</span>
            </div>
            <button class="btn btn-teal btn-sm" onclick="joinGroupAndOpen(${g.id})">Join</button>
          </div>`).join("") : ""}
      `;
    } catch {
      listEl.innerHTML = `<div class="empty-state">Could not load groups.</div>`;
    }
  } else {
    listEl.innerHTML = `<div class="empty-state" style="padding:20px">Loading calls...</div>`;
    try {
      const ch = await api("/api/calls/history");
      if (!ch.calls.length) {
        listEl.innerHTML = `<div class="empty-state" style="padding:32px 16px"><span class="emoji">📞</span>No call history yet.<br/><span class="small muted">Start a video, screen share, or phone call from any chat!</span></div>`;
        return;
      }
      listEl.innerHTML = ch.calls
        .map(
          (call) => `
        <div class="call-hist-item">
          <div class="avatar sm" style="background:${esc(call.peer_color)}">${esc(initials(call.peer_name))}</div>
          <div style="flex:1;min-width:0">
            <strong style="display:block;font-size:13px">${esc(call.peer_name)}</strong>
            <span class="small muted">${call.direction === "outgoing" ? "↗ Outgoing" : "↙ Incoming"} • ${esc(call.call_type || "video")} • ${esc((call.created_at || "").slice(5, 16).replace("T", " "))}</span>
          </div>
          <button class="icon-btn" title="Open chat" onclick="selectChat(${call.request_id})">${call.call_type === "screenshare" ? "🖥️" : call.call_type === "phone" ? "📞" : "🎥"}</button>
        </div>`
        )
        .join("");
    } catch {
      listEl.innerHTML = `<div class="empty-state">Could not load call history.</div>`;
    }
  }
}

async function renderChat(container, preferredReqId = null) {
  const [data, stData] = await Promise.all([api("/api/chats"), api("/api/status").catch(() => ({ statuses: [] }))]);
  const chats = data.chats || [];
  chatListCache = chats;
  statusesCache = stData.statuses || [];
  activeGroupId = null;

  if (!chats.length) {
    container.innerHTML = `<div class="card empty-state"><span class="emoji">💬</span>Accept a skill exchange request to unlock WhatsApp-style SkillSwap chat!<br/><button class="btn btn-primary btn-sm" style="margin-top:12px" onclick="navigate('explore')">Find Matches</button></div>`;
    return;
  }

  state.activeChatId = preferredReqId || state.activeChatId || chats[0].request_id;
  if (!chats.find((c) => c.request_id === state.activeChatId)) state.activeChatId = chats[0].request_id;
  chatReplyTo = null;
  chatEditingId = null;
  chatStarredOnly = false;
  chatSearchQuery = "";

  container.innerHTML = `
    <div class="chat-layout">
      <div class="chat-sidebar">
        <div class="chat-tabs">
          <button class="chat-tab ${chatTab === "chats" ? "active" : ""}" data-tab="chats" onclick="switchChatTab('chats')">Chats</button>
          <button class="chat-tab ${chatTab === "groups" ? "active" : ""}" data-tab="groups" onclick="switchChatTab('groups')">Groups</button>
          <button class="chat-tab ${chatTab === "calls" ? "active" : ""}" data-tab="calls" onclick="switchChatTab('calls')">Calls</button>
        </div>
        <div id="status-strip" class="status-strip">${renderStatusStripHtml(statusesCache)}</div>
        <div class="chat-search-wrap">
          <input id="chat-list-search" type="text" placeholder="Search students or messages..." oninput="if(chatTab==='chats')document.getElementById('chat-list-body').innerHTML=renderChatListItems(chatListCache)" />
        </div>
        <div id="chat-list-body" class="chat-list">${renderChatListItems(chats)}</div>
        <button class="chat-fab" title="New Chat or Study Group" onclick="chatTab==='groups'?openCreateGroupModal():navigate('explore')">+</button>
      </div>

      <div class="chat-pane">
        <div id="chat-header" class="chat-pane-header"></div>
        <div id="pinned-banner" class="pinned-banner hidden"></div>
        <div id="inchat-search-bar" class="inchat-search-bar hidden">
          <input id="inchat-search-input" type="text" placeholder="Search in this chat..." oninput="chatSearchQuery=this.value.trim().toLowerCase();loadChatMessages(state.activeChatId)" />
          <button type="button" class="icon-btn" onclick="toggleInChatSearch()">✕</button>
        </div>
        <div id="chat-messages" class="chat-messages"></div>
        <div id="reply-bar" class="reply-bar hidden"></div>
        <div id="emoji-popover" class="emoji-popover hidden">
          ${QUICK_EMOJIS.map((em) => `<button type="button" class="emoji-item" onclick="insertEmoji('${em}')">${em}</button>`).join("")}
        </div>
        <form id="chat-composer-form" class="chat-composer" onsubmit="sendChatMessage(event)">
          <button type="button" class="icon-btn" title="Emojis" onclick="toggleEmojiPicker()">😊</button>
          <label class="icon-btn" title="Attach image, video, audio, or document" style="cursor:pointer">
            📎<input id="chat-file" type="file" class="hidden" onchange="uploadChatFile()" />
          </label>
          <input id="chat-input" type="text" placeholder="Type a message..." autocomplete="off" oninput="emitTyping()" />
          <div id="voice-rec-bar" class="voice-rec-bar hidden">
            <span class="rec-dot"></span>
            <span id="rec-timer" class="rec-timer">0:00</span>
            <div class="rec-wave"><span></span><span></span><span></span><span></span><span></span></div>
            <span class="small muted">Recording...</span>
            <button type="button" class="icon-btn" title="Cancel recording" onclick="cancelVoiceRecording()">✕</button>
          </div>
          <button type="button" id="voice-rec-btn" class="icon-btn" title="Record voice message" onclick="toggleVoiceRecording()">🎙️</button>
          <button type="submit" id="chat-send-btn" class="btn btn-primary btn-sm">Send</button>
        </form>
      </div>
    </div>
  `;

  const active = chats.find((c) => c.request_id === state.activeChatId);
  renderChatHeader(active, active.peer_online, active.peer_last_seen, active.peer_typing);
  if (chatTab !== "chats") switchChatTab(chatTab);

  await loadChatMessages(state.activeChatId);
  state.chatPollTimer = setInterval(() => loadChatMessages(state.activeChatId, true), 2500);
}

const GOOGLE_MEET_LOGO_SVG = `<svg class="gmeet-logo" viewBox="0 0 87.5 72" width="18" height="15" aria-hidden="true" xmlns="http://www.w3.org/2000/svg"><path fill="#00832d" d="M49.5 36l8.53 9.75 11.47 7.33 2-17.02-2-16.64-11.69 6.44z"/><path fill="#0066da" d="M0 51.5V66c0 3.315 2.685 6 6 6h14.5l3-10.96-3-9.54-9.95-3z"/><path fill="#e94235" d="M20.5 0L0 20.5l10.55 3 9.95-3 2.95-9.41z"/><path fill="#2684fc" d="M20.5 20.5H0v31h20.5z"/><path fill="#00ac47" d="M82.6 8.68L69.5 19.42v33.66l13.16 10.79c1.97 1.54 4.85.135 4.85-2.37V11c0-2.535-2.945-3.925-4.91-2.32zM49.5 36v15.5h-29V72h43c3.315 0 6-2.685 6-6V53.08z"/><path fill="#ffba00" d="M63.5 0h-43v20.5h29V36l20-16.57V6c0-3.315-2.685-6-6-6z"/></svg>`;
const GOOGLE_MEET_BTN_HTML = `<a href="https://meet.google.com/" target="_blank" rel="noopener noreferrer" class="btn-gmeet" title="Open Google Meet">${GOOGLE_MEET_LOGO_SVG}<span class="gmeet-label">Google Meet</span></a>`;

function showInlineGoogleMeetBar(requestId, popupBlocked = false) {
  const pane = document.querySelector(".chat-pane");
  if (!pane) return;
  let bar = document.getElementById("gmeet-share-bar");
  if (!bar) {
    bar = document.createElement("form");
    bar.id = "gmeet-share-bar";
    bar.className = "gmeet-share-bar";
    const composer = pane.querySelector(".chat-composer");
    if (composer) pane.insertBefore(bar, composer);
    else pane.appendChild(bar);
  }
  bar.onsubmit = (e) => submitInlineGoogleMeet(e, requestId);
  bar.innerHTML = `
    <div class="gmeet-share-top">
      <span class="gmeet-share-title">${GOOGLE_MEET_LOGO_SVG} <strong>${popupBlocked ? "Open meet.new, then paste the Meet link:" : "Google Meet opened! Paste the room link to invite your peer:"}</strong></span>
      <div class="row" style="gap:6px;flex-wrap:nowrap">
        <a href="https://meet.new" target="_blank" rel="noopener noreferrer" class="btn btn-outline btn-sm" style="padding:4px 9px;font-size:11px">Open meet.new ↗</a>
        <button type="button" class="icon-btn" style="width:26px;height:26px" title="Close" onclick="document.getElementById('gmeet-share-bar')?.remove()">✕</button>
      </div>
    </div>
    <div class="gmeet-share-row">
      <input id="gmeet-share-input" type="text" placeholder="https://meet.google.com/abc-defg-hij" autocomplete="off" required />
      <button type="submit" id="gmeet-share-send" class="btn-gmeet-join" style="border:none;cursor:pointer;white-space:nowrap">Send Invite</button>
    </div>
    <div id="gmeet-share-err" class="field-error hidden"></div>
  `;
  toast(popupBlocked ? "Click 'Open meet.new ↗' and paste your real Meet link below." : "Copy your Google Meet link & paste it below to invite!", "info");
  setTimeout(() => document.getElementById("gmeet-share-input")?.focus(), 120);
}

async function submitInlineGoogleMeet(e, requestId) {
  e.preventDefault();
  const inp = document.getElementById("gmeet-share-input");
  const errEl = document.getElementById("gmeet-share-err");
  const sendBtn = document.getElementById("gmeet-share-send");
  if (!inp) return;
  let url = inp.value.trim();
  if (!url) return;
  if (!url.startsWith("http")) url = "https://" + url.replace(/^\/+/, "");
  if (!/^https:\/\/meet\.google\.com\/[a-z]{3}-[a-z]{4}-[a-z]{3}(?:\?[^\s]*)?$/i.test(url)) {
    if (errEl) {
      errEl.textContent = "Please paste a valid Google Meet link (e.g., https://meet.google.com/abc-defg-hij).";
      errEl.classList.remove("hidden");
    }
    inp.classList.add("input-error");
    return;
  }
  if (errEl) errEl.classList.add("hidden");
  inp.classList.remove("input-error");
  if (sendBtn) { sendBtn.disabled = true; sendBtn.textContent = "Sending..."; }
  try {
    const res = await fetch(`/api/chats/${requestId}/google-meet/share`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(state.token ? { Authorization: `Bearer ${state.token}` } : {}),
      },
      credentials: "include",
      body: JSON.stringify({ meeting_uri: url }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      if (errEl) { errEl.textContent = data.error || "Could not send invite."; errEl.classList.remove("hidden"); }
      return;
    }
    document.getElementById("gmeet-share-bar")?.remove();
    await loadChatMessages(requestId);
    toast("Google Meet invitation sent!", "success");
  } catch {
    if (errEl) { errEl.textContent = "Network error — please try again."; errEl.classList.remove("hidden"); }
  } finally {
    if (sendBtn) { sendBtn.disabled = false; sendBtn.textContent = "Send Invite"; }
  }
}

async function createAndInviteGoogleMeet(requestId, btn) {
  if (!requestId) return;
  const origHtml = btn ? btn.innerHTML : "";
  if (btn) {
    btn.disabled = true;
    btn.innerHTML = `<span class="btn-spinner gmeet-spin"></span><span class="gmeet-label">Creating...</span>`;
  }
  try {
    const res = await fetch(`/api/chats/${requestId}/google-meet`, {
      method: "POST",
      headers: state.token ? { Authorization: `Bearer ${state.token}` } : {},
      credentials: "include",
    });
    const data = await res.json().catch(() => ({}));
    if (res.status === 503 && data.code === "GOOGLE_MEET_NOT_CONFIGURED") {
      const missing = (data.missing || []).join(", ");
      openModal("Add Google Meet Keys in Render", `
        <div class="auth-feedback info" style="margin-top:0">
          Your official <strong>Google Meet REST API v2</strong> integration is ready! Add these 3 keys in <strong>Render → skillswap-api → Environment</strong> to turn on 1-click real Google Meet auto-invite:
        </div>
        <div style="background:var(--surface-alt);border:1px solid var(--border);border-radius:12px;padding:12px;font-family:monospace;font-size:12px;margin:10px 0">
          ${esc(missing || "GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REFRESH_TOKEN")}
        </div>
        <div class="small muted" style="margin-bottom:14px">
          Scope: <code style="font-size:11px;background:var(--primary-soft);padding:2px 6px;border-radius:6px">${esc(data.required_scope || "https://www.googleapis.com/auth/meetings.space.created")}</code>
        </div>
        <div class="row" style="gap:8px;justify-content:flex-end;flex-wrap:wrap">
          <a class="btn btn-outline btn-sm" href="https://dashboard.render.com/" target="_blank" rel="noopener noreferrer">Open Render ↗</a>
          <a class="btn btn-primary btn-sm" href="https://meet.new" target="_blank" rel="noopener noreferrer" onclick="closeModal();showInlineGoogleMeetBar(${requestId}, false)">Open Google Meet ↗</a>
        </div>
      `);
      return;
    }
    if (!res.ok) {
      toast(data.error || "Failed to create Google Meet meeting.", "error");
      return;
    }
    await loadChatMessages(requestId);
    toast("Google Meet created & invitation sent!", "success");
    const win = window.open(data.meeting_uri, "_blank", "noopener,noreferrer");
    if (!win) {
      toast("Tap 'Join Google Meet' on the invitation card to enter.", "info");
    }
  } catch {
    toast("Network error while creating Google Meet.", "error");
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = origHtml;
    }
  }
}

async function createAndInviteInstantMeet(requestId, btn) {
  if (!requestId) return;
  const origHtml = btn ? btn.innerHTML : "";
  if (btn) {
    btn.disabled = true;
    btn.innerHTML = `<span class="btn-spinner gmeet-spin"></span><span class="gmeet-label">Starting...</span>`;
  }
  try {
    const res = await fetch(`/api/chats/${requestId}/instant-meet`, {
      method: "POST",
      headers: state.token ? { Authorization: `Bearer ${state.token}` } : {},
      credentials: "include",
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      toast(data.error || "Could not start meeting room.", "error");
      return;
    }
    await loadChatMessages(requestId);
    toast("Meeting room created & invitation sent to chat!", "success");
    const win = window.open(data.meeting_uri, "_blank", "noopener,noreferrer");
    if (!win) {
      toast("Tap 'Join Meeting' on the invite card to enter!", "info");
    }
  } catch {
    toast("Network error while starting meeting.", "error");
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = origHtml;
    }
  }
}

function renderGoogleMeetCardHtml(m) {
  const url = String(m.attachment_path || "").trim();
  const isInstant = m.attachment_name === "instant_meet";
  const isValidUrl = url.startsWith("https://meet.google.com/") || url.startsWith("https://meet.ffmuc.net/") || url.startsWith("https://meet.jit.si/");
  const timeStr = esc((m.created_at || "").slice(11, 16) || "");
  const sender = esc(m.sender_name || "Peer");
  const title = isInstant ? "Instant Video Meeting" : "Google Meet Invitation";
  const sub = isInstant ? `${sender} invited you to a live Video Meeting.` : `${sender} invited you to a Google Meet.`;
  const joinLabel = isInstant ? "Join Meeting" : "Join Google Meet";
  return `
    <div class="gmeet-invite-card">
      <div class="gmeet-invite-head">
        <span class="gmeet-invite-icon">${GOOGLE_MEET_LOGO_SVG}</span>
        <div>
          <div class="gmeet-invite-title">${title}</div>
          <div class="gmeet-invite-sub">${sub}</div>
        </div>
      </div>
      ${isValidUrl ? `<div class="gmeet-invite-url">${esc(url)}</div>` : ""}
      <div class="gmeet-invite-actions">
        ${isValidUrl ? `<a class="btn-gmeet-join" href="${esc(url)}" target="_blank" rel="noopener noreferrer">${joinLabel}</a>` : ""}
        ${isValidUrl ? `<button type="button" class="btn btn-outline btn-sm" onclick="navigator.clipboard?.writeText('${esc(url)}');toast('Meeting link copied!','success')">Copy</button>` : ""}
        ${timeStr ? `<span class="gmeet-invite-time">${timeStr}</span>` : ""}
      </div>
    </div>`;
}

function renderChatHeader(active, isOnline, lastSeenText, isTyping) {
  const hdr = document.getElementById("chat-header");
  if (!hdr || !active) return;
  const statusLabel = isTyping ? "typing..." : isOnline ? "● Online" : lastSeenText || "SkillSwap member";
  const statusCls = isTyping ? "typing" : isOnline ? "online" : "";
  hdr.innerHTML = `
    <div class="row" style="cursor:pointer;min-width:0;flex-wrap:nowrap" onclick="openChatInfoModal(${active.request_id})">
      <div class="avatar-wrap">
        <div class="avatar sm" style="background:${esc(active.peer_color)}">${esc(initials(active.peer_name))}</div>
        ${isOnline ? `<span class="online-dot"></span>` : ""}
      </div>
      <div style="min-width:0">
        <strong style="display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(active.peer_name)}</strong>
        <div id="peer-status-label" class="peer-status-text ${statusCls}">${esc(statusLabel)}</div>
      </div>
    </div>
    <div class="row chat-header-actions" style="gap:6px;flex-wrap:nowrap">
      <button class="icon-btn" title="Search messages" onclick="toggleInChatSearch()">🔍</button>
      <button class="icon-btn" title="Starred messages" id="star-filter-btn" onclick="toggleStarFilter()">${chatStarredOnly ? "🌟" : "⭐"}</button>
      <button class="icon-btn" title="Peer skills & shared files" onclick="openChatInfoModal(${active.request_id})">ℹ️</button>
      <button type="button" class="btn-gmeet" title="Create Google Meet & invite ${esc(active.peer_name)}" onclick="createAndInviteGoogleMeet(${active.request_id}, this)">${GOOGLE_MEET_LOGO_SVG}<span class="gmeet-label">Google Meet</span></button>
      <button class="icon-btn" title="Manage chat (Archive, Mute, Clear, Block, Report)" onclick="openChatManageModal(${active.request_id})">⋮</button>
    </div>
  `;
}

function selectChat(reqId) {
  chatTab = "chats";
  state.activeChatId = reqId;
  renderChat(document.getElementById("view-container"), reqId);
}

function toggleEmojiPicker() {
  document.getElementById("emoji-popover")?.classList.toggle("hidden");
}

function insertEmoji(em) {
  const input = document.getElementById("chat-input");
  if (!input) return;
  input.value += em;
  input.focus();
  emitTyping();
}

function toggleInChatSearch() {
  const bar = document.getElementById("inchat-search-bar");
  if (!bar) return;
  bar.classList.toggle("hidden");
  if (bar.classList.contains("hidden")) {
    chatSearchQuery = "";
    const inp = document.getElementById("inchat-search-input");
    if (inp) inp.value = "";
    loadChatMessages(state.activeChatId);
  } else {
    document.getElementById("inchat-search-input")?.focus();
  }
}

function toggleStarFilter() {
  chatStarredOnly = !chatStarredOnly;
  const btn = document.getElementById("star-filter-btn");
  if (btn) btn.textContent = chatStarredOnly ? "🌟" : "⭐";
  loadChatMessages(state.activeChatId);
}

function emitTyping() {
  const now = Date.now();
  if (!state.activeChatId || now - lastTypingSentAt < 2000) return;
  lastTypingSentAt = now;
  api(`/api/chats/${state.activeChatId}/typing`, { method: "POST", body: { is_typing: true } }).catch(() => {});
}

function setReplyTo(id, senderName, snippet) {
  chatEditingId = null;
  chatReplyTo = { id, sender_name: senderName, content: snippet };
  const bar = document.getElementById("reply-bar");
  if (bar) {
    bar.innerHTML = `<div><strong>Replying to ${esc(senderName)}</strong>: ${esc(snippet)}</div><button type="button" class="icon-btn" onclick="clearReplyOrEdit()">✕</button>`;
    bar.classList.remove("hidden");
  }
  document.getElementById("chat-input")?.focus();
}

function startEditMsg(id, currentText) {
  chatReplyTo = null;
  chatEditingId = id;
  const inp = document.getElementById("chat-input");
  if (inp) {
    inp.value = currentText;
    inp.focus();
  }
  const bar = document.getElementById("reply-bar");
  if (bar) {
    bar.innerHTML = `<div><strong>✏️ Editing message</strong></div><button type="button" class="icon-btn" onclick="clearReplyOrEdit()">✕</button>`;
    bar.classList.remove("hidden");
  }
  const btn = document.getElementById("chat-send-btn");
  if (btn) btn.textContent = "Save";
}

function clearReplyOrEdit() {
  chatReplyTo = null;
  chatEditingId = null;
  document.getElementById("reply-bar")?.classList.add("hidden");
  const btn = document.getElementById("chat-send-btn");
  if (btn) btn.textContent = "Send";
}

async function reactToMsg(reqId, msgId, emoji) {
  try {
    await api(`/api/chats/${reqId}/messages/${msgId}/react`, { method: "POST", body: { emoji } });
    await loadChatMessages(reqId);
  } catch (err) {
    toast(err.message, "error");
  }
}

async function pinMsg(reqId, msgId) {
  try {
    const res = await api(`/api/chats/${reqId}/messages/${msgId}/pin`, { method: "POST" });
    toast(res.is_pinned ? "Message pinned 📌" : "Message unpinned.", "success");
    await loadChatMessages(reqId);
  } catch (err) {
    toast(err.message, "error");
  }
}

async function starMsg(reqId, msgId) {
  try {
    const res = await api(`/api/chats/${reqId}/messages/${msgId}/star`, { method: "POST" });
    toast(res.is_starred ? "Message starred ⭐" : "Removed star.", "success");
    await loadChatMessages(reqId);
  } catch (err) {
    toast(err.message, "error");
  }
}

function openForwardModal(srcReqId, msgId) {
  const targets = chatListCache.filter((c) => c.request_id !== srcReqId);
  if (!targets.length) {
    toast("Accept another swap chat to forward messages!", "error");
    return;
  }
  openModal(
    "Forward Message",
    `<div class="stack">${targets
      .map(
        (t) => `
      <button class="demo-btn" style="width:100%" onclick="doForwardMsg(${srcReqId}, ${msgId}, ${t.request_id})">
        <div class="avatar sm" style="background:${esc(t.peer_color)}">${esc(initials(t.peer_name))}</div>
        <div><strong>${esc(t.peer_name)}</strong><span>${esc(t.teach_skill_name || "Swap")}</span></div>
      </button>`
      )
      .join("")}</div>`
  );
}

async function doForwardMsg(srcReqId, msgId, targetReqId) {
  try {
    await api(`/api/chats/${srcReqId}/messages/${msgId}/forward`, {
      method: "POST",
      body: { target_request_id: targetReqId },
    });
    closeModal();
    toast("Message forwarded! ↗", "success");
  } catch (err) {
    toast(err.message, "error");
  }
}

async function openChatInfoModal(reqId) {
  try {
    const data = await api(`/api/chats/${reqId}/info`);
    const p = data.peer;
    openModal(
      `${p.name} — Chat Profile`,
      `
      <div class="row" style="margin-bottom:14px">
        <div class="avatar lg" style="background:${esc(p.avatar_color)}">${esc(initials(p.name))}</div>
        <div>
          <strong style="font-size:17px">${esc(p.name)}</strong>
          <div class="small muted">${p.is_online ? "🟢 Online" : esc(p.last_seen_text)} • ⭐ ${p.avg_rating}</div>
          <div class="small muted">${esc(p.college || p.role_type)} ${p.city ? "• " + esc(p.city) : ""}</div>
        </div>
      </div>
      <div style="margin-bottom:12px">
        <div class="small muted" style="font-weight:700;margin-bottom:4px">Can Teach:</div>
        <div class="row">${(p.teach_skills || []).map((s) => `<span class="chip chip-teach">${esc(s.name)}</span>`).join("") || "—"}</div>
      </div>
      <div style="margin-bottom:14px">
        <div class="small muted" style="font-weight:700;margin-bottom:4px">Wants to Learn:</div>
        <div class="row">${(p.learn_skills || []).map((s) => `<span class="chip chip-learn">${esc(s.name)}</span>`).join("") || "—"}</div>
      </div>
      <div style="margin-bottom:14px">
        <button class="btn btn-outline btn-sm btn-block" onclick="closeModal();openChatManageModal(${reqId})">⋮ Archive, Mute, Clear, Block or Report</button>
      </div>
      <div>
        <div class="small muted" style="font-weight:700;margin-bottom:6px">Shared Files &amp; Media (${data.shared_media.length})</div>
        ${
          data.shared_media.length
            ? `<div class="stack" style="gap:6px;max-height:180px;overflow-y:auto">${data.shared_media
                .map((m) => `<a class="msg-doc" style="margin:0;color:var(--primary);background:var(--surface-alt);border:1px solid var(--border)" href="${esc(m.attachment_path)}" target="_blank">${m.msg_type === "voice" ? "🎙️" : m.msg_type === "image" ? "🖼️" : m.msg_type === "video" ? "🎬" : m.msg_type === "call" ? "🎥" : "📄"} ${esc(m.content || m.attachment_name)}</a>`)
                .join("")}</div>`
            : `<span class="small muted">No shared media yet.</span>`
        }
      </div>`
    );
  } catch (err) {
    toast(err.message, "error");
  }
}

// ---------- Phase 2: Chat Management (Archive, Mute, Clear, Block, Report) ----------

function openChatManageModal(reqId) {
  const c = chatListCache.find((x) => x.request_id === reqId);
  if (!c) return;
  openModal(
    `Manage Chat — ${c.peer_name}`,
    `
    <div class="stack">
      <button class="btn btn-outline" onclick="toggleChatSetting(${reqId}, 'is_archived', ${c.is_archived ? 0 : 1})">${c.is_archived ? "📤 Unarchive Chat" : "📦 Archive Chat"}</button>
      <button class="btn btn-outline" onclick="toggleChatSetting(${reqId}, 'is_muted', ${c.is_muted ? 0 : 1})">${c.is_muted ? "🔔 Unmute Notifications" : "🔕 Mute Notifications"}</button>
      <button class="btn btn-outline" onclick="clearChatConfirmed(${reqId})">🧹 Clear Chat History</button>
      <button class="btn btn-danger" onclick="toggleBlockUser(${c.peer_id}, ${c.blocked_by_me ? 0 : 1})">${c.blocked_by_me ? "✅ Unblock User" : "🚫 Block User"}</button>
      <form class="card" style="background:var(--surface-alt);padding:12px" onsubmit="submitUserReport(event, ${c.peer_id})">
        <strong class="small" style="display:block;margin-bottom:6px">🚩 Report User</strong>
        <select id="rep-reason" style="width:100%;padding:7px;border-radius:8px;border:1px solid var(--border);margin-bottom:6px">
          <option>Spam or unwanted messages</option>
          <option>Harassment or inappropriate behavior</option>
          <option>Scam / asking for money</option>
          <option>Fake profile</option>
        </select>
        <input id="rep-details" type="text" placeholder="Optional details..." style="width:100%;padding:7px;border-radius:8px;border:1px solid var(--border);margin-bottom:8px" />
        <button type="submit" class="btn btn-danger btn-sm btn-block">Submit Report</button>
      </form>
    </div>`
  );
}

async function toggleChatSetting(reqId, key, val) {
  await api(`/api/chats/${reqId}/settings`, { method: "POST", body: { [key]: val } });
  closeModal();
  toast(key === "is_archived" ? (val ? "Chat archived 📦" : "Chat unarchived") : val ? "Notifications muted 🔕" : "Notifications unmuted 🔔", "success");
  renderChat(document.getElementById("view-container"), reqId);
}

async function clearChatConfirmed(reqId) {
  if (!confirm("Clear ALL messages in this chat? This cannot be undone.")) return;
  await api(`/api/chats/${reqId}/clear`, { method: "POST" });
  closeModal();
  toast("Chat history cleared.", "success");
  loadChatMessages(reqId);
}

async function toggleBlockUser(peerId, shouldBlock) {
  if (shouldBlock && !confirm("Block this user? Neither of you will be able to send messages.")) return;
  await api(`/api/users/${peerId}/block`, { method: shouldBlock ? "POST" : "DELETE" });
  closeModal();
  toast(shouldBlock ? "User blocked." : "User unblocked.", "success");
  renderChat(document.getElementById("view-container"));
}

async function submitUserReport(e, peerId) {
  e.preventDefault();
  await api(`/api/users/${peerId}/report`, {
    method: "POST",
    body: {
      reason: document.getElementById("rep-reason").value,
      details: document.getElementById("rep-details").value.trim(),
    },
  });
  closeModal();
  toast("Report submitted for review. Thank you for keeping SkillSwap safe!", "success");
}

// ---------- Phase 2: Study Groups & Admin Controls ----------

function openCreateGroupModal() {
  openModal(
    "Create Study Group",
    `
    <form onsubmit="submitCreateGroup(event)">
      <div class="form-group"><label>Group Name *</label><input id="grp-name" placeholder="e.g., Flask API Builders" required /></div>
      <div class="form-group"><label>Skill Topic</label>
        <select id="grp-skill">${state.skills.map((s) => `<option>${esc(s.name)}</option>`).join("")}</select>
      </div>
      <div class="form-group"><label>Description</label><textarea id="grp-desc" rows="2" placeholder="What will members learn together?"></textarea></div>
      <button type="submit" class="btn btn-primary btn-block">Create Study Group</button>
    </form>`
  );
}

async function submitCreateGroup(e) {
  e.preventDefault();
  const res = await api("/api/groups", {
    method: "POST",
    body: {
      name: document.getElementById("grp-name").value.trim(),
      skill_tag: document.getElementById("grp-skill").value,
      description: document.getElementById("grp-desc").value.trim(),
    },
  });
  closeModal();
  toast("Study group created! You are the Admin.", "success");
  chatTab = "groups";
  await switchChatTab("groups");
  openGroupChat(res.group.id);
}

async function joinGroupAndOpen(gid) {
  await api(`/api/groups/${gid}/join`, { method: "POST" });
  toast("Joined study group!", "success");
  await switchChatTab("groups");
  openGroupChat(gid);
}

async function openGroupChat(gid) {
  activeGroupId = gid;
  if (state.chatPollTimer) clearInterval(state.chatPollTimer);
  const g = groupsCache.find((x) => x.id === gid);
  if (!g) return;
  document.getElementById("pinned-banner")?.classList.add("hidden");
  document.getElementById("chat-header").innerHTML = `
    <div class="row" style="min-width:0;flex-wrap:nowrap">
      <div class="avatar sm" style="background:${esc(g.avatar_color)}">${esc(initials(g.name))}</div>
      <div style="min-width:0">
        <strong style="display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(g.name)}</strong>
        <div class="small muted">${esc(g.skill_tag)} • ${g.member_count} members</div>
      </div>
    </div>
    <div class="row chat-header-actions" style="gap:6px;flex-wrap:nowrap">
      ${GOOGLE_MEET_BTN_HTML}
      <button class="btn btn-outline btn-sm" onclick="openGroupMembersModal(${gid}, '${esc(g.name)}')">👥 Members</button>
    </div>
  `;
  await loadGroupMessages(gid);
  state.chatPollTimer = setInterval(() => loadGroupMessages(gid, true), 3000);
}

let lastGroupMsgSig = "";
let knownGroupMsgIds = new Set();

async function loadGroupMessages(gid, silent = false) {
  const box = document.getElementById("chat-messages");
  if (!box || activeGroupId !== gid) return;
  const data = await api(`/api/groups/${gid}/messages`);
  const gMsgs = data.messages || [];
  const sig = `${gid}|${gMsgs.map((m) => `${m.id}:${m.content}:${m.attachment_path}`).join("||")}`;
  if (silent && sig === lastGroupMsgSig && box.dataset.loadedSig === sig) {
    return;
  }
  const wasAtBottom = box.scrollHeight - box.scrollTop - box.clientHeight < 80;
  const isFirstLoad = !silent || box.dataset.sigGroup !== String(gid);
  if (isFirstLoad) knownGroupMsgIds = new Set();
  lastGroupMsgSig = sig;
  box.dataset.loadedSig = sig;
  box.dataset.sigGroup = String(gid);

  box.innerHTML = gMsgs
    .map((m) => {
      const isNew = !isFirstLoad && !knownGroupMsgIds.has(m.id);
      knownGroupMsgIds.add(m.id);
      const isMe = m.sender_id === state.user.id;
      const isCall = m.msg_type === "call";
      let attach = "";
      if (isCall && m.attachment_path) {
        attach = `<div class="meeting-card-actions">${GOOGLE_MEET_BTN_HTML}</div>`;
      } else if (m.attachment_path && m.msg_type === "image") {
        attach = `<img class="msg-img" src="${esc(m.attachment_path)}" />`;
      } else if (m.attachment_path && m.msg_type === "video") {
        attach = `<video class="msg-video" controls src="${esc(m.attachment_path)}"></video>`;
      } else if (m.attachment_path && m.msg_type === "voice") {
        attach = `<audio controls preload="metadata" src="${esc(m.attachment_path)}" style="max-width:240px;height:34px"></audio>`;
      } else if (m.attachment_path) {
        attach = `<a class="msg-doc" href="${esc(m.attachment_path)}" target="_blank" download>📄 ${esc(m.attachment_name || "File")}</a>`;
      }
      return `
        <div class="msg-row ${isCall ? "center" : isMe ? "me" : "peer"}${isNew ? " msg-new" : ""}">
          <div class="msg-bubble ${isCall ? "msg-call" : isMe ? "msg-me" : "msg-peer"}">
            ${!isMe && !isCall ? `<strong style="display:block;font-size:11px;color:var(--primary)">${esc(m.sender_name)}</strong>` : ""}
            <div>${esc(m.content)}</div>
            ${attach}
            <div class="msg-meta"><span>${esc((m.created_at || "").slice(11, 16) || "")}</span></div>
          </div>
        </div>`;
    })
    .join("");
  if (!silent || wasAtBottom) box.scrollTop = box.scrollHeight;
}

async function startGroupCall(gid, name) {
  const res = await api(`/api/groups/${gid}/call`, { method: "POST" });
  openMeetingOverlay({
    embedUrl: res.call_room_url,
    shareUrl: window.location.origin + res.meeting_page_url,
    title: `${name} — Group Call`,
    meetingId: res.meeting_id,
    roomName: res.room_name,
  });
  await loadGroupMessages(gid);
}

async function openGroupMembersModal(gid, name) {
  const data = await api(`/api/groups/${gid}/members`);
  const isAdmin = data.my_role === "admin";
  openModal(
    `${name} — Members (${data.members.length})`,
    `
    <div class="stack" style="gap:8px;margin-bottom:14px">
      ${data.members
        .map(
          (m) => `
        <div class="between" style="padding:8px;border:1px solid var(--border);border-radius:10px">
          <div class="row">
            <div class="avatar sm" style="background:${esc(m.avatar_color)}">${esc(initials(m.name))}</div>
            <div><strong>${esc(m.name)}</strong><div class="small muted">${esc(m.college || "")}</div></div>
          </div>
          <div class="row">
            <span class="group-badge">${esc(m.role)}</span>
            ${isAdmin && m.user_id !== state.user.id ? `<button class="btn btn-danger btn-sm" onclick="removeGrpMember(${gid}, ${m.user_id}, '${esc(name)}')">Remove</button>` : ""}
          </div>
        </div>`
        )
        .join("")}
    </div>
    ${
      isAdmin && data.available_users.length
        ? `<form class="row" style="margin-bottom:12px" onsubmit="addGrpMember(event, ${gid}, '${esc(name)}')">
             <select id="add-grp-uid" style="flex:1;padding:8px;border-radius:8px;border:1px solid var(--border)">
               ${data.available_users.map((u) => `<option value="${u.id}">${esc(u.name)}</option>`).join("")}
             </select>
             <button type="submit" class="btn btn-primary btn-sm">+ Add</button>
           </form>`
        : ""
    }
    <button class="btn btn-danger btn-sm btn-block" onclick="leaveGrp(${gid})">Leave Group</button>`
  );
}

async function addGrpMember(e, gid, name) {
  e.preventDefault();
  const uid = Number(document.getElementById("add-grp-uid").value);
  await api(`/api/groups/${gid}/members`, { method: "POST", body: { user_id: uid } });
  toast("Member added!", "success");
  openGroupMembersModal(gid, name);
}

async function removeGrpMember(gid, uid, name) {
  await api(`/api/groups/${gid}/members/${uid}`, { method: "DELETE" });
  toast("Member removed.", "success");
  openGroupMembersModal(gid, name);
}

async function leaveGrp(gid) {
  await api(`/api/groups/${gid}/leave`, { method: "POST" });
  closeModal();
  activeGroupId = null;
  toast("Left study group.");
  renderChat(document.getElementById("view-container"));
}

// ---------- Phase 2: 24-Hour Status Updates ----------

function openPostStatusModal() {
  openModal(
    "Post 24-Hour Status Update",
    `
    <form onsubmit="submitStatus(event)">
      <div class="form-group">
        <label>Status Text</label>
        <textarea id="st-text" rows="3" placeholder="Share what you're learning or hosting today..." maxlength="300"></textarea>
      </div>
      <div class="form-group">
        <label>Or Attach Photo / Video (Optional)</label>
        <input id="st-file" type="file" accept="image/*,video/*" />
      </div>
      <div class="form-row">
        <div class="form-group">
          <label>Card Color</label>
          <select id="st-color">
            <option value="#6D28D9">Royal Purple</option>
            <option value="#9333EA">Lavender Violet</option>
            <option value="#0D9488">SkillSwap Teal</option>
            <option value="#EC4899">Vibrant Pink</option>
          </select>
        </div>
        <div class="form-group">
          <label>Who Can See This?</label>
          <select id="st-vis">
            <option value="all">All SkillSwap Members</option>
            <option value="matches">Only Accepted Matches</option>
          </select>
        </div>
      </div>
      <button type="submit" class="btn btn-primary btn-block">Post Status (Auto-expires in 24h)</button>
    </form>`
  );
}

async function submitStatus(e) {
  e.preventDefault();
  const fd = new FormData();
  fd.append("content", document.getElementById("st-text").value.trim());
  fd.append("bg_color", document.getElementById("st-color").value);
  fd.append("visibility", document.getElementById("st-vis").value);
  const f = document.getElementById("st-file").files[0];
  if (f) fd.append("file", f);
  try {
    await api("/api/status", { method: "POST", body: fd });
    closeModal();
    toast("Status posted! Auto-removes after 24 hours.", "success");
    const st = await api("/api/status");
    statusesCache = st.statuses || [];
    const strip = document.getElementById("status-strip");
    if (strip) strip.innerHTML = renderStatusStripHtml(statusesCache);
  } catch (err) {
    toast(err.message, "error");
  }
}

function openStatusViewer(statusId) {
  const s = statusesCache.find((x) => x.id === statusId);
  if (!s) return;
  let body = "";
  if (s.status_type === "image" && s.media_path) {
    body = `<img src="${esc(s.media_path)}" style="max-width:100%;max-height:360px;border-radius:14px;display:block;margin:0 auto 10px" /><p style="text-align:center;margin:0">${esc(s.content)}</p>`;
  } else if (s.status_type === "video" && s.media_path) {
    body = `<video controls autoplay src="${esc(s.media_path)}" style="max-width:100%;max-height:360px;border-radius:14px;display:block;margin:0 auto 10px"></video><p style="text-align:center;margin:0">${esc(s.content)}</p>`;
  } else {
    body = `<div class="status-viewer-box" style="background:${esc(s.bg_color || "#6D28D9")}">${esc(s.content)}</div>`;
  }
  openModal(
    `${s.user_name}'s Status`,
    `
    ${body}
    <div class="between small muted" style="margin-top:14px">
      <span>Visibility: ${s.visibility === "matches" ? "Matches Only" : "Everyone"} • Expires in 24h</span>
      ${s.user_id === state.user.id ? `<button class="btn btn-danger btn-sm" onclick="deleteMyStatus(${s.id})">Delete Status</button>` : ""}
    </div>`
  );
}

async function deleteMyStatus(id) {
  await api(`/api/status/${id}`, { method: "DELETE" });
  closeModal();
  toast("Status deleted.", "success");
  const st = await api("/api/status");
  statusesCache = st.statuses || [];
  const strip = document.getElementById("status-strip");
  if (strip) strip.innerHTML = renderStatusStripHtml(statusesCache);
}

let lastChatMsgSig = "";
let knownChatMsgIds = new Set();

async function loadChatMessages(reqId, silent = false) {
  const box = document.getElementById("chat-messages");
  if (!box) return;
  if (silent && Array.from(box.querySelectorAll("audio")).some((a) => !a.paused && !a.ended)) {
    return;
  }
  try {
    const qs = chatStarredOnly ? "?starred=1" : "";
    const data = await api(`/api/chats/${reqId}/messages${qs}`);

    // Update live Online / Last-seen / Typing indicator in header (text only, no blink)
    const statusEl = document.getElementById("peer-status-label");
    if (statusEl) {
      const nextStatusTxt = data.peer_typing ? "typing..." : data.peer_online ? "● Online" : data.peer_last_seen || "";
      const nextStatusCls = "peer-status-text " + (data.peer_typing ? "typing" : data.peer_online ? "online" : "");
      if (statusEl.textContent !== nextStatusTxt) statusEl.textContent = nextStatusTxt;
      if (statusEl.className !== nextStatusCls) statusEl.className = nextStatusCls;
    }

    // Update pinned message banner only when changed
    const pinBar = document.getElementById("pinned-banner");
    if (pinBar) {
      const pinKey = data.pinned_message ? `${data.pinned_message.id}:${data.pinned_message.content}` : "";
      if (pinBar.dataset.pinKey !== pinKey) {
        pinBar.dataset.pinKey = pinKey;
        if (data.pinned_message) {
          pinBar.innerHTML = `<span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">📌 <strong>Pinned:</strong> ${esc(data.pinned_message.content)}</span><button type="button" class="icon-btn" style="width:24px;height:24px" title="Unpin" onclick="pinMsg(${reqId}, ${data.pinned_message.id})">✕</button>`;
          pinBar.classList.remove("hidden");
        } else {
          pinBar.classList.add("hidden");
        }
      }
    }

    let msgs = data.messages || [];
    if (chatSearchQuery) {
      msgs = msgs.filter((m) => (m.content || "").toLowerCase().includes(chatSearchQuery));
    }

    // Skip full DOM rebuild on silent polls if nothing actually changed (prevents blinking & scroll/audio reset)
    const sig = `${reqId}|${chatStarredOnly ? 1 : 0}|${chatSearchQuery}|` +
      msgs.map((m) => `${m.id}:${m.is_read}:${m.delivered_at || ""}:${m.is_edited}:${m.is_pinned}:${m.is_starred}:${m.msg_type}:${m.content}:${JSON.stringify(m.reactions || {})}`).join("||");
    if (silent && sig === lastChatMsgSig && box.dataset.loadedSig === sig) {
      return;
    }
    const isSameThread = box.dataset.sigReq === String(reqId);
    const animateNewOnly = silent && isSameThread;
    if (!isSameThread) knownChatMsgIds = new Set();
    lastChatMsgSig = sig;
    box.dataset.loadedSig = sig;
    box.dataset.sigReq = String(reqId);

    const wasAtBottom = box.scrollHeight - box.scrollTop - box.clientHeight < 70;
    box.innerHTML = msgs.length
      ? msgs
          .map((m) => {
            const isMe = m.sender_id === state.user.id;
            const isCenter = m.msg_type === "session" || m.msg_type === "call";
            const isDeleted = m.attachment_name === "deleted";
            const rowCls = isCenter ? "center" : isMe ? "me" : "peer";
            const cls = m.msg_type === "session" ? "msg-session" : m.msg_type === "call" ? "msg-call" : isMe ? "msg-me" : "msg-peer";

            let attach = "";
            if (m.msg_type === "voice" && m.attachment_path) {
              attach = `
                <div class="voice-msg-wrap">
                  <div class="voice-msg-head">
                    <span class="small" style="font-weight:600">🎙️ ${esc(m.content || "Voice message")}</span>
                    ${isMe ? `<button type="button" class="voice-del-btn" title="Delete for everyone" onclick="deleteAudioForEveryone(${reqId}, ${m.id})">🗑️ Delete</button>` : ""}
                  </div>
                  <audio controls preload="metadata" src="${esc(m.attachment_path)}"></audio>
                </div>`;
            } else if (m.msg_type === "call" && (m.attachment_name === "google_meet" || m.attachment_name === "instant_meet")) {
              attach = renderGoogleMeetCardHtml(m);
            } else if (m.msg_type === "call") {
              attach = `<div class="meeting-card-actions">${GOOGLE_MEET_BTN_HTML}</div>`;
            } else if (m.attachment_path && m.msg_type === "image") {
              attach = `<img class="msg-img" src="${esc(m.attachment_path)}" alt="${esc(m.attachment_name)}" />`;
            } else if (m.attachment_path && m.msg_type === "video") {
              attach = `<video class="msg-video" controls src="${esc(m.attachment_path)}"></video>`;
            } else if (m.attachment_path) {
              attach = `<a class="msg-doc" href="${esc(m.attachment_path)}" target="_blank" download>📄 ${esc(m.attachment_name || "Download")}</a>`;
            }

            const tickHtml = isMe && !isCenter
              ? m.is_read
                ? `<span class="tick tick-read" title="Read">✓✓</span>`
                : m.delivered_at
                ? `<span class="tick" title="Delivered">✓✓</span>`
                : `<span class="tick" title="Sent">✓</span>`
              : "";

            const reactionsHtml = m.reactions && Object.keys(m.reactions).length
              ? `<div class="reaction-strip">${Object.entries(m.reactions)
                  .map(([em, users]) => {
                    const mine = Array.isArray(users) && users.includes(state.user.id);
                    return `<button type="button" class="reaction-pill ${mine ? "mine" : ""}" onclick="reactToMsg(${reqId}, ${m.id}, '${em}')">${em} ${users.length}</button>`;
                  })
                  .join("")}</div>`
              : "";

            const replyHtml = m.reply_preview
              ? `<div class="reply-quote"><strong>${esc(m.reply_preview.sender_name)}</strong>${esc(m.reply_preview.content || "Attachment")}</div>`
              : "";

            const actionsHtml = !isDeleted && !isCenter
              ? `<div class="msg-actions">
                  <button type="button" class="msg-act-btn" title="Like" onclick="reactToMsg(${reqId}, ${m.id}, '👍')">👍</button>
                  <button type="button" class="msg-act-btn" title="Love" onclick="reactToMsg(${reqId}, ${m.id}, '❤️')">❤️</button>
                  <button type="button" class="msg-act-btn" title="Reply" onclick='setReplyTo(${m.id}, ${JSON.stringify(m.sender_name)}, ${JSON.stringify((m.content || "").slice(0, 60))})'>↩</button>
                  <button type="button" class="msg-act-btn" title="Copy" onclick='navigator.clipboard?.writeText(${JSON.stringify(m.content || "")});toast("Copied!","success")'>📋</button>
                  <button type="button" class="msg-act-btn" title="Star" onclick="starMsg(${reqId}, ${m.id})">${m.is_starred ? "🌟" : "⭐"}</button>
                  <button type="button" class="msg-act-btn" title="Pin" onclick="pinMsg(${reqId}, ${m.id})">📌</button>
                  <button type="button" class="msg-act-btn" title="Forward" onclick="openForwardModal(${reqId}, ${m.id})">↗</button>
                  ${isMe && m.msg_type === "text" ? `<button type="button" class="msg-act-btn" title="Edit" onclick='startEditMsg(${m.id}, ${JSON.stringify(m.content || "")})'>✏️</button>` : ""}
                  ${isMe ? `<button type="button" class="msg-act-btn" title="Delete for everyone" onclick="deleteAudioForEveryone(${reqId}, ${m.id})">🗑️</button>` : ""}
                </div>`
              : "";

            const isNewBubble = animateNewOnly && !knownChatMsgIds.has(m.id);
            knownChatMsgIds.add(m.id);
            const isMeetInvite = m.msg_type === "call" && (m.attachment_name === "google_meet" || m.attachment_name === "instant_meet");
            if (isNewBubble && !isMe && isMeetInvite) {
              toast(`${m.sender_name || "Your peer"} invited you to a live meeting!`, "success");
            }
            const isGoogleMeetCard = isMeetInvite && !isDeleted;

            return `
            <div class="msg-row ${rowCls}${isNewBubble ? " msg-new" : ""}">
              ${
                isGoogleMeetCard
                  ? `${attach}`
                  : `<div class="msg-bubble ${cls} ${isDeleted ? "msg-deleted" : ""}">
                ${m.is_forwarded ? `<span class="msg-forwarded">↗ Forwarded</span>` : ""}
                ${replyHtml}
                ${m.msg_type === "voice" ? attach : `<div>${m.msg_type === "call" ? "🎥 " : ""}${esc(m.content)}</div>${attach}`}
                <div class="msg-meta">
                  ${m.is_pinned ? `<span title="Pinned">📌</span>` : ""}
                  ${m.is_starred ? `<span class="msg-star" title="Starred">⭐</span>` : ""}
                  ${m.is_edited ? `<span>edited</span>` : ""}
                  <span>${esc((m.created_at || "").slice(11, 16) || "")}</span>
                  ${tickHtml}
                </div>
              </div>`
              }
              ${reactionsHtml}
              ${actionsHtml}
            </div>`;
          })
          .join("")
      : `<div class="empty-state">${chatStarredOnly ? "No starred messages yet ⭐" : "No messages found."}</div>`;

    if (!silent || wasAtBottom) box.scrollTop = box.scrollHeight;
  } catch {}
}

async function deleteAudioForEveryone(reqId, msgId) {
  if (!confirm("Delete this message for everyone? Any attached audio/file will be permanently removed for both users.")) {
    return;
  }
  try {
    await api(`/api/chats/${reqId}/messages/${msgId}`, { method: "DELETE" });
    toast("Deleted for everyone! 🗑️", "success");
    await loadChatMessages(reqId);
  } catch (err) {
    toast(err.message, "error");
  }
}

let voiceRecorder = null;
let voiceChunks = [];
let voiceStream = null;
let voiceTimer = null;
let voiceSeconds = 0;
let voiceCancelled = false;

function formatRecTime(sec) {
  const m = Math.floor(sec / 60);
  const s = String(sec % 60).padStart(2, "0");
  return `${m}:${s}`;
}

async function toggleVoiceRecording() {
  if (voiceRecorder && voiceRecorder.state === "recording") {
    voiceCancelled = false;
    voiceRecorder.stop();
    return;
  }
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || typeof MediaRecorder === "undefined") {
    toast("Voice recording isn't supported in this browser. Attach an audio file using 📎 instead!", "error");
    return;
  }
  if (!state.activeChatId) return;

  try {
    voiceStream = await navigator.mediaDevices.getUserMedia({ audio: true });
    voiceChunks = [];
    voiceSeconds = 0;
    voiceCancelled = false;

    let mimeType = "";
    if (MediaRecorder.isTypeSupported("audio/webm;codecs=opus")) mimeType = "audio/webm;codecs=opus";
    else if (MediaRecorder.isTypeSupported("audio/webm")) mimeType = "audio/webm";
    else if (MediaRecorder.isTypeSupported("audio/mp4")) mimeType = "audio/mp4";

    voiceRecorder = mimeType ? new MediaRecorder(voiceStream, { mimeType }) : new MediaRecorder(voiceStream);
    voiceRecorder.ondataavailable = (ev) => {
      if (ev.data && ev.data.size > 0) voiceChunks.push(ev.data);
    };
    voiceRecorder.onstop = async () => {
      const dur = formatRecTime(Math.max(1, voiceSeconds));
      const finalMime = voiceRecorder?.mimeType || mimeType || "audio/webm";
      const ext = finalMime.includes("mp4") ? "m4a" : finalMime.includes("ogg") ? "ogg" : "webm";
      cleanupVoiceUI();
      if (voiceCancelled || !voiceChunks.length) return;
      const blob = new Blob(voiceChunks, { type: finalMime });
      const fd = new FormData();
      fd.append("file", blob, `voice_${Date.now()}.${ext}`);
      fd.append("msg_type", "voice");
      fd.append("content", `Voice message (${dur})`);
      try {
        if (activeGroupId) {
          await api(`/api/groups/${activeGroupId}/messages`, { method: "POST", body: fd });
          toast("Voice message sent to group! 🎙️", "success");
          await loadGroupMessages(activeGroupId);
        } else {
          if (chatReplyTo) fd.append("reply_to_id", chatReplyTo.id);
          await api(`/api/chats/${state.activeChatId}/messages`, { method: "POST", body: fd });
          clearReplyOrEdit();
          toast("Voice message sent! 🎙️", "success");
          await loadChatMessages(state.activeChatId);
        }
      } catch (err) {
        toast(err.message, "error");
      }
    };

    voiceRecorder.start();
    document.getElementById("chat-input")?.classList.add("hidden");
    document.getElementById("voice-rec-bar")?.classList.remove("hidden");
    const recBtn = document.getElementById("voice-rec-btn");
    if (recBtn) { recBtn.textContent = "⏹️"; recBtn.title = "Stop & send voice message"; }
    const sendBtn = document.getElementById("chat-send-btn");
    if (sendBtn) sendBtn.textContent = "Send Voice";
    const tEl = document.getElementById("rec-timer");
    if (tEl) tEl.textContent = "0:00";
    voiceTimer = setInterval(() => {
      voiceSeconds++;
      if (tEl) tEl.textContent = formatRecTime(voiceSeconds);
      if (voiceSeconds >= 180) {
        voiceCancelled = false;
        voiceRecorder?.stop();
      }
    }, 1000);
  } catch (err) {
    cleanupVoiceUI();
    toast("Microphone permission denied. Please allow mic access to send voice messages!", "error");
  }
}

function cancelVoiceRecording(silent = false) {
  voiceCancelled = true;
  if (voiceRecorder && voiceRecorder.state === "recording") {
    try { voiceRecorder.stop(); } catch {}
  } else {
    cleanupVoiceUI();
  }
  if (!silent) toast("Recording cancelled.");
}

function cleanupVoiceUI() {
  if (voiceTimer) { clearInterval(voiceTimer); voiceTimer = null; }
  if (voiceStream) {
    voiceStream.getTracks().forEach((t) => t.stop());
    voiceStream = null;
  }
  voiceRecorder = null;
  document.getElementById("chat-input")?.classList.remove("hidden");
  document.getElementById("voice-rec-bar")?.classList.add("hidden");
  const recBtn = document.getElementById("voice-rec-btn");
  if (recBtn) { recBtn.textContent = "🎙️"; recBtn.title = "Record voice message"; }
  const sendBtn = document.getElementById("chat-send-btn");
  if (sendBtn) sendBtn.textContent = "Send";
}

async function sendChatMessage(e) {
  e.preventDefault();
  document.getElementById("emoji-popover")?.classList.add("hidden");
  if (voiceRecorder && voiceRecorder.state === "recording") {
    voiceCancelled = false;
    voiceRecorder.stop();
    return;
  }
  const input = document.getElementById("chat-input");
  const content = input.value.trim();
  if (!content) return;
  input.value = "";
  try {
    if (activeGroupId) {
      await api(`/api/groups/${activeGroupId}/messages`, { method: "POST", body: { content } });
      await loadGroupMessages(activeGroupId);
      return;
    }
    if (!state.activeChatId) return;
    if (chatEditingId) {
      await api(`/api/chats/${state.activeChatId}/messages/${chatEditingId}`, {
        method: "PUT",
        body: { content },
      });
      toast("Message edited! ✏️", "success");
    } else {
      const body = { content };
      if (chatReplyTo) body.reply_to_id = chatReplyTo.id;
      await api(`/api/chats/${state.activeChatId}/messages`, {
        method: "POST",
        body,
      });
    }
    clearReplyOrEdit();
    await loadChatMessages(state.activeChatId);
  } catch (err) {
    toast(err.message, "error");
  }
}

let activeMeetingTimer = null;
let activeMeetingShareUrl = "";
let activeJitsiApi = null;
let activeIsSharing = false;

function updateOverlayShareBtn(sharing) {
  activeIsSharing = Boolean(sharing);
  const btn = document.getElementById("overlay-share-btn");
  if (!btn) return;
  btn.classList.toggle("active", activeIsSharing);
  btn.innerHTML = activeIsSharing ? "🛑 Stop Sharing" : "🖥️ Share Screen";
}

function toggleOverlayScreenShare() {
  if (activeJitsiApi) {
    try {
      activeJitsiApi.executeCommand("toggleShareScreen");
      toast(activeIsSharing ? "Stopping screen share..." : "Pick a tab, window, or full screen to share!");
      return;
    } catch {}
  }
  toast("Tap the Share Screen button in the meeting toolbar (or Full Window ↗).");
}

function openMeetingOverlay({ embedUrl, shareUrl, title, meetingId, roomName = "", audioOnly = false, autoShare = false }) {
  const overlay = document.getElementById("meeting-overlay");
  const mount = document.getElementById("meeting-jitsi-mount");
  document.getElementById("meeting-overlay-title").textContent = title || "SkillSwap Live Meeting";
  document.getElementById("meeting-overlay-id").textContent = meetingId || "Live Room";
  activeMeetingShareUrl = shareUrl || embedUrl;
  document.getElementById("meeting-popout").href = activeMeetingShareUrl;
  document.getElementById("meeting-fallback-link").href = activeMeetingShareUrl;
  updateOverlayShareBtn(false);

  if (activeJitsiApi) { try { activeJitsiApi.dispose(); } catch {} activeJitsiApi = null; }
  mount.innerHTML = "";

  const meetingHost = (embedUrl.includes("meet.jit.si") && !embedUrl.includes("meet.ffmuc.net")) ? "meet.jit.si" : "meet.ffmuc.net";
  const derivedRoom = roomName || (embedUrl.split(`${meetingHost}/`)[1] || "").split("#")[0];
  if (window.JitsiMeetExternalAPI && derivedRoom) {
    try {
      activeJitsiApi = new window.JitsiMeetExternalAPI(meetingHost, {
        roomName: derivedRoom,
        parentNode: mount,
        width: "100%",
        height: "100%",
        configOverwrite: {
          prejoinPageEnabled: false,
          disableDeepLinking: true,
          startWithVideoMuted: audioOnly,
          startScreenSharing: autoShare,
        },
        interfaceConfigOverwrite: {
          SHOW_JITSI_WATERMARK: false,
          SHOW_BRAND_WATERMARK: false,
        },
      });
      activeJitsiApi.addEventListener("screenSharingStatusChanged", (ev) => {
        updateOverlayShareBtn(ev && ev.on);
      });
      if (autoShare) {
        activeJitsiApi.addEventListener("videoConferenceJoined", () => {
          setTimeout(() => {
            try { activeJitsiApi?.executeCommand("toggleShareScreen"); } catch {}
          }, 800);
        });
      }
    } catch {
      mount.innerHTML = `<iframe src="${esc(embedUrl)}" allow="camera; microphone; display-capture; fullscreen; autoplay; clipboard-write; speaker-selection" allowfullscreen style="width:100%;height:100%;border:0;display:block"></iframe>`;
    }
  } else {
    mount.innerHTML = `<iframe src="${esc(embedUrl)}" allow="camera; microphone; display-capture; fullscreen; autoplay; clipboard-write; speaker-selection" allowfullscreen style="width:100%;height:100%;border:0;display:block"></iframe>`;
  }

  overlay.classList.remove("hidden");

  if (activeMeetingTimer) clearInterval(activeMeetingTimer);
  let sec = 0;
  const tEl = document.getElementById("meeting-timer");
  tEl.textContent = "00:00";
  activeMeetingTimer = setInterval(() => {
    sec++;
    const h = Math.floor(sec / 3600);
    const m = String(Math.floor((sec % 3600) / 60)).padStart(2, "0");
    const s = String(sec % 60).padStart(2, "0");
    tEl.textContent = h > 0 ? `${h}:${m}:${s}` : `${m}:${s}`;
  }, 1000);
}

function openMeetingOverlayFromPath(path, title) {
  const cleanPath = String(path || "");
  if (cleanPath.startsWith("/meeting/")) {
    const roomPart = cleanPath.split("/meeting/")[1].split("?")[0];
    const isAudio = cleanPath.includes("audio=1");
    const autoShare = cleanPath.includes("share=1");
    const digits = roomPart.replace(/\D/g, "");
    const meetingId = digits.length >= 9 ? `${digits.slice(0, 3)} ${digits.slice(3, 6)} ${digits.slice(6, 9)}` : roomPart;
    const cfg = "config.prejoinPageEnabled=false&interfaceConfig.SHOW_JITSI_WATERMARK=false&interfaceConfig.SHOW_BRAND_WATERMARK=false&config.disableDeepLinking=true" + (isAudio ? "&config.startWithVideoMuted=true" : "") + (autoShare ? "&config.startScreenSharing=true" : "");
    openMeetingOverlay({
      embedUrl: `https://meet.ffmuc.net/${roomPart}#${cfg}`,
      shareUrl: window.location.origin + cleanPath,
      title: title || "SkillSwap Live Lesson",
      meetingId,
      roomName: roomPart,
      audioOnly: isAudio,
      autoShare: false, // Joining peer watches instead of auto-prompting share
    });
  } else {
    window.open(cleanPath, "_blank", "noopener");
  }
}

function copyActiveMeetingLink() {
  if (!activeMeetingShareUrl) return;
  navigator.clipboard?.writeText(activeMeetingShareUrl);
  toast("Meeting invite link copied!", "success");
}

function leaveMeetingOverlay() {
  const overlay = document.getElementById("meeting-overlay");
  if (activeJitsiApi) { try { activeJitsiApi.dispose(); } catch {} activeJitsiApi = null; }
  const mount = document.getElementById("meeting-jitsi-mount");
  if (mount) mount.innerHTML = "";
  updateOverlayShareBtn(false);
  overlay.classList.add("hidden");
  if (activeMeetingTimer) {
    clearInterval(activeMeetingTimer);
    activeMeetingTimer = null;
  }
}

function openCallModal(requestId, peerName, peerPhone, roomUrl, skillName, meetingId = "", pageUrl = "") {
  const safeDigits = String(peerPhone || "").replace(/[^\d+]/g, "");
  const shownId = meetingId || `SS-${requestId}`;

  openModal(
    `Meet & Share Screen with ${peerName}`,
    `
    <div class="call-option-card" style="background:linear-gradient(135deg,#f0fdfa 0%,#eef2ff 100%);border-color:#99f6e4">
      <div class="between" style="margin-bottom:6px">
        <strong>🖥️ Share Screen (Like WhatsApp)</strong>
        <span class="chip chip-mutual">1-Tap • Live</span>
      </div>
      <div class="small muted" style="margin-bottom:8px">Share your code editor, slides, Figma, or browser tab live while talking — and post a <strong>Join Screen Share</strong> card in chat!</div>
      <button type="button" class="btn btn-teal btn-block" onclick="logLessonCall(${requestId}, 'screenshare', '${esc(skillName)}', '')">🖥️ Share Screen Now</button>
    </div>

    <div class="call-option-card" style="background:linear-gradient(135deg,#eef2ff 0%,#f0fdfa 100%);border-color:#c7d2fe">
      <div class="between" style="margin-bottom:6px">
        <strong>🎥 Zoom-Style Video Meeting (Inside SkillSwap)</strong>
        <span class="chip chip-teach">HD • Chat</span>
      </div>
      <div class="small muted" style="margin-bottom:8px">Meeting ID: <strong>${esc(shownId)}</strong> &bull; Video, Audio, Screen Sharing, Raise Hand, Chat &amp; Live Timer — zero signup needed!</div>
      <div class="row" style="gap:8px">
        <button type="button" class="btn btn-primary" style="flex:1" onclick="logLessonCall(${requestId}, 'video', '${esc(skillName)}', '')">🎥 Start Video Meeting</button>
        <button type="button" class="btn btn-outline btn-sm" onclick="logLessonCall(${requestId}, 'audio', '${esc(skillName)}', '')">🎧 Audio Only</button>
      </div>
    </div>

    <div class="call-option-card">
      <div class="between" style="margin-bottom:6px">
        <strong>🔗 Share Your Own Zoom / Google Meet Link</strong>
        <a class="small" href="https://meet.google.com/new" target="_blank" rel="noopener" style="color:var(--primary);font-weight:600">New Google Meet ↗</a>
      </div>
      <form class="row" style="gap:6px" onsubmit="event.preventDefault();const u=document.getElementById('custom-meet-url').value.trim();if(u)logLessonCall(${requestId}, 'custom', '${esc(skillName)}', u)">
        <input id="custom-meet-url" type="url" placeholder="https://zoom.us/j/... or https://meet.google.com/..." required style="flex:1;padding:8px 10px;border-radius:9px;border:1px solid var(--border);font-size:12.5px" />
        <button type="submit" class="btn btn-outline btn-sm">Share</button>
      </form>
    </div>

    <div class="call-option-card">
      <div class="between" style="margin-bottom:6px">
        <strong>📱 Direct Phone Call</strong>
        <span class="chip ${safeDigits ? "chip-mutual" : "chip-gray"}">${safeDigits ? "Number Shared" : "Not Shared"}</span>
      </div>
      ${
        safeDigits
          ? `<div class="between">
               <strong style="font-size:15px">${esc(peerPhone)}</strong>
               <div class="row" style="gap:6px">
                 <a class="btn btn-teal btn-sm" href="tel:${esc(safeDigits)}" onclick="logLessonCall(${requestId}, 'phone', '${esc(skillName)}', '')">📞 Dial</a>
                 <button type="button" class="btn btn-outline btn-sm" onclick="navigator.clipboard?.writeText('${esc(safeDigits)}');toast('Phone number copied!','success')">Copy</button>
               </div>
             </div>`
          : `<p class="small muted" style="margin:0">${esc(peerName)} hasn't shared a phone number yet. Use the Video Meeting above!</p>`
      }
    </div>

    <div class="between">
      <span class="small muted">An invite card with a <strong>Join Meeting</strong> button posts automatically in chat.</span>
      <button class="btn btn-outline btn-sm" onclick="closeModal()">Close</button>
    </div>
  `
  );
}

async function logLessonCall(requestId, callType, skillName, customUrl) {
  try {
    const body = { call_type: callType, skill_name: skillName };
    if (callType === "custom") body.custom_url = customUrl;
    const res = await api(`/api/chats/${requestId}/call`, {
      method: "POST",
      body,
    });
    closeModal();
    if (callType === "video" || callType === "audio" || callType === "screenshare") {
      const shareUrl = window.location.origin + (res.meeting_page_url || "");
      openMeetingOverlay({
        embedUrl: res.call_room_url,
        shareUrl,
        title: callType === "screenshare" ? `${skillName} — Screen Share` : `${skillName} — Live Lesson`,
        meetingId: res.meeting_id,
        roomName: res.room_name || "",
        audioOnly: callType === "audio",
        autoShare: callType === "screenshare",
      });
      toast(callType === "screenshare" ? "Screen share room started & invite posted in chat! 🖥️" : "Zoom-style meeting started & invite posted in chat! 🎥", "success");
    } else if (callType === "custom") {
      window.open(customUrl, "_blank", "noopener");
      toast("Meeting link shared in chat! 🔗", "success");
    } else {
      toast("Phone call logged in chat!", "success");
    }
    if (state.view === "chat") await loadChatMessages(requestId);
  } catch (err) {
    toast(err.message, "error");
  }
}

async function uploadChatFile() {
  const fileInput = document.getElementById("chat-file");
  const file = fileInput.files[0];
  if (!file || (!state.activeChatId && !activeGroupId)) return;
  const fd = new FormData();
  fd.append("file", file);
  fd.append("content", `Shared file: ${file.name}`);
  try {
    if (activeGroupId) {
      await api(`/api/groups/${activeGroupId}/messages`, { method: "POST", body: fd });
      toast("File shared in group!", "success");
      fileInput.value = "";
      await loadGroupMessages(activeGroupId);
    } else {
      await api(`/api/chats/${state.activeChatId}/messages`, { method: "POST", body: fd });
      toast("File shared!", "success");
      fileInput.value = "";
      await loadChatMessages(state.activeChatId);
    }
  } catch (err) {
    toast(err.message, "error");
  }
}

// ---------- VIEW: SESSIONS ----------

async function renderSessions(container) {
  const data = await api("/api/sessions");
  const sessions = data.sessions || [];
  const upcoming = sessions.filter((s) => s.status === "scheduled");
  const past = sessions.filter((s) => s.status !== "scheduled");

  const renderCard = (s) => {
    const isTeacher = s.teacher_id === state.user.id;
    const peerId = isTeacher ? s.learner_id : s.teacher_id;
    const peerName = isTeacher ? s.learner_name : s.teacher_name;
    return `
    <div class="card">
      <div class="between" style="align-items:flex-start">
        <div>
          <strong style="font-size:15.5px">${esc(s.title)}</strong>
          <div class="small muted">${esc(s.skill_name)} • ${isTeacher ? "You teach" : "You learn from"} <strong>${esc(peerName)}</strong></div>
        </div>
        <span class="chip ${s.status === "completed" ? "chip-mutual" : s.status === "cancelled" ? "chip-red" : "chip-amber"}">${esc(s.status.toUpperCase())}</span>
      </div>
      <div class="row small" style="margin:10px 0">
        <span>📅 ${esc(s.session_date)}</span>
        <span>⏰ ${esc(s.session_time)} (${s.duration_minutes} mins)</span>
        <span class="chip ${s.mode === "Online" ? "chip-learn" : s.mode === "Phone Call" ? "chip-mutual" : "chip-teach"}">${s.mode === "Phone Call" ? "📞 Phone Call" : esc(s.mode)}</span>
      </div>
      ${s.location_or_link ? `<div class="small muted" style="margin-bottom:8px">📍 ${s.location_or_link.startsWith("http") ? `<a href="${esc(s.location_or_link)}" target="_blank">${esc(s.location_or_link)}</a>` : esc(s.location_or_link)}</div>` : ""}
      ${s.notes ? `<p class="small" style="margin:0 0 10px;color:#334155">${esc(s.notes)}</p>` : ""}
      <div class="row">
        ${s.status === "scheduled" && (s.mode === "Phone Call" || s.mode === "Online") ? `<button class="btn btn-primary btn-sm" onclick="openCallModal(${s.request_id || 0}, '${esc(peerName)}', '${esc(isTeacher ? s.learner_phone || "" : s.teacher_phone || "")}', '${esc(s.location_or_link && s.location_or_link.startsWith("http") ? s.location_or_link : "")}', '${esc(s.skill_name)}')">📞 Call</button>` : ""}
        ${s.status === "scheduled" ? `<button class="btn btn-teal btn-sm" onclick="markSession(${s.id}, 'completed')">Mark Completed (+50 pts)</button><button class="btn btn-danger btn-sm" onclick="markSession(${s.id}, 'cancelled')">Cancel</button>` : ""}
        ${s.status === "completed" && !s.reviewed_by_me ? `<button class="btn btn-primary btn-sm" onclick="openReviewModal(${s.id}, ${peerId}, '${esc(peerName)}')">⭐ Rate Peer</button>` : ""}
        ${s.status === "completed" && s.reviewed_by_me ? `<span class="chip chip-gray">✓ Reviewed</span>` : ""}
      </div>
    </div>`;
  };

  container.innerHTML = `
    <div class="between" style="margin-bottom:16px">
      <div class="muted">Schedule learning sessions with your active swap partners.</div>
      <button class="btn btn-primary btn-sm" onclick="openQuickScheduleFromChats()">+ Schedule Session</button>
    </div>
    <h3 style="margin:0 0 10px">Upcoming (${upcoming.length})</h3>
    <div class="grid-2" style="margin-bottom:20px">
      ${upcoming.length ? upcoming.map(renderCard).join("") : `<div class="card empty-state">No upcoming sessions.</div>`}
    </div>
    <h3 style="margin:0 0 10px">Completed & Past (${past.length})</h3>
    <div class="grid-2">
      ${past.length ? past.map(renderCard).join("") : `<div class="card empty-state">No completed sessions yet.</div>`}
    </div>
  `;
}

async function openQuickScheduleFromChats() {
  const data = await api("/api/chats");
  if (!data.chats.length) {
    toast("Accept a swap request first so you have a partner to book with!", "error");
    return;
  }
  const c = data.chats[0];
  openScheduleModal(c.request_id, c.peer_id, c.peer_name, data.chats);
}

function openScheduleModal(requestId, peerId, peerName, chatOptions = null) {
  const defaultDate = new Date(Date.now() + 86400000 * 2).toISOString().slice(0, 10);
  openModal(
    `Schedule Learning Session`,
    `
    <form onsubmit="submitSession(event)">
      ${
        chatOptions
          ? `<div class="form-group"><label>Swap Partner</label>
             <select id="sess-partner" onchange="const [r,p]=this.value.split(':');document.getElementById('sess-req-id').value=r;document.getElementById('sess-peer-id').value=p;">
               ${chatOptions.map((c) => `<option value="${c.request_id}:${c.peer_id}">${esc(c.peer_name)}</option>`).join("")}
             </select></div>`
          : `<p class="small muted" style="margin-bottom:12px">Partner: <strong>${esc(peerName)}</strong></p>`
      }
      <input type="hidden" id="sess-req-id" value="${requestId}" />
      <input type="hidden" id="sess-peer-id" value="${peerId}" />
      <div class="form-row">
        <div class="form-group">
          <label>My Role</label>
          <select id="sess-role">
            <option value="teacher">I will Teach</option>
            <option value="learner">I will Learn</option>
          </select>
        </div>
        <div class="form-group">
          <label>Skill</label>
          <select id="sess-skill">
            ${state.skills.map((s) => `<option value="${s.id}">${esc(s.name)}</option>`).join("")}
          </select>
        </div>
      </div>
      <div class="form-group">
        <label>Session Title</label>
        <input id="sess-title" type="text" placeholder="e.g., Python Functions & Mini Project" required />
      </div>
      <div class="form-row">
        <div class="form-group"><label>Date</label><input id="sess-date" type="date" value="${defaultDate}" required /></div>
        <div class="form-group"><label>Time</label><input id="sess-time" type="time" value="18:00" required /></div>
      </div>
      <div class="form-row">
        <div class="form-group">
          <label>Duration</label>
          <select id="sess-duration">
            <option value="30">30 mins</option>
            <option value="60" selected>1 Hour</option>
            <option value="90">1.5 Hours</option>
            <option value="120">2 Hours</option>
          </select>
        </div>
        <div class="form-group">
          <label>Mode</label>
          <select id="sess-mode"><option>Online</option><option>Phone Call</option><option>Offline</option></select>
        </div>
      </div>
      <div class="form-group">
        <label>Meeting Link or Campus Room</label>
        <input id="sess-loc" type="text" placeholder="e.g., https://meet.jit.si/skillswap or Library Room 204" />
      </div>
      <div class="form-group">
        <label>Session Notes</label>
        <textarea id="sess-notes" rows="2" placeholder="Topics to cover..."></textarea>
      </div>
      <div class="between">
        <button type="button" class="btn btn-outline" onclick="closeModal()">Cancel</button>
        <button type="submit" class="btn btn-primary">Book Session</button>
      </div>
    </form>
  `
  );
}

async function submitSession(e) {
  e.preventDefault();
  const peerId = Number(document.getElementById("sess-peer-id").value);
  const role = document.getElementById("sess-role").value;
  const teacher_id = role === "teacher" ? state.user.id : peerId;
  const learner_id = role === "learner" ? state.user.id : peerId;
  try {
    await api("/api/sessions", {
      method: "POST",
      body: {
        request_id: Number(document.getElementById("sess-req-id").value) || null,
        teacher_id,
        learner_id,
        skill_id: Number(document.getElementById("sess-skill").value),
        title: document.getElementById("sess-title").value.trim(),
        session_date: document.getElementById("sess-date").value,
        session_time: document.getElementById("sess-time").value,
        duration_minutes: Number(document.getElementById("sess-duration").value),
        mode: document.getElementById("sess-mode").value,
        location_or_link: document.getElementById("sess-loc").value.trim(),
        notes: document.getElementById("sess-notes").value.trim(),
      },
    });
    closeModal();
    toast("Session booked! Shared in chat 📅", "success");
    if (state.view === "sessions") renderSessions(document.getElementById("view-container"));
    else if (state.view === "chat") loadChatMessages(state.activeChatId);
  } catch (err) {
    toast(err.message, "error");
  }
}

async function markSession(id, status) {
  try {
    const res = await api(`/api/sessions/${id}/status`, { method: "POST", body: { status } });
    if (status === "completed") {
      toast(`Session completed! +${res.points_awarded || 50} SkillSwap points 🎉`, "success");
      const me = await api("/api/auth/me");
      state.user = me.user;
      updateShellUser();
    } else {
      toast("Session cancelled.");
    }
    renderSessions(document.getElementById("view-container"));
  } catch (err) {
    toast(err.message, "error");
  }
}

function openReviewModal(sessionId, peerId, peerName) {
  openModal(
    `Rate Your Session with ${peerName}`,
    `
    <form onsubmit="submitReview(event, ${sessionId}, ${peerId})">
      <div class="form-group">
        <label>Teaching Quality (1-5)</label>
        <select id="rev-teaching"><option value="5">5 - Excellent</option><option value="4">4 - Great</option><option value="3">3 - Good</option><option value="2">2 - Fair</option><option value="1">1 - Needs Improvement</option></select>
      </div>
      <div class="form-group">
        <label>Communication (1-5)</label>
        <select id="rev-comm"><option value="5">5 - Crystal Clear</option><option value="4">4 - Great</option><option value="3">3 - Good</option><option value="2">2 - Fair</option><option value="1">1 - Needs Improvement</option></select>
      </div>
      <div class="form-group">
        <label>Overall Experience (1-5)</label>
        <select id="rev-overall"><option value="5">5 - Amazing!</option><option value="4">4 - Very Good</option><option value="3">3 - Okay</option><option value="2">2 - Below Avg</option><option value="1">1 - Poor</option></select>
      </div>
      <div class="form-group">
        <label>Feedback Comment</label>
        <textarea id="rev-comment" rows="3" placeholder="Share what you learned or liked..." required></textarea>
      </div>
      <div class="between">
        <button type="button" class="btn btn-outline" onclick="closeModal()">Cancel</button>
        <button type="submit" class="btn btn-primary">Submit Review</button>
      </div>
    </form>
  `
  );
}

async function submitReview(e, sessionId, peerId) {
  e.preventDefault();
  try {
    await api("/api/reviews", {
      method: "POST",
      body: {
        session_id: sessionId,
        reviewee_id: peerId,
        teaching_rating: Number(document.getElementById("rev-teaching").value),
        communication_rating: Number(document.getElementById("rev-comm").value),
        overall_rating: Number(document.getElementById("rev-overall").value),
        comment: document.getElementById("rev-comment").value.trim(),
      },
    });
    closeModal();
    toast("Review submitted! Thank you for building community trust ⭐", "success");
    renderSessions(document.getElementById("view-container"));
  } catch (err) {
    toast(err.message, "error");
  }
}

// ---------- VIEW: PROGRESS TRACKER ----------

async function renderProgress(container) {
  const data = await api("/api/progress");
  const groups = data.groups || [];

  container.innerHTML = `
    <div class="card" style="margin-bottom:18px">
      <div class="card-header"><h3>➕ Add Learning Milestone</h3><span class="chip chip-amber">+30 pts on 100% completion</span></div>
      <form class="row" onsubmit="addProgressTopic(event)" style="align-items:flex-end">
        <div class="form-group" style="margin:0;min-width:190px;flex:1">
          <label>Skill</label>
          <select id="prog-skill">${state.skills.map((s) => `<option value="${s.id}">${esc(s.name)}</option>`).join("")}</select>
        </div>
        <div class="form-group" style="margin:0;min-width:220px;flex:2">
          <label>Topic / Goal</label>
          <input id="prog-topic" type="text" placeholder="e.g., Auto-Layout & Prototypes" required />
        </div>
        <div class="form-group" style="margin:0;width:110px">
          <label>Progress %</label>
          <input id="prog-pct" type="number" min="0" max="100" value="0" />
        </div>
        <button type="submit" class="btn btn-primary">Add Goal</button>
      </form>
    </div>

    ${
      groups.length
        ? `<div class="grid-2">${groups
            .map(
              (g) => `
          <div class="card">
            <div class="between" style="margin-bottom:8px">
              <div>
                <h3 style="margin:0">${esc(g.skill_name)}</h3>
                <span class="small muted">${esc(g.skill_category)}</span>
              </div>
              <strong style="font-size:20px;color:var(--primary)">${g.overall_percent}%</strong>
            </div>
            <div class="progress-track" style="margin-bottom:14px"><div class="progress-fill" style="width:${g.overall_percent}%"></div></div>
            <div class="stack" style="gap:10px">
              ${g.topics
                .map(
                  (t) => `
                <div style="padding:10px;background:var(--surface-alt);border-radius:10px">
                  <div class="between small" style="margin-bottom:6px">
                    <strong>${t.is_completed ? "✅ " : ""}${esc(t.topic_name)}</strong>
                    <div class="row" style="gap:6px">
                      <span id="pct-label-${t.id}">${t.percent}%</span>
                      <button class="chip-remove" title="Delete" onclick="deleteProgressTopic(${t.id})">✕</button>
                    </div>
                  </div>
                  <input type="range" min="0" max="100" step="5" value="${t.percent}" style="width:100%"
                         oninput="document.getElementById('pct-label-${t.id}').textContent=this.value+'%'"
                         onchange="updateProgressTopic(${t.id}, this.value)" />
                </div>`
                )
                .join("")}
            </div>
          </div>`
            )
            .join("")}</div>`
        : `<div class="card empty-state"><span class="emoji">📈</span>No learning milestones yet. Add one above to track your growth!</div>`
    }
  `;
}

async function addProgressTopic(e) {
  e.preventDefault();
  try {
    const res = await api("/api/progress", {
      method: "POST",
      body: {
        skill_id: Number(document.getElementById("prog-skill").value),
        topic_name: document.getElementById("prog-topic").value.trim(),
        percent: Number(document.getElementById("prog-pct").value || 0),
      },
    });
    toast(res.points_awarded ? `Goal added & completed! +${res.points_awarded} pts 🎉` : "Learning goal added!", "success");
    renderProgress(document.getElementById("view-container"));
  } catch (err) {
    toast(err.message, "error");
  }
}

async function updateProgressTopic(id, pct) {
  try {
    const res = await api(`/api/progress/${id}`, { method: "PUT", body: { percent: Number(pct) } });
    if (res.points_awarded) {
      toast(`Goal 100% completed! +${res.points_awarded} points earned 🎯`, "success");
      const me = await api("/api/auth/me");
      state.user = me.user;
      updateShellUser();
    }
    renderProgress(document.getElementById("view-container"));
  } catch (err) {
    toast(err.message, "error");
  }
}

async function deleteProgressTopic(id) {
  await api(`/api/progress/${id}`, { method: "DELETE" });
  renderProgress(document.getElementById("view-container"));
}

// ---------- VIEW: REWARDS, LEADERBOARD & CERTIFICATES ----------

async function renderRewards(container) {
  const [rew, lb, certs] = await Promise.all([
    api("/api/rewards"),
    api("/api/leaderboard"),
    api("/api/certificates"),
  ]);

  const tab = state.rewardsTab;
  container.innerHTML = `
    <div class="welcome-banner">
      <div>
        <h2>${rew.points} SkillSwap Points ⚡</h2>
        <p>Global Rank #${rew.rank} • ${rew.badges.filter((b) => b.unlocked).length} / ${rew.badges.length} badges unlocked • ${certs.certificates.length} certificates issued</p>
      </div>
      <div class="banner-badge">+50/session • +20 feedback • +30 goal</div>
    </div>

    <div class="tabs">
      <button class="tab-btn ${tab === "badges" ? "active" : ""}" onclick="state.rewardsTab='badges';renderRewards(document.getElementById('view-container'))">Badges & Activity</button>
      <button class="tab-btn ${tab === "leaderboard" ? "active" : ""}" onclick="state.rewardsTab='leaderboard';renderRewards(document.getElementById('view-container'))">Leaderboard</button>
      <button class="tab-btn ${tab === "certs" ? "active" : ""}" onclick="state.rewardsTab='certs';renderRewards(document.getElementById('view-container'))">Certificates</button>
    </div>

    <div id="rewards-tab-content"></div>
  `;

  const body = document.getElementById("rewards-tab-content");
  if (tab === "badges") {
    body.innerHTML = `
      <div class="grid-3" style="margin-bottom:18px">
        ${rew.badges
          .map(
            (b) => `
          <div class="badge-card ${b.unlocked ? "" : "locked"}">
            <div class="badge-icon">${BADGE_ICONS[b.icon] || "🏅"}</div>
            <div>
              <strong>${esc(b.name)} ${b.unlocked ? "✅" : "🔒"}</strong>
              <div class="small muted">${esc(b.description)}</div>
            </div>
          </div>`
          )
          .join("")}
      </div>
      <div class="card">
        <div class="card-header"><h3>Points History</h3></div>
        <div class="stack" style="gap:8px">
          ${rew.transactions
            .map(
              (t) => `
            <div class="between" style="padding:8px 10px;border-bottom:1px solid var(--border)">
              <div><strong>${esc(t.reason)}</strong><div class="small muted">${esc((t.created_at || "").slice(0, 10))}</div></div>
              <span class="chip chip-mutual">+${t.points} pts</span>
            </div>`
            )
            .join("")}
        </div>
      </div>`;
  } else if (tab === "leaderboard") {
    body.innerHTML = `
      <div class="card">
        <div class="card-header"><h3>🏆 Top SkillSwap Contributors</h3><span class="small muted">All communities</span></div>
        <div class="stack" style="gap:8px">
          ${lb.leaderboard
            .map(
              (u) => `
            <div class="lb-row ${u.id === state.user.id ? "me" : ""}">
              <div class="lb-rank">${u.rank <= 3 ? ["🥇", "🥈", "🥉"][u.rank - 1] : u.rank}</div>
              <div class="avatar sm" style="background:${esc(u.avatar_color)}">${esc(initials(u.name))}</div>
              <div style="flex:1">
                <strong>${esc(u.name)} ${u.id === state.user.id ? "(You)" : ""}</strong>
                <div class="small muted">${esc(u.college || u.role_type)} • ${u.sessions_taught} taught • ⭐ ${u.avg_rating}</div>
              </div>
              <strong>${u.points} pts</strong>
            </div>`
            )
            .join("")}
        </div>
      </div>`;
  } else {
    body.innerHTML = `
      <div class="card" style="margin-bottom:16px">
        <div class="card-header"><h3>Generate Participation Certificate</h3></div>
        <p class="small muted" style="margin-bottom:12px">Note: SkillSwap certificates recognize peer skill exchange participation and are not officially accredited academic qualifications.</p>
        ${
          certs.eligible_skills.length
            ? `<div class="row">${certs.eligible_skills
                .map(
                  (es) => `
              <button class="btn btn-primary btn-sm" onclick="generateCert(${es.skill_id})">Generate: ${esc(es.skill_name)}</button>`
                )
                .join("")}</div>`
            : `<p class="small muted">Complete at least 1 session or learning goal to unlock certificate generation.</p>`
        }
      </div>
      <div class="grid-2">
        ${
          certs.certificates.length
            ? certs.certificates
                .map(
                  (c) => `
            <div class="cert-card">
              <div class="between">
                <span class="chip chip-teach">${esc(c.certificate_code)}</span>
                <span class="small muted">${esc((c.issued_at || "").slice(0, 10))}</span>
              </div>
              <h3 style="margin:6px 0 2px">${esc(c.skill_name)}</h3>
              <div class="small muted">Issued to <strong>${esc(c.user_name)}</strong> • Peer: ${esc(c.issued_by_peer)}</div>
              <div style="margin-top:10px">
                <a class="btn btn-primary btn-sm" href="/api/certificates/${encodeURIComponent(c.certificate_code)}/view" target="_blank">View & Print Certificate ↗</a>
              </div>
            </div>`
                )
                .join("")
            : `<div class="card empty-state"><span class="emoji">📜</span>No certificates generated yet.</div>`
        }
      </div>`;
  }
}

async function generateCert(skillId) {
  try {
    const res = await api("/api/certificates/generate", { method: "POST", body: { skill_id: skillId } });
    toast("Certificate ready! Opening preview...", "success");
    window.open(`/api/certificates/${encodeURIComponent(res.certificate.certificate_code)}/view`, "_blank");
    renderRewards(document.getElementById("view-container"));
  } catch (err) {
    toast(err.message, "error");
  }
}

// ---------- VIEW: PROFILE & SKILL MANAGEMENT ----------

// ---------- VIEW: STUDENT PROFILE MANAGEMENT (Create → Save → Display → Edit → Update → Display) ----------

let pendingProfilePhotoFile = null;

function openProfileEditMode() {
  state.profileMode = "edit";
  pendingProfilePhotoFile = null;
  renderProfile(document.getElementById("view-container"));
}

function cancelProfileEdit() {
  state.profileMode = "display";
  pendingProfilePhotoFile = null;
  renderProfile(document.getElementById("view-container"));
}

function previewProfilePhoto(input) {
  const file = input.files && input.files[0];
  if (!file) return;
  if (!file.type.startsWith("image/")) {
    toast("Please select a valid image file (PNG, JPG, GIF, WebP).", "error");
    input.value = "";
    return;
  }
  pendingProfilePhotoFile = file;
  const reader = new FileReader();
  reader.onload = (ev) => {
    const wrap = document.getElementById("pf-avatar-preview");
    if (wrap) {
      wrap.innerHTML = `<img src="${ev.target.result}" alt="Preview" />`;
    }
  };
  reader.readAsDataURL(file);
}

async function removeProfilePhoto() {
  if (!confirm("Remove your profile photo?")) return;
  try {
    const res = await api("/api/profile/photo", { method: "DELETE" });
    state.user = res.user;
    pendingProfilePhotoFile = null;
    updateShellUser();
    toast("Profile photo removed.", "success");
    renderProfile(document.getElementById("view-container"));
  } catch (err) {
    toast(err.message, "error");
  }
}

async function renderProfile(container) {
  const me = await api("/api/auth/me");
  state.user = me.user;
  updateShellUser();
  const u = state.user;
  const mode = state.profileMode || "display";

  if (mode === "display") {
    const availChips = (u.availability_list || [])
      .map((sl) => `<span class="chip chip-gray">${esc(sl)}</span>`)
      .join("") || `<span class="small muted">Not specified</span>`;
    const teachChips = (u.teach_skills || [])
      .map((s) => `<span class="chip chip-teach">${esc(s.name)} • ${esc(s.proficiency)}</span>`)
      .join("") || `<span class="small muted">No teaching skills added yet.</span>`;
    const learnChips = (u.learn_skills || [])
      .map((s) => `<span class="chip chip-learn">${esc(s.name)}</span>`)
      .join("") || `<span class="small muted">No learning skills added yet.</span>`;

    container.innerHTML = `
      <div class="profile-banner">
        <div class="row" style="gap:18px;flex-wrap:nowrap">
          ${avatarHtml(u.name, u.avatar_color, u.avatar_url, "xl")}
          <div>
            <h2 style="margin:0 0 4px;font-size:24px">${esc(u.name)}</h2>
            <div style="font-size:13.5px;opacity:0.92">${esc(u.email || "")}</div>
            <div class="row" style="margin-top:8px;gap:6px">
              <span class="chip" style="background:rgba(255,255,255,0.2);color:#fff">${esc(u.role_type)}</span>
              <span class="chip" style="background:rgba(94,234,212,0.24);color:#fff">${u.is_verified ? "✓ Verified Email" : "Open Member"}</span>
              <span class="chip" style="background:rgba(255,255,255,0.18);color:#fff">⚡ ${u.points} pts</span>
            </div>
          </div>
        </div>
        <button class="btn profile-edit-cta" onclick="openProfileEditMode()">✏️ Edit Profile</button>
      </div>

      <div class="grid-4" style="margin-bottom:18px">
        <div class="stat-card figma-stat">
          <div class="stat-val" style="color:var(--primary)">${u.points ?? 0}</div>
          <div class="stat-label">POINTS</div>
        </div>
        <div class="stat-card figma-stat">
          <div class="stat-val" style="color:var(--teal)">${(u.teach_skills || []).length}</div>
          <div class="stat-label">CAN TEACH</div>
        </div>
        <div class="stat-card figma-stat">
          <div class="stat-val" style="color:#d97706">${Number(u.avg_rating || 0).toFixed(1)}★</div>
          <div class="stat-label">RATING</div>
        </div>
        <div class="stat-card figma-stat">
          <div class="stat-val" style="color:var(--primary-dark)">${(u.learn_skills || []).length}</div>
          <div class="stat-label">LEARNING</div>
        </div>
      </div>

      ${(() => {
        const comp = window.SkillSwapMotion ? window.SkillSwapMotion.computeProfileCompletion(u) : { pct: 0, missing: "" };
        return `
        <div class="completion-card">
          <div class="between" style="margin-bottom:8px">
            <strong>Profile Completion</strong>
            <span class="chip chip-mutual">${comp.pct}% Complete</span>
          </div>
          <div class="progress-track"><div class="completion-bar-fill" data-pct="${comp.pct}"></div></div>
          <div class="small muted" style="margin-top:7px">${esc(comp.missing)}</div>
        </div>`;
      })()}

      <div class="grid-2" style="align-items:start">
        <div class="card">
          <div class="card-header"><h3>Student Profile Information</h3></div>
          <div class="profile-info-grid">
            <div class="profile-field"><label>Full Name</label><span>${esc(u.name || "—")}</span></div>
            <div class="profile-field"><label>Email Address</label><span>${esc(u.email || "—")}</span></div>
            <div class="profile-field"><label>Phone Number</label><span>${u.phone ? esc(u.phone) : "Not added"}</span></div>
            <div class="profile-field"><label>Phone Privacy</label><span>${u.share_phone !== 0 ? "Accepted swaps only" : "Private (hidden)"}</span></div>
            <div class="profile-field"><label>College / Organization</label><span>${esc(u.college || "Not specified")}</span></div>
            <div class="profile-field"><label>Department</label><span>${esc(u.department || "Not specified")}</span></div>
            <div class="profile-field"><label>Year of Study</label><span>${esc(u.year_of_study || "Not specified")}</span></div>
            <div class="profile-field"><label>City</label><span>${esc(u.city || "Not specified")}</span></div>
            <div class="profile-field"><label>Career Goal</label><span>${esc(u.career_goal || "Not specified")}</span></div>
            <div class="profile-field"><label>Preferred Mode</label><span>${esc(u.preferred_mode || "Both")}</span></div>
          </div>
          <div style="margin-top:14px">
            <div class="small muted" style="font-weight:700;margin-bottom:6px">Availability Slots</div>
            <div class="row">${availChips}</div>
          </div>
          <div style="margin-top:14px">
            <div class="small muted" style="font-weight:700;margin-bottom:4px">About Me</div>
            <p style="margin:0;color:var(--text);white-space:pre-line">${esc(u.bio || "No bio added yet. Click Edit Profile to tell peers about yourself!")}</p>
          </div>
        </div>

        <div class="stack">
          <div class="card">
            <div class="card-header"><h3>Skills I Can Teach (${(u.teach_skills || []).length})</h3></div>
            <div class="row">${teachChips}</div>
          </div>
          <div class="card">
            <div class="card-header"><h3>Skills I Want to Learn (${(u.learn_skills || []).length})</h3></div>
            <div class="row">${learnChips}</div>
          </div>
          <div class="card" style="background:var(--surface-alt)">
            <div class="between">
              <div>
                <strong>Need to change anything?</strong>
                <div class="small muted">Your profile is saved permanently to your account.</div>
              </div>
              <button class="btn btn-primary btn-sm" onclick="openProfileEditMode()">✏️ Edit Profile</button>
            </div>
          </div>
          <div class="card">
            <div class="between">
              <div>
                <strong>Quick Actions</strong>
                <div class="small muted">Manage your skills, alerts, or preferences</div>
              </div>
              <div class="row" style="gap:8px">
                <button class="btn btn-outline btn-sm" onclick="navigate('my-skills')">My Skills</button>
                <button class="btn btn-outline btn-sm" onclick="navigate('notifications')">Alerts</button>
                <button class="btn btn-outline btn-sm" onclick="navigate('settings')">Settings</button>
              </div>
            </div>
          </div>
          <div class="card">
            <div class="between">
              <div>
                <strong>Account</strong>
                <div class="small muted">Signed in as ${esc(u.email || u.name)}</div>
              </div>
              <button class="btn btn-danger btn-sm" onclick="handleLogout()">Sign Out</button>
            </div>
          </div>
        </div>
      </div>
    `;
    return;
  }

  // CREATE / EDIT PROFILE FORM
  const isCreate = mode === "create";
  const availSet = new Set(u.availability_list || []);
  container.innerHTML = `
    <div class="grid-2" style="align-items:start">
      <div class="card">
        <div class="card-header">
          <h3>${isCreate ? "Create Your Profile" : "Edit Profile"}</h3>
          ${!isCreate ? `<button class="btn btn-ghost btn-sm" onclick="cancelProfileEdit()">← Back to Profile</button>` : ""}
        </div>

        <div class="photo-uploader">
          <div id="pf-avatar-preview" class="avatar lg" style="background:${esc(u.avatar_color)};overflow:hidden">
            ${u.avatar_url ? `<img src="${esc(u.avatar_url)}" alt="${esc(u.name)}" />` : esc(initials(u.name))}
          </div>
          <div style="flex:1">
            <strong style="display:block;font-size:13.5px">Profile Photo</strong>
            <div class="small muted" style="margin-bottom:8px">PNG, JPG, GIF, or WebP (max 10 MB)</div>
            <div class="row" style="gap:8px">
              <label class="btn btn-outline btn-sm" style="cursor:pointer">
                📷 Choose Photo
                <input id="pf-photo-input" type="file" accept="image/*" class="hidden" onchange="previewProfilePhoto(this)" />
              </label>
              ${u.avatar_url ? `<button type="button" class="btn btn-danger btn-sm" onclick="removeProfilePhoto()">Remove</button>` : ""}
            </div>
          </div>
        </div>

        <form onsubmit="saveProfile(event)">
          <div class="form-row">
            <div class="form-group"><label>Full Name *</label><input id="pf-name" value="${esc(u.name)}" required /></div>
            <div class="form-group"><label>Email Address (Account ID)</label><input id="pf-email" value="${esc(u.email)}" disabled style="opacity:0.75;background:var(--surface-alt)" /></div>
          </div>
          <div class="form-row">
            <div class="form-group"><label>Phone Number</label><input id="pf-phone" type="tel" value="${esc(u.phone || "")}" placeholder="e.g., +91 98765 43210" /></div>
            <div class="form-group" style="display:flex;align-items:flex-end;padding-bottom:6px">
              <label class="toggle-label">
                <input type="checkbox" id="pf-share-phone" ${u.share_phone !== 0 ? "checked" : ""} /> Share only with accepted swaps
              </label>
            </div>
          </div>
          <div class="form-row">
            <div class="form-group"><label>College / Organization</label><input id="pf-college" value="${esc(u.college)}" placeholder="e.g., PSG Tech" /></div>
            <div class="form-group"><label>Department</label><input id="pf-dept" value="${esc(u.department)}" placeholder="e.g., Computer Science" /></div>
          </div>
          <div class="form-row">
            <div class="form-group"><label>Year of Study</label><input id="pf-year" value="${esc(u.year_of_study)}" placeholder="e.g., 3rd Year" /></div>
            <div class="form-group"><label>City</label><input id="pf-city" value="${esc(u.city)}" placeholder="e.g., Coimbatore" /></div>
          </div>
          <div class="form-row">
            <div class="form-group"><label>Role</label>
              <select id="pf-role">
                ${["Student", "Learner", "Working Professional", "Mentor"].map((r) => `<option ${u.role_type === r ? "selected" : ""}>${r}</option>`).join("")}
              </select>
            </div>
            <div class="form-group"><label>Career Goal (for AI Gap)</label>
              <select id="pf-goal">
                ${state.careerGoals.map((g) => `<option ${u.career_goal === g ? "selected" : ""}>${esc(g)}</option>`).join("")}
              </select>
            </div>
          </div>
          <div class="form-group"><label>Preferred Learning Mode</label>
            <select id="pf-mode">
              ${["Both", "Online", "Offline"].map((m) => `<option ${u.preferred_mode === m ? "selected" : ""}>${m}</option>`).join("")}
            </select>
          </div>
          <div class="form-group">
            <label>Availability (improves AI match accuracy)</label>
            <div class="avail-grid">
              ${AVAILABILITY_SLOTS.map(
                (sl) => `<label class="avail-chip">
                  <input type="checkbox" class="pf-avail" value="${esc(sl)}" ${availSet.has(sl) ? "checked" : ""} />
                  <span>${esc(sl)}</span>
                </label>`
              ).join("")}
            </div>
          </div>
          <div class="form-group"><label>About Me</label><textarea id="pf-bio" rows="3" placeholder="Tell peers about your interests, projects, and learning goals...">${esc(u.bio)}</textarea></div>
          <div class="row" style="gap:10px">
            <button type="submit" class="btn btn-primary" style="flex:1">${isCreate ? "💾 Save Profile" : "💾 Update Profile"}</button>
            <button type="button" class="btn btn-outline" onclick="cancelProfileEdit()">Cancel</button>
          </div>
        </form>
      </div>

      <div class="stack">
        <div class="card">
          <div class="card-header"><h3>Skills I Can Teach (${u.teach_skills.length})</h3></div>
          <div class="row" style="margin-bottom:14px">
            ${u.teach_skills
              .map(
                (s) => `<span class="chip chip-teach">${esc(s.name)} • ${esc(s.proficiency)} <button class="chip-remove" onclick="removeProfileSkill(${s.id})">✕</button></span>`
              )
              .join("") || '<span class="small muted">Add skills you can share with others!</span>'}
          </div>
          <form class="row" onsubmit="addProfileSkill(event, 'teach')">
            <select id="add-teach-id" style="flex:1;padding:8px;border-radius:9px;border:1px solid var(--border)">
              ${state.skills.map((s) => `<option value="${s.id}">${esc(s.name)}</option>`).join("")}
            </select>
            <select id="add-teach-level" style="padding:8px;border-radius:9px;border:1px solid var(--border)">
              <option>Beginner</option><option selected>Intermediate</option><option>Advanced</option>
            </select>
            <button type="submit" class="btn btn-primary btn-sm">+ Add</button>
          </form>
        </div>

        <div class="card">
          <div class="card-header"><h3>Skills I Want to Learn (${u.learn_skills.length})</h3></div>
          <div class="row" style="margin-bottom:14px">
            ${u.learn_skills
              .map(
                (s) => `<span class="chip chip-learn">${esc(s.name)} <button class="chip-remove" onclick="removeProfileSkill(${s.id})">✕</button></span>`
              )
              .join("") || '<span class="small muted">Add skills you want to learn!</span>'}
          </div>
          <form class="row" onsubmit="addProfileSkill(event, 'learn')">
            <select id="add-learn-id" style="flex:1;padding:8px;border-radius:9px;border:1px solid var(--border)">
              ${state.skills.map((s) => `<option value="${s.id}">${esc(s.name)}</option>`).join("")}
            </select>
            <button type="submit" class="btn btn-teal btn-sm">+ Add</button>
          </form>
        </div>

        <div class="card">
          <div class="card-header"><h3>Add a Custom Skill</h3></div>
          <form class="stack" style="gap:10px" onsubmit="addCustomSkill(event)">
            <div class="form-row">
              <input id="custom-skill-name" type="text" placeholder="e.g., Flutter, Blender, Tally" required style="padding:9px;border-radius:9px;border:1px solid var(--border)" />
              <select id="custom-skill-type" style="padding:9px;border-radius:9px;border:1px solid var(--border)">
                <option value="teach">I Can Teach</option>
                <option value="learn">I Want to Learn</option>
              </select>
            </div>
            <button type="submit" class="btn btn-outline btn-sm">Create &amp; Add Skill</button>
          </form>
        </div>
      </div>
    </div>
  `;
}

async function saveProfile(e) {
  e.preventDefault();
  const nameVal = document.getElementById("pf-name").value.trim();
  const phoneVal = document.getElementById("pf-phone").value.trim();
  if (!nameVal) {
    toast("Please enter your full name.", "error");
    return;
  }
  if (phoneVal) {
    const digits = phoneVal.replace(/\D/g, "");
    if (digits.length < 7 || digits.length > 15) {
      toast("Please enter a valid phone number (7–15 digits).", "error");
      return;
    }
  }
  const avail = Array.from(document.querySelectorAll(".pf-avail:checked")).map((x) => x.value).join(",");
  const wasCreate = state.profileMode === "create";
  try {
    if (pendingProfilePhotoFile) {
      const fd = new FormData();
      fd.append("photo", pendingProfilePhotoFile);
      const pRes = await api("/api/profile/photo", { method: "POST", body: fd });
      state.user = pRes.user;
      pendingProfilePhotoFile = null;
    }
    const res = await api("/api/profile", {
      method: "PUT",
      body: {
        name: nameVal,
        role_type: document.getElementById("pf-role").value,
        college: document.getElementById("pf-college").value.trim(),
        department: document.getElementById("pf-dept").value.trim(),
        year_of_study: document.getElementById("pf-year").value.trim(),
        city: document.getElementById("pf-city").value.trim(),
        career_goal: document.getElementById("pf-goal").value,
        preferred_mode: document.getElementById("pf-mode").value,
        availability: avail,
        phone: phoneVal,
        share_phone: document.getElementById("pf-share-phone").checked ? 1 : 0,
        bio: document.getElementById("pf-bio").value.trim(),
      },
    });
    state.user = res.user;
    state.profileMode = "display";
    updateShellUser();
    toast(wasCreate ? "Profile saved! ✨" : "Profile updated! ✨", "success");
    renderProfile(document.getElementById("view-container"));
  } catch (err) {
    toast(err.message, "error");
  }
}

async function addProfileSkill(e, skillType) {
  e.preventDefault();
  const skillId = Number(document.getElementById(skillType === "teach" ? "add-teach-id" : "add-learn-id").value);
  const proficiency = skillType === "teach" ? document.getElementById("add-teach-level").value : "Beginner";
  try {
    const res = await api("/api/profile/skills", {
      method: "POST",
      body: { skill_id: skillId, skill_type: skillType, proficiency },
    });
    state.user = res.user;
    toast("Skill added!", "success");
    renderProfile(document.getElementById("view-container"));
  } catch (err) {
    toast(err.message, "error");
  }
}

async function addCustomSkill(e) {
  e.preventDefault();
  const name = document.getElementById("custom-skill-name").value.trim();
  const type = document.getElementById("custom-skill-type").value;
  try {
    const res = await api("/api/profile/skills", {
      method: "POST",
      body: { skill_name: name, skill_type: type, category: "Custom", proficiency: "Intermediate" },
    });
    state.user = res.user;
    await loadSkillsCatalog();
    toast(`Added "${name}" to your profile!`, "success");
    renderProfile(document.getElementById("view-container"));
  } catch (err) {
    toast(err.message, "error");
  }
}

async function removeProfileSkill(id) {
  try {
    const res = await api(`/api/profile/skills/${id}`, { method: "DELETE" });
    state.user = res.user;
    renderProfile(document.getElementById("view-container"));
  } catch (err) {
    toast(err.message, "error");
  }
}

// ---------- FORGOT PASSWORD MODAL ----------

function openForgotPasswordModal() {
  const prefill = (document.getElementById("login-email")?.value || "").trim();
  openModal("Forgot Password?", `
    <p class="muted small" style="margin-bottom:14px">
      Enter your registered email address below. For security, passwords are stored encrypted and can never be viewed in plain text.
    </p>
    <form onsubmit="submitForgotPassword(event)">
      <div class="form-group">
        <label for="fp-email">Registered Email Address *</label>
        <input id="fp-email" type="email" placeholder="you@college.edu" value="${esc(prefill)}" required />
      </div>
      <div id="fp-feedback" class="auth-feedback hidden"></div>
      <button type="submit" class="btn btn-primary btn-block">Request Recovery Help</button>
    </form>
  `);
}

function submitForgotPassword(e) {
  e.preventDefault();
  const email = (document.getElementById("fp-email")?.value || "").trim().toLowerCase();
  const fb = document.getElementById("fp-feedback");
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
    if (fb) {
      fb.className = "auth-feedback error";
      fb.textContent = "Please enter a valid email address.";
    }
    return;
  }
  if (fb) {
    fb.className = "auth-feedback info";
    fb.textContent = "Email reset delivery is not yet connected on this server. Please contact your SkillSwap administrator or create a new account if needed.";
  }
  toast("Recovery request noted.", "info");
}

// ---------- VIEW: MY SKILLS ----------

async function renderMySkills(container) {
  const me = await api("/api/auth/me");
  state.user = me.user;
  updateShellUser();
  const u = state.user;
  const teach = u.teach_skills || [];
  const learn = u.learn_skills || [];

  const catalogOpts = state.skills
    .map((s) => `<option value="${s.id}">${esc(s.name)} (${esc(s.category)})</option>`)
    .join("");

  container.innerHTML = `
    <div class="grid-2" style="align-items:start;margin-bottom:18px">
      <div class="card">
        <div class="card-header">
          <h3>Skills I Can Teach (${teach.length})</h3>
          <span class="chip chip-teach">Teaching</span>
        </div>
        ${
          teach.length
            ? `<div class="stack">${teach.map((s) => `
              <div class="between" style="padding:11px 13px;border-radius:12px;background:var(--surface-alt);border:1px solid var(--border)">
                <div>
                  <strong>${esc(s.name)}</strong>
                  <div class="small muted">${esc(s.category || "Skill")} &bull; ${esc(s.proficiency || "Intermediate")}</div>
                </div>
                <button class="btn btn-danger btn-sm" onclick="removeMySkill(${s.id})">Remove</button>
              </div>`).join("")}</div>`
            : `<div class="empty-state" style="padding:20px"><span class="emoji">🎓</span>No teaching skills added yet. Add one on the right!</div>`
        }
      </div>

      <div class="card">
        <div class="card-header">
          <h3>Skills I Want to Learn (${learn.length})</h3>
          <span class="chip chip-learn">Learning</span>
        </div>
        ${
          learn.length
            ? `<div class="stack">${learn.map((s) => `
              <div class="between" style="padding:11px 13px;border-radius:12px;background:var(--teal-soft);border:1px solid #99f6e4">
                <div>
                  <strong>${esc(s.name)}</strong>
                  <div class="small muted">${esc(s.category || "Skill")}</div>
                </div>
                <button class="btn btn-danger btn-sm" onclick="removeMySkill(${s.id})">Remove</button>
              </div>`).join("")}</div>`
            : `<div class="empty-state" style="padding:20px"><span class="emoji">🌱</span>No learning goals added yet. Add one below!</div>`
        }
      </div>
    </div>

    <div class="card">
      <div class="card-header"><h3>+ Add a Skill</h3></div>
      <div class="grid-2">
        <form onsubmit="addSkillFromMySkills(event)">
          <div class="form-row">
            <div class="form-group">
              <label>Pick from Catalog</label>
              <select id="ms-skill-id">${catalogOpts}</select>
            </div>
            <div class="form-group">
              <label>Type</label>
              <select id="ms-skill-type">
                <option value="teach">I Can Teach</option>
                <option value="learn">I Want to Learn</option>
              </select>
            </div>
          </div>
          <div class="form-group">
            <label>Proficiency</label>
            <select id="ms-skill-prof">
              <option>Beginner</option>
              <option selected>Intermediate</option>
              <option>Advanced</option>
            </select>
          </div>
          <button type="submit" class="btn btn-primary btn-sm">Add Catalog Skill</button>
        </form>

        <form onsubmit="addCustomSkillFromMySkills(event)">
          <div class="form-group">
            <label>Or Create a Custom Skill</label>
            <input id="ms-custom-name" type="text" placeholder="e.g., Flutter, Blender, Tally..." required />
          </div>
          <div class="form-group">
            <label>Type</label>
            <select id="ms-custom-type">
              <option value="teach">I Can Teach</option>
              <option value="learn">I Want to Learn</option>
            </select>
          </div>
          <button type="submit" class="btn btn-teal btn-sm">Add Custom Skill</button>
        </form>
      </div>
    </div>
  `;
}

async function addSkillFromMySkills(e) {
  e.preventDefault();
  try {
    const res = await api("/api/profile/skills", {
      method: "POST",
      body: {
        skill_id: Number(document.getElementById("ms-skill-id").value),
        skill_type: document.getElementById("ms-skill-type").value,
        proficiency: document.getElementById("ms-skill-prof").value,
      },
    });
    state.user = res.user;
    toast("Skill added!", "success");
    renderMySkills(document.getElementById("view-container"));
  } catch (err) {
    toast(err.message, "error");
  }
}

async function addCustomSkillFromMySkills(e) {
  e.preventDefault();
  const name = document.getElementById("ms-custom-name").value.trim();
  if (!name) return;
  try {
    const res = await api("/api/profile/skills", {
      method: "POST",
      body: {
        skill_name: name,
        skill_type: document.getElementById("ms-custom-type").value,
        category: "Custom",
        proficiency: "Intermediate",
      },
    });
    state.user = res.user;
    await loadSkillsCatalog();
    toast(`Added "${name}"!`, "success");
    renderMySkills(document.getElementById("view-container"));
  } catch (err) {
    toast(err.message, "error");
  }
}

async function removeMySkill(id) {
  try {
    const res = await api(`/api/profile/skills/${id}`, { method: "DELETE" });
    state.user = res.user;
    toast("Skill removed.", "info");
    renderMySkills(document.getElementById("view-container"));
  } catch (err) {
    toast(err.message, "error");
  }
}

// ---------- VIEW: NOTIFICATIONS (LIVE BACKEND DATA) ----------

async function renderNotifications(container) {
  const [dash, reqs, chatsData] = await Promise.all([
    api("/api/dashboard"),
    api("/api/requests").catch(() => ({ incoming: [], sent: [] })),
    api("/api/chats").catch(() => ({ chats: [] })),
  ]);

  const items = [];
  (reqs.incoming || []).filter((r) => r.status === "pending").forEach((r) => {
    items.push({
      icon: "⇄", bg: "var(--primary-soft)", fg: "var(--primary)", unread: true,
      title: `Swap request from ${r.sender_name || "Peer"}`,
      desc: r.message || "Tap to accept or review this exchange request.",
      action: "navigate('requests')",
      btn: "Review",
    });
  });
  (chatsData.chats || []).filter((c) => Number(c.unread_count || 0) > 0).forEach((c) => {
    items.push({
      icon: "💬", bg: "var(--teal-soft)", fg: "var(--teal)", unread: true,
      title: `${c.unread_count} unread from ${c.peer_name || "Peer"}`,
      desc: c.last_message || "Open chat to reply.",
      action: `navigate('chat', {requestId: ${c.request_id}})`,
      btn: "Open",
    });
  });
  (dash.upcoming_sessions || []).forEach((s) => {
    items.push({
      icon: "📅", bg: "var(--amber-soft)", fg: "#b45309", unread: false,
      title: `Upcoming: ${s.title}`,
      desc: `${s.skill_name} • ${s.session_date} at ${s.session_time} (${s.mode})`,
      action: "navigate('sessions')",
      btn: "View",
    });
  });

  const unreadCount = items.filter((x) => x.unread).length;
  updateNotifBadges(unreadCount);

  container.innerHTML = `
    <div class="card">
      <div class="card-header">
        <h3>Activity &amp; Alerts</h3>
        <span class="chip ${unreadCount ? "chip-teach" : "chip-gray"}">${unreadCount} unread</span>
      </div>
      ${
        items.length
          ? `<div class="stack">${items.map((it) => `
            <div class="between" style="padding:13px;border-radius:14px;background:${it.unread ? "#fff" : "var(--surface-alt)"};border:1px solid ${it.unread ? "#c4b5fd" : "var(--border)"}">
              <div class="row" style="flex:1;min-width:0;flex-wrap:nowrap">
                <div class="stat-icon" style="width:40px;height:40px;border-radius:12px;background:${it.bg};color:${it.fg};font-size:17px">${it.icon}</div>
                <div style="min-width:0">
                  <strong style="display:block">${esc(it.title)}</strong>
                  <div class="small muted">${esc(it.desc)}</div>
                </div>
              </div>
              <button class="btn btn-outline btn-sm" onclick="${it.action}">${it.btn}</button>
            </div>`).join("")}</div>`
          : `<div class="empty-state"><span class="emoji">🔔</span>You're all caught up! New swap requests, messages, and sessions will appear here live.</div>`
      }
    </div>
  `;
}

function updateNotifBadges(count) {
  const b = document.getElementById("nav-notif-badge");
  const dot = document.getElementById("topbar-notif-dot");
  if (b) {
    b.textContent = count;
    b.classList.toggle("hidden", count <= 0);
  }
  if (dot) dot.classList.toggle("hidden", count <= 0);
}

// ---------- VIEW: SETTINGS ----------

async function renderSettings(container) {
  const [me, health] = await Promise.all([
    api("/api/auth/me"),
    fetch("/api/health").then((r) => r.json()).catch(() => ({ database: "unknown" })),
  ]);
  state.user = me.user;
  const u = state.user;
  const reducedOn = localStorage.getItem("skillswap_reduced_motion") === "1";
  const mode = u.preferred_mode || "Both";

  container.innerHTML = `
    <div class="stack" style="max-width:720px">
      <div class="card">
        <div class="card-header"><h3>Privacy &amp; Preferences</h3></div>
        <div class="stack">
          <label class="between" style="cursor:pointer;padding:6px 0">
            <div>
              <strong>Share Phone Number</strong>
              <div class="small muted">Only visible to accepted skill-swap partners</div>
            </div>
            <input type="checkbox" id="set-share-phone" ${u.share_phone !== 0 ? "checked" : ""} onchange="saveSettingToggle('share_phone', this.checked ? 1 : 0)" style="width:18px;height:18px;accent-color:var(--primary)" />
          </label>
          <label class="between" style="cursor:pointer;padding:6px 0;border-top:1px solid var(--border);padding-top:12px">
            <div>
              <strong>Reduced Motion</strong>
              <div class="small muted">Minimize floating &amp; 3D animations on this device</div>
            </div>
            <input type="checkbox" id="set-reduced-motion" ${reducedOn ? "checked" : ""} onchange="toggleReducedMotionPref(this.checked)" style="width:18px;height:18px;accent-color:var(--primary)" />
          </label>
        </div>
      </div>

      <div class="card">
        <div class="card-header"><h3>Preferred Learning Mode</h3></div>
        <div class="row">
          ${["Both", "Online", "Offline"].map((m) => `
            <button class="btn ${mode === m ? "btn-primary" : "btn-outline"} btn-sm" onclick="saveSettingToggle('preferred_mode', '${m}')">${m}</button>
          `).join("")}
        </div>
      </div>

      <div class="card">
        <div class="card-header"><h3>Account Security &amp; Database</h3></div>
        <div class="stack">
          <div class="small"><strong>Signed in as:</strong> ${esc(u.email)}</div>
          <div class="small" style="color:#047857"><strong>Password Protection:</strong> Encrypted with Werkzeug PBKDF2 hashing</div>
          <div class="small muted"><strong>Storage Backend:</strong> ${health.database === "postgresql" ? "PostgreSQL (permanent cloud sync)" : "SQLite (local / ephemeral until DATABASE_URL is set)"}</div>
        </div>
      </div>

      <div class="card" style="border-color:#fecaca;background:#fffafa">
        <div class="between">
          <div>
            <strong>Sign Out of SkillSwap</strong>
            <div class="small muted">Clears your session on this browser safely</div>
          </div>
          <button class="btn btn-danger btn-sm" onclick="handleLogout()">Sign Out</button>
        </div>
      </div>
    </div>
  `;
}

async function saveSettingToggle(key, val) {
  try {
    const res = await api("/api/profile", { method: "PUT", body: { [key]: val } });
    state.user = res.user;
    toast("Setting saved!", "success");
    if (state.view === "settings") renderSettings(document.getElementById("view-container"));
  } catch (err) {
    toast(err.message, "error");
  }
}

function toggleReducedMotionPref(on) {
  localStorage.setItem("skillswap_reduced_motion", on ? "1" : "0");
  document.documentElement.classList.toggle("reduce-motion", on);
  toast(on ? "Reduced motion enabled." : "Full animations enabled.", "info");
}

// Start
document.addEventListener("DOMContentLoaded", () => {
  if (localStorage.getItem("skillswap_reduced_motion") === "1") {
    document.documentElement.classList.add("reduce-motion");
  }
  boot();
});
