(() => {
  const MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
  ];
  const LAYER_BADGES = {
    rest: { label: "休", cls: "badge-rest" },
    work: { label: "班", cls: "badge-work" },
    festival: { label: "农历", cls: "badge-festival" },
    "solar-term": { label: "节气", cls: "badge-solar-term" },
  };

  const root = document.documentElement;
  const themeMeta = document.getElementById("theme-color-meta");
  const liveStatus = document.getElementById("live-status");

  function announce(msg) {
    if (!liveStatus) return;
    liveStatus.textContent = "";
    requestAnimationFrame(() => {
      liveStatus.textContent = msg;
    });
  }

  function resolveInitialTheme() {
    const params = new URLSearchParams(window.location.search);
    const fromUrl = params.get("theme");
    if (fromUrl === "light" || fromUrl === "dark") return fromUrl;
    try {
      const saved = window.localStorage.getItem("cn-calendar-theme");
      if (saved === "light" || saved === "dark") return saved;
    } catch {
      // ignore storage restrictions
    }
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }

  function applyTheme(theme, persist = false) {
    root.setAttribute("data-theme", theme);
    if (themeMeta) {
      themeMeta.setAttribute("content", theme === "dark" ? "#131312" : "#f3f2ee");
    }
    if (persist) {
      try {
        window.localStorage.setItem("cn-calendar-theme", theme);
      } catch {
        // ignore storage restrictions
      }
      syncUrl({ theme });
    }
  }

  function syncUrl(patch) {
    const url = new URL(window.location.href);
    Object.entries(patch).forEach(([k, v]) => {
      if (v === null || v === undefined || v === "") {
        url.searchParams.delete(k);
      } else {
        url.searchParams.set(k, String(v));
      }
    });
    window.history.replaceState(null, "", url.toString());
  }

  applyTheme(resolveInitialTheme(), false);

  const themeBtn = document.getElementById("theme-toggle");
  if (themeBtn) {
    themeBtn.addEventListener("click", () => {
      const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      applyTheme(next, true);
      announce(`Switched to ${next} theme.`);
    });
  }

  // Blur-bridge copy buttons
  document.querySelectorAll(".copy-btn").forEach((btn) => {
    const labelEl = btn.querySelector(".btn-label");
    const defaultLabel = labelEl ? labelEl.textContent : "Copy";
    let timer = null;

    btn.addEventListener("click", async () => {
      const url = btn.getAttribute("data-url");
      if (!url) return;
      try {
        await navigator.clipboard.writeText(url);
      } catch {
        window.prompt("Copy ICS subscription URL:", url);
        return;
      }

      if (timer) clearTimeout(timer);
      btn.classList.add("is-swapping");
      setTimeout(() => {
        if (labelEl) labelEl.textContent = "Copied";
        btn.classList.remove("is-swapping");
        btn.classList.add("copied");
      }, 70);
      announce(`Copied ${url} to clipboard.`);

      timer = setTimeout(() => {
        btn.classList.add("is-swapping");
        setTimeout(() => {
          if (labelEl) labelEl.textContent = defaultLabel;
          btn.classList.remove("is-swapping", "copied");
        }, 70);
      }, 1600);
    });
  });

  // Interactive Year & Layer Explorer
  const listEl = document.getElementById("explorer-list");
  const noticeEl = document.getElementById("explorer-notice");
  const yearButtons = [...document.querySelectorAll(".year-tab")];
  const layerButtons = [...document.querySelectorAll(".layer-pill")];

  const state = {
    data: null,
    year: "2027",
    layer: "all",
  };

  function formatDateSpan(ev) {
    const s = ev.start.slice(5).replace("-", "/");
    if (ev.days <= 1) return s;
    return `${s} – ${ev.end.slice(5).replace("-", "/")}`;
  }

  function renderExplorer() {
    if (!state.data || !listEl) return;
    const allForYear = state.data.years[state.year] || [];
    const statutoryYears = new Set((state.data.statutory_years || []).map(String));

    yearButtons.forEach((b) => {
      b.setAttribute("aria-pressed", String(b.dataset.year === state.year));
    });
    layerButtons.forEach((b) => {
      b.setAttribute("aria-pressed", String(b.dataset.layer === state.layer));
    });

    const counts = { all: allForYear.length, rest: 0, work: 0, festival: 0, "solar-term": 0 };
    allForYear.forEach((ev) => {
      if (counts[ev.layer] !== undefined) counts[ev.layer] += 1;
    });
    document.querySelectorAll(".pill-count").forEach((el) => {
      const k = el.getAttribute("data-count");
      if (k && counts[k] !== undefined) el.textContent = String(counts[k]);
    });

    if (noticeEl) {
      if (!statutoryYears.has(state.year)) {
        noticeEl.hidden = false;
        noticeEl.textContent = `State Council statutory holidays for ${state.year} have not been published yet. Showing official Hong Kong Observatory lunar festivals and 24 solar terms.`;
      } else {
        noticeEl.hidden = true;
        noticeEl.textContent = "";
      }
    }

    const filtered =
      state.layer === "all"
        ? allForYear
        : allForYear.filter((ev) => ev.layer === state.layer);

    if (!filtered.length) {
      listEl.innerHTML = `<div class="explorer-empty">No events in this layer for ${state.year}.</div>`;
      return;
    }

    const byMonth = new Map();
    filtered.forEach((ev) => {
      const m = Number(ev.start.slice(5, 7));
      if (!byMonth.has(m)) byMonth.set(m, []);
      byMonth.get(m).push(ev);
    });

    const frag = document.createDocumentFragment();
    for (const [monthIdx, items] of byMonth.entries()) {
      const group = document.createElement("div");
      group.className = "month-group";

      const head = document.createElement("div");
      head.className = "month-header";
      const monthName = document.createElement("span");
      monthName.textContent = `${MONTHS[monthIdx - 1]} ${state.year}`;
      const monthNum = document.createElement("span");
      monthNum.textContent = String(monthIdx).padStart(2, "0");
      head.append(monthName, monthNum);
      group.appendChild(head);

      items.forEach((ev) => {
        const row = document.createElement("div");
        row.className = "event-row";

        const dateEl = document.createElement("div");
        dateEl.className = "event-date";
        dateEl.textContent = formatDateSpan(ev);

        const mainEl = document.createElement("div");
        mainEl.className = "event-main";

        const titleEl = document.createElement("span");
        titleEl.className = "event-title";
        titleEl.textContent = ev.summary;
        mainEl.appendChild(titleEl);

        if (ev.citation) {
          const citeEl = document.createElement("span");
          citeEl.className = "event-citation";
          citeEl.textContent = ev.citation;
          mainEl.appendChild(citeEl);
        }

        const badgeMeta = LAYER_BADGES[ev.layer] || { label: ev.layer, cls: "" };
        const badgeEl = document.createElement("span");
        badgeEl.className = `layer-badge ${badgeMeta.cls}`;
        badgeEl.textContent = ev.layer === "rest" && ev.days > 1 ? `${badgeMeta.label} ${ev.days}d` : badgeMeta.label;

        row.append(dateEl, mainEl, badgeEl);
        group.appendChild(row);
      });

      frag.appendChild(group);
    }

    listEl.innerHTML = "";
    listEl.appendChild(frag);
  }

  yearButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      state.year = btn.dataset.year || "2027";
      syncUrl({ year: state.year });
      renderExplorer();
    });
  });

  layerButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      state.layer = btn.dataset.layer || "all";
      syncUrl({ layer: state.layer === "all" ? null : state.layer });
      renderExplorer();
    });
  });

  async function initExplorer() {
    if (!listEl) return;
    try {
      const resp = await fetch("./events.json");
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      state.data = await resp.json();

      const params = new URLSearchParams(window.location.search);
      const qYear = params.get("year");
      const qLayer = params.get("layer");
      if (qYear && state.data.years[qYear]) {
        state.year = qYear;
      } else if (state.data.years["2027"]) {
        state.year = "2027";
      } else {
        state.year = Object.keys(state.data.years)[0] || "2027";
      }
      if (qLayer && ["all", "rest", "work", "festival", "solar-term"].includes(qLayer)) {
        state.layer = qLayer;
      }
      renderExplorer();
    } catch (err) {
      listEl.innerHTML = `<div class="explorer-empty">Unable to load events.json (${String(err)}).</div>`;
    }
  }

  initExplorer();
})();
