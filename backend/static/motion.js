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
    if (!root || isReduced()) return;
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

  function onViewRendered(container, view) {
    animateCounters(container);
    container.querySelectorAll(".completion-bar-fill[data-pct]").forEach((bar) => {
      requestAnimationFrame(() => {
        bar.style.width = `${bar.dataset.pct}%`;
      });
    });

    // Stagger cards/sections smoothly across every tab
    if (!isReduced()) {
      const items = container.querySelectorAll(
        ".welcome-banner, .profile-banner, .completion-card, .stat-card, .card, .match-card, .badge-card, .lb-row, .cert-card, .chat-item"
      );
      items.forEach((el, idx) => {
        if (idx < 14) {
          el.style.setProperty("--si", String(idx));
          el.classList.remove("stagger-in");
          void el.offsetWidth;
          el.classList.add("stagger-in");
        }
      });

      // Animate compatibility bars inside Explore from 0 -> target
      container.querySelectorAll(".match-bar-fill").forEach((bar) => {
        const targetW = bar.style.width;
        if (!targetW) return;
        bar.style.width = "0%";
        requestAnimationFrame(() => {
          requestAnimationFrame(() => { bar.style.width = targetW; });
        });
      });
    }

    // Attach subtle 3D mouse-tilt on Explore match cards (desktop only)
    if (view === "explore") initCard3DTilt(container);
    updateMobileNavIndicator(view);
  }

  function isReduced() {
    return prefersReduced() || document.documentElement.classList.contains("reduce-motion");
  }

  function launchCrossSlide(container, dir) {
    if (!container || isReduced()) return;
    const stage = document.getElementById("view-stage") || container.parentElement;
    if (!stage) return;

    // Remove any stale ghosts so rapid clicks never overlap
    stage.querySelectorAll(".view-ghost").forEach((g) => g.remove());

    // Snapshot outgoing screen into a visual-only layer (non-interactive, aria-hidden)
    const ghost = container.cloneNode(true);
    ghost.removeAttribute("id");
    ghost.setAttribute("aria-hidden", "true");
    ghost.className = `view-container view-ghost ${dir === "backward" ? "ghost-out-right" : "ghost-out-left"}`;
    ghost.querySelectorAll("[id]").forEach((el) => el.removeAttribute("id"));
    ghost.querySelectorAll("input, button, select, textarea, a").forEach((el) => {
      el.setAttribute("tabindex", "-1");
      el.disabled = true;
    });
    stage.appendChild(ghost);

    // Subtle directional glowing gradient sweep across the stage
    const sweep = document.getElementById("tab-aura-sweep");
    if (sweep) {
      sweep.classList.remove("sweep-left", "sweep-right");
      void sweep.offsetWidth;
      sweep.classList.add(dir === "backward" ? "sweep-right" : "sweep-left");
    }

    setTimeout(() => ghost.remove(), 440);
  }

  function playTabExit(container, dir) {
    if (!container || isReduced()) return Promise.resolve();
    launchCrossSlide(container, dir);
    return Promise.resolve();
  }

  function playTabEnter(container, dir) {
    if (!container || isReduced()) return;
    const cls = dir === "backward" ? "view-slide-in-left" : "view-slide-in-right";
    container.classList.remove("tab-exit-left", "tab-exit-right", "tab-enter-left", "tab-enter-right", "view-slide-in-left", "view-slide-in-right");
    void container.offsetWidth;
    container.classList.add(cls);
    setTimeout(() => container.classList.remove(cls), 460);
  }

  function animateTopbarTitle(titleEl, subEl) {
    if (isReduced()) return;
    [titleEl, subEl].forEach((el) => {
      if (!el) return;
      el.classList.remove("topbar-title-anim");
      void el.offsetWidth;
      el.classList.add("topbar-title-anim");
    });
  }

  function updateMobileNavIndicator(view) {
    const nav = document.getElementById("mobile-nav");
    const slider = document.getElementById("mnav-slider");
    if (!nav || !slider) return;
    const activeBtn = nav.querySelector(`.mnav-item[data-view="${view}"]`);
    if (!activeBtn) {
      slider.style.opacity = "0";
      return;
    }
    const navRect = nav.getBoundingClientRect();
    const pill = activeBtn.querySelector(".mnav-pill") || activeBtn;
    const pillRect = pill.getBoundingClientRect();
    if (!navRect.width || !pillRect.width) return;
    const leftOffset = pillRect.left - navRect.left - 6;
    slider.style.opacity = "1";
    slider.style.width = `${Math.round(pillRect.width)}px`;
    slider.style.transform = `translate3d(${Math.round(leftOffset)}px, 0, 0)`;
  }

  function initCard3DTilt(root) {
    if (!root || isReduced() || window.matchMedia("(pointer: coarse)").matches) return;
    root.querySelectorAll(".match-card").forEach((card) => {
      if (card.dataset.tiltBound) return;
      card.dataset.tiltBound = "1";
      card.addEventListener("mousemove", (e) => {
        const r = card.getBoundingClientRect();
        const px = (e.clientX - r.left) / r.width - 0.5;
        const py = (e.clientY - r.top) / r.height - 0.5;
        card.style.transform = `perspective(800px) rotateY(${(px * 6).toFixed(2)}deg) rotateX(${(-py * 5).toFixed(2)}deg) translateY(-4px)`;
      });
      card.addEventListener("mouseleave", () => {
        card.style.transform = "";
      });
    });
  }

  function initSwipeTabs() {
    const tabs = ["home", "explore", "requests", "chat", "profile"];
    let sx = 0, sy = 0, tracking = false, dragged = false;

    const getContainer = () => document.getElementById("view-container");

    document.addEventListener("touchstart", (e) => {
      const shell = document.getElementById("app-shell");
      if (!shell || shell.classList.contains("hidden") || isReduced()) return;
      const t = e.target;
      if (
        !t.closest("#view-container") ||
        t.closest("input, textarea, select, button, .tabs, .status-strip, .chat-messages, .modal-overlay, .meeting-overlay")
      ) {
        tracking = false;
        return;
      }
      if (e.touches.length !== 1) return;
      sx = e.touches[0].clientX;
      sy = e.touches[0].clientY;
      tracking = true;
      dragged = false;
    }, { passive: true });

    document.addEventListener("touchmove", (e) => {
      if (!tracking) return;
      const touch = e.touches?.[0];
      if (!touch) return;
      const dx = touch.clientX - sx;
      const dy = touch.clientY - sy;
      if (Math.abs(dy) > Math.abs(dx) * 1.1 && !dragged) {
        tracking = false;
        return;
      }
      if (Math.abs(dx) > 14) {
        dragged = true;
        const c = getContainer();
        if (c) {
          const clamped = Math.max(-72, Math.min(72, dx * 0.42));
          c.style.transition = "none";
          c.style.transform = `translate3d(${clamped}px, 0, 0) scale(${(1 - Math.abs(clamped) / 1400).toFixed(3)})`;
          c.style.opacity = String((1 - Math.abs(clamped) / 260).toFixed(2));
        }
      }
    }, { passive: true });

    const finishSwipe = (endX, endY) => {
      if (!tracking) return;
      tracking = false;
      const c = getContainer();
      if (c) {
        c.style.transition = "transform 220ms cubic-bezier(0.22, 1, 0.36, 1), opacity 220ms ease";
        c.style.transform = "";
        c.style.opacity = "";
        setTimeout(() => { if (c) c.style.transition = ""; }, 240);
      }
      if (!dragged) return;
      const dx = endX - sx;
      const dy = endY - sy;
      if (Math.abs(dx) < 64 || Math.abs(dx) < Math.abs(dy) * 1.4) return;
      if (typeof window.navigate !== "function" || !window.state) return;
      const curIdx = tabs.indexOf(window.state.view);
      if (curIdx === -1) return;
      // Circular swipe wrap between all 5 tabs!
      const nextIdx = dx < 0 ? (curIdx + 1) % tabs.length : (curIdx - 1 + tabs.length) % tabs.length;
      window.navigate(tabs[nextIdx]);
    };

    document.addEventListener("touchend", (e) => {
      const touch = e.changedTouches?.[0];
      if (touch) finishSwipe(touch.clientX, touch.clientY);
    }, { passive: true });

    document.addEventListener("touchcancel", () => finishSwipe(sx, sy), { passive: true });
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
    playTabExit,
    playTabEnter,
    launchCrossSlide,
    animateTopbarTitle,
    updateMobileNavIndicator,
  };

  function bootMotion() {
    initAmbientParticles();
    init3DParallax();
    initScrollReveals();
    initRipples();
    initSwipeTabs();
    window.addEventListener("resize", () => {
      if (window.state?.view) updateMobileNavIndicator(window.state.view);
    });
    const firstBtn = document.querySelector(".lcat-btn.active");
    if (firstBtn) filterLandingCategory("All", firstBtn);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootMotion);
  } else {
    bootMotion();
  }
})();
