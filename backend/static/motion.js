/* ============================================================
   SkillSwap Motion & 3D Interaction Engine
   Lightweight, zero-dependency, prefers-reduced-motion aware
   ============================================================ */
(function () {
  const prefersReduced = () =>
    window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const LANDING_SKILLS = {
    All: ["🐍 Python", "🎨 UI/UX Design", "🖌️ Figma", "🗄️ SQL & Databases", "🤖 Machine Learning", "📊 Power BI", "🎬 Video Editing", "⚛️ React.js", "📱 Kotlin & Android", "📈 Excel & Finance", "🎤 Public Speaking", "✍️ Content Writing"],
    Programming: ["🐍 Python Programming", "☕ Java", "⚡ JavaScript", "⚛️ React.js", "📱 Kotlin & Android", "🌐 Flask & REST APIs", "🧠 C++ & DSA"],
    Design: ["🎨 UI/UX Design", "🖌️ Figma", "🖼️ Adobe Photoshop", "✨ Canva Design"],
    "Data & AI": ["🤖 Machine Learning", "📊 Power BI", "🐼 Data Analysis (Pandas)", "🗄️ SQL & Databases"],
    Media: ["🎬 Video Editing", "📷 Photography", "✍️ Content Writing"],
    Business: ["📈 Excel & Spreadsheets", "💰 Accounting & Finance", "📣 Digital Marketing", "🎤 Public Speaking", "📄 Resume & Interview Prep"],
  };

  function initAmbientParticles() {
    const canvas = document.getElementById("hero-particles");
    if (!canvas || prefersReduced()) return;
    const ctx = canvas.getContext("2d");
    let w = 0, h = 0, raf = 0;
    const nodes = [];
    const COUNT = 26;

    function resize() {
      const rect = canvas.parentElement?.getBoundingClientRect();
      w = canvas.width = Math.max(300, Math.floor(rect?.width || window.innerWidth));
      h = canvas.height = Math.max(400, Math.floor(rect?.height || window.innerHeight));
    }

    function seed() {
      nodes.length = 0;
      for (let i = 0; i < COUNT; i++) {
        nodes.push({
          x: Math.random() * w,
          y: Math.random() * h,
          r: 1.4 + Math.random() * 2.4,
          vx: (Math.random() - 0.5) * 0.36,
          vy: (Math.random() - 0.5) * 0.36,
          a: 0.25 + Math.random() * 0.45,
        });
      }
    }

    function draw() {
      const authScreen = document.getElementById("auth-screen");
      if (authScreen && authScreen.classList.contains("hidden")) {
        raf = requestAnimationFrame(draw);
        return;
      }
      ctx.clearRect(0, 0, w, h);
      for (let i = 0; i < nodes.length; i++) {
        const n = nodes[i];
        n.x += n.vx; n.y += n.vy;
        if (n.x < -10) n.x = w + 10;
        if (n.x > w + 10) n.x = -10;
        if (n.y < -10) n.y = h + 10;
        if (n.y > h + 10) n.y = -10;

        ctx.beginPath();
        ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(237, 233, 254, ${n.a})`;
        ctx.fill();

        for (let j = i + 1; j < nodes.length; j++) {
          const m = nodes[j];
          const dx = n.x - m.x, dy = n.y - m.y;
          const dist = Math.hypot(dx, dy);
          if (dist < 115) {
            ctx.beginPath();
            ctx.moveTo(n.x, n.y);
            ctx.lineTo(m.x, m.y);
            ctx.strokeStyle = `rgba(94, 234, 212, ${(1 - dist / 115) * 0.16})`;
            ctx.lineWidth = 1;
            ctx.stroke();
          }
        }
      }
      raf = requestAnimationFrame(draw);
    }

    resize();
    seed();
    window.addEventListener("resize", () => { resize(); });
    draw();
  }

  function init3DParallax() {
    const stage = document.getElementById("stage-3d-inner");
    const wrap = document.getElementById("stage-3d-wrap");
    if (!stage || !wrap || prefersReduced() || window.matchMedia("(pointer: coarse)").matches) return;

    wrap.addEventListener("mousemove", (e) => {
      const r = wrap.getBoundingClientRect();
      const px = (e.clientX - r.left) / r.width - 0.5;
      const py = (e.clientY - r.top) / r.height - 0.5;
      stage.style.transform = `rotateY(${(px * 12).toFixed(2)}deg) rotateX(${(-py * 10).toFixed(2)}deg)`;
    });
    wrap.addEventListener("mouseleave", () => {
      stage.style.transform = "rotateY(0deg) rotateX(0deg)";
    });
  }

  function initScrollReveals() {
    const els = document.querySelectorAll(".reveal");
    if (!els.length) return;
    if (prefersReduced() || !("IntersectionObserver" in window)) {
      els.forEach((el) => el.classList.add("in-view"));
      return;
    }
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("in-view");
            io.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.14 }
    );
    els.forEach((el) => io.observe(el));
  }

  function animateCounters(root) {
    if (!root || prefersReduced()) return;
    root.querySelectorAll(".stat-val").forEach((el) => {
      if (el.dataset.counted) return;
      const raw = el.textContent.trim();
      const m = raw.match(/^([\d.]+)(.*)$/);
      if (!m) return;
      const target = parseFloat(m[1]);
      const suffix = m[2] || "";
      const isFloat = m[1].includes(".");
      el.dataset.counted = "1";
      const dur = 700;
      const start = performance.now();
      function tick(now) {
        const p = Math.min(1, (now - start) / dur);
        const eased = 1 - Math.pow(1 - p, 3);
        const val = target * eased;
        el.textContent = (isFloat ? val.toFixed(1) : Math.round(val)) + suffix;
        if (p < 1) requestAnimationFrame(tick);
      }
      requestAnimationFrame(tick);
    });
  }

  function initRipples() {
    document.addEventListener("click", (e) => {
      const btn = e.target.closest(".btn, .btn-hero-primary");
      if (!btn || prefersReduced()) return;
      const rect = btn.getBoundingClientRect();
      const dot = document.createElement("span");
      dot.className = "ripple-dot";
      const size = Math.max(rect.width, rect.height) * 0.55;
      dot.style.width = dot.style.height = `${size}px`;
      dot.style.left = `${e.clientX - rect.left - size / 2}px`;
      dot.style.top = `${e.clientY - rect.top - size / 2}px`;
      btn.appendChild(dot);
      setTimeout(() => dot.remove(), 580);
    });
  }

  function skeleton(view) {
    if (view === "home") {
      return `
        <div class="skeleton skel-banner"></div>
        <div class="grid-4" style="margin-bottom:18px">
          <div class="skeleton skel-card"></div><div class="skeleton skel-card"></div>
          <div class="skeleton skel-card"></div><div class="skeleton skel-card"></div>
        </div>
        <div class="grid-2">
          <div class="skeleton skel-tall"></div><div class="skeleton skel-tall"></div>
        </div>`;
    }
    if (view === "explore") {
      return `
        <div class="skeleton skel-row"></div>
        <div class="grid-3">
          <div class="skeleton skel-tall"></div><div class="skeleton skel-tall"></div><div class="skeleton skel-tall"></div>
        </div>`;
    }
    if (view === "profile") {
      return `
        <div class="skeleton skel-banner" style="height:140px"></div>
        <div class="grid-2"><div class="skeleton skel-tall"></div><div class="skeleton skel-tall"></div></div>`;
    }
    return `<div class="skeleton skel-row"></div><div class="skeleton skel-tall"></div>`;
  }

  function computeProfileCompletion(u) {
    if (!u) return { pct: 0, missing: "Sign in to complete your profile" };
    const checks = [
      [Boolean(u.name), "name"],
      [Boolean(u.avatar_url), "profile photo"],
      [Boolean(u.phone), "phone number"],
      [Boolean(u.college), "college"],
      [Boolean(u.department), "department"],
      [Boolean(u.year_of_study), "year of study"],
      [Boolean(u.city), "city"],
      [Boolean(u.bio), "About Me bio"],
      [(u.teach_skills || []).length > 0, "a skill you can teach"],
      [(u.learn_skills || []).length > 0, "a skill to learn"],
    ];
    const done = checks.filter((c) => c[0]).length;
    const firstMissing = checks.find((c) => !c[0]);
    return {
      pct: Math.round((done / checks.length) * 100),
      missing: firstMissing ? `Add your ${firstMissing[1]} to boost AI matches!` : "Your profile is 100% complete — ready for top AI matches!",
    };
  }

  function onViewRendered(container) {
    animateCounters(container);
    container.querySelectorAll(".completion-bar-fill[data-pct]").forEach((bar) => {
      requestAnimationFrame(() => {
        bar.style.width = `${bar.dataset.pct}%`;
      });
    });
  }

  function filterLandingCategory(cat, btn) {
    document.querySelectorAll(".lcat-btn").forEach((b) => b.classList.toggle("active", b === btn));
    const cloud = document.getElementById("landing-skill-cloud");
    if (!cloud) return;
    const items = LANDING_SKILLS[cat] || LANDING_SKILLS.All;
    cloud.innerHTML = items
      .map((label, i) => `<span class="landing-skill-chip" style="animation-delay:${i * 35}ms">${label}</span>`)
      .join("");
  }

  function scrollToAuth(tab) {
    const card = document.getElementById("landing-auth-card");
    if (typeof window.switchAuthTab === "function" && tab) window.switchAuthTab(tab);
    if (card) card.scrollIntoView({ behavior: "smooth", block: "center" });
    setTimeout(() => {
      if (tab === "register") document.getElementById("reg-name")?.focus();
      else document.getElementById("login-email")?.focus();
    }, 420);
  }

  window.SkillSwapMotion = {
    skeleton,
    onViewRendered,
    computeProfileCompletion,
    filterLandingCategory,
    scrollToAuth,
  };

  function bootMotion() {
    initAmbientParticles();
    init3DParallax();
    initScrollReveals();
    initRipples();
    const firstBtn = document.querySelector(".lcat-btn.active");
    if (firstBtn) filterLandingCategory("All", firstBtn);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootMotion);
  } else {
    bootMotion();
  }
})();
