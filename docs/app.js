(function () {
  "use strict";

  const DATA = window.EMBODIMENT_DATA;
  if (!DATA) {
    document.getElementById("def-list").innerHTML =
      '<div class="empty-state">Unable to load dataset (<code>data.js</code> missing).</div>';
    return;
  }

  const papersById = new Map(DATA.papers.map((p) => [p.paper_id, p]));

  // Application state
  const state = {
    tab: "explorer",
    viewMode: "defs", // "defs" | "papers"
    search: "",
    source: "all",
    year: "all",
    sort: "year-desc",
    theme: "all",
    keyword: null,
    // Measures tab
    oaSearch: "",
    oaParadigm: "all",
    oaPop: "all",
    oaModality: "all",
    oaMeasureFilter: null,
  };

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function highlight(text, query, kwRegex) {
    let out = esc(text);
    const terms = [];
    if (query && query.trim().length >= 2) {
      const escaped = query.trim().replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      terms.push(new RegExp(`(${escaped})`, "gi"));
    }
    if (kwRegex) {
      terms.push(new RegExp(`(${kwRegex})`, "gi"));
    }
    terms.forEach((rx) => {
      out = out.replace(rx, "<mark>$1</mark>");
    });
    return out;
  }

  function themeBadge(themeOrProfile) {
    const t = themeOrProfile || "";
    if (t === "Phenomenology" || t === "Phenomenology only") {
      return `<span class="badge badge-phen">${esc(t === "Phenomenology" ? "Experimental Phenomenology" : t)}</span>`;
    }
    if (t === "Body representation" || t === "Body representation only") {
      return `<span class="badge badge-body">${esc(t === "Body representation" ? "Body Representation" : t)}</span>`;
    }
    if (t === "Mixed" || t === "Mixed single definition") {
      return `<span class="badge badge-mixed">${esc(t === "Mixed" ? "Mixed" : t)}</span>`;
    }
    if (t === "Multiple themes in same paper" || t === "Multi-theme") {
      return `<span class="badge badge-multi">Multiple themes in same paper</span>`;
    }
    return `<span class="badge badge-undef">${esc(t)}</span>`;
  }

  function themeClass(theme) {
    if (theme === "Phenomenology") return "phen";
    if (theme === "Body representation") return "body";
    if (theme === "Mixed") return "mixed";
    return "";
  }

  function downloadCSV(filename, headers, rows) {
    const csvCell = (val) => {
      const s = String(val ?? "");
      if (/[",\n\r]/.test(s)) return `"${s.replace(/"/g, '""')}"`;
      return s;
    };
    const lines = [headers.map(csvCell).join(",")];
    rows.forEach((r) => lines.push(r.map(csvCell).join(",")));
    const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }

  // -------------------------------------------------------------------------
  // Navigation tabs
  // -------------------------------------------------------------------------
  const tabMap = {
    explorer: { btn: document.getElementById("tab-btn-explorer"), sec: document.getElementById("section-explorer") },
    visuals: { btn: document.getElementById("tab-btn-visuals"), sec: document.getElementById("section-visuals") },
    measures: { btn: document.getElementById("tab-btn-measures"), sec: document.getElementById("section-measures") },
    methods: { btn: document.getElementById("tab-btn-methods"), sec: document.getElementById("section-methods") },
  };

  function switchTab(name) {
    state.tab = name;
    Object.entries(tabMap).forEach(([k, { btn, sec }]) => {
      const on = k === name;
      btn.setAttribute("aria-selected", on ? "true" : "false");
      sec.classList.toggle("active", on);
    });
  }

  Object.entries(tabMap).forEach(([k, { btn }]) => {
    btn.addEventListener("click", () => switchTab(k));
  });

  // -------------------------------------------------------------------------
  // Populate Year select & Filter Chips
  // -------------------------------------------------------------------------
  const yearSelect = document.getElementById("def-year");
  const allYears = Array.from(new Set(DATA.papers.map((p) => p.year).filter(Boolean))).sort((a, b) => b - a);
  allYears.forEach((y) => {
    const opt = document.createElement("option");
    opt.value = String(y);
    opt.textContent = y === 2021 ? "2021 (thru Oct 19)" : String(y);
    yearSelect.appendChild(opt);
  });

  function renderThemeChips() {
    const container = document.getElementById("theme-chips");
    const defsMode = state.viewMode === "defs";
    const items = defsMode
      ? [
          { val: "all", label: `All Themes (${DATA.definitions.length})`, cls: "active" },
          { val: "Phenomenology", label: `Phenomenology (${DATA.summary.theme_counts["Phenomenology"]})`, cls: "active-phen" },
          { val: "Body representation", label: `Body Representation (${DATA.summary.theme_counts["Body representation"]})`, cls: "active-body" },
          { val: "Mixed", label: `Mixed (${DATA.summary.theme_counts["Mixed"]})`, cls: "active-mixed" },
        ]
      : [
          { val: "all", label: `All Papers (${DATA.papers.length})`, cls: "active" },
          { val: "Phenomenology only", label: `Phenomenology only (39)`, cls: "active-phen" },
          { val: "Body representation only", label: `Body rep. only (25)`, cls: "active-body" },
          { val: "Multiple themes in same paper", label: `Multi-theme in 1 paper (18)`, cls: "active-multi" },
          { val: "Mixed single definition", label: `Mixed single def (4)`, cls: "active-mixed" },
          { val: "Undefined (N.A.)", label: `Undefined / N.A. (34)`, cls: "active-undef" },
        ];

    container.innerHTML =
      `<span class="chip-label">Theme</span>` +
      items
        .map((it) => {
          const on = state.theme === it.val;
          return `<button type="button" class="chip ${on ? it.cls : ""}" data-theme="${esc(it.val)}">${esc(it.label)}</button>`;
        })
        .join("");

    container.querySelectorAll("button").forEach((b) => {
      b.addEventListener("click", () => {
        state.theme = b.dataset.theme;
        renderThemeChips();
        renderExplorerList();
      });
    });
  }

  function renderKeywordChips() {
    const container = document.getElementById("keyword-chips");
    const kws = [...DATA.keyword_stats].sort((a, b) => -a.log2_odds_phen_vs_body + b.log2_odds_phen_vs_body);
    container.innerHTML =
      `<span class="chip-label">Keywords</span>` +
      kws
        .map((k) => {
          const on = state.keyword === k.keyword;
          const activeCls =
            k.lexical_group === "Phenomenology"
              ? "active-phen"
              : k.lexical_group === "Body representation"
              ? "active-body"
              : "active-multi";
          return `<button type="button" class="chip chip-kw ${on ? activeCls : ""}" data-kw="${esc(k.keyword)}" title="Phenomenology: ${k.phenomenology}, Body Rep: ${k.body_representation}${k.mixed ? ", Mixed: " + k.mixed : ""}">${esc(k.keyword)} (${k.total})</button>`;
        })
        .join("");

    container.querySelectorAll("button").forEach((b) => {
      b.addEventListener("click", () => {
        state.keyword = state.keyword === b.dataset.kw ? null : b.dataset.kw;
        renderKeywordChips();
        renderExplorerList();
      });
    });
  }

  // -------------------------------------------------------------------------
  // Filter & render Definitions / Papers list
  // -------------------------------------------------------------------------
  function getFilteredItems() {
    const q = state.search.trim().toLowerCase();
    const kwObj = state.keyword ? DATA.keyword_stats.find((k) => k.keyword === state.keyword) : null;

    if (state.viewMode === "defs") {
      let rows = DATA.definitions.filter((d) => {
        if (state.source !== "all" && d.source !== state.source) return false;
        if (state.year !== "all" && String(d.year) !== state.year) return false;
        if (state.theme !== "all" && d.theme !== state.theme) return false;
        if (state.keyword && !d.keywords.includes(state.keyword)) return false;
        if (q) {
          const hay = `${d.title} ${d.authors} ${d.journal} ${d.doi} ${d.definition} ${d.first_order_code} ${d.second_order_code} ${d.subcluster}`.toLowerCase();
          if (!hay.includes(q)) return false;
        }
        return true;
      });
      rows.sort((a, b) => {
        if (state.sort === "year-desc") return (b.year || 0) - (a.year || 0) || a.title.localeCompare(b.title);
        if (state.sort === "year-asc") return (a.year || 0) - (b.year || 0) || a.title.localeCompare(b.title);
        if (state.sort === "author-asc") return a.authors.localeCompare(b.authors);
        if (state.sort === "defs-desc") {
          const pa = papersById.get(a.paper_id)?.definition_count || 0;
          const pb = papersById.get(b.paper_id)?.definition_count || 0;
          return pb - pa || (b.year || 0) - (a.year || 0);
        }
        return 0;
      });
      return { rows, kwRegex: kwObj ? kwObj.regex : null };
    }

    // Papers view
    let rows = DATA.papers.filter((p) => {
      if (state.source !== "all" && p.source !== state.source) return false;
      if (state.year !== "all" && String(p.year) !== state.year) return false;
      if (state.theme !== "all" && p.consistency_profile !== state.theme) return false;
      if (state.keyword && !p.keywords.includes(state.keyword)) return false;
      if (q) {
        const defsBlob = p.definitions.map((d) => `${d.definition} ${d.first_order_code}`).join(" ");
        const hay = `${p.title} ${p.authors} ${p.journal} ${p.doi} ${p.consistency_profile} ${defsBlob}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
    rows.sort((a, b) => {
      if (state.sort === "year-desc") return (b.year || 0) - (a.year || 0) || a.title.localeCompare(b.title);
      if (state.sort === "year-asc") return (a.year || 0) - (b.year || 0) || a.title.localeCompare(b.title);
      if (state.sort === "author-asc") return a.authors.localeCompare(b.authors);
      if (state.sort === "defs-desc") return b.definition_count - a.definition_count || (b.year || 0) - (a.year || 0);
      return 0;
    });
    return { rows, kwRegex: kwObj ? kwObj.regex : null };
  }

  function renderExplorerList() {
    const listEl = document.getElementById("def-list");
    const countEl = document.getElementById("def-results-count");
    const { rows, kwRegex } = getFilteredItems();

    const activeTags = [];
    if (state.theme !== "all") activeTags.push(state.theme);
    if (state.keyword) activeTags.push(`keyword: "${state.keyword}"`);
    if (state.year !== "all") activeTags.push(`year: ${state.year}`);
    if (state.source !== "all") activeTags.push(state.source);
    const suffix = activeTags.length ? ` · filtered by ${esc(activeTags.join(" · "))}` : "";

    if (state.viewMode === "defs") {
      const uniqueP = new Set(rows.map((r) => r.paper_id)).size;
      countEl.innerHTML = `Showing <strong>${rows.length}</strong> of ${DATA.definitions.length} definitions (across <strong>${uniqueP}</strong> papers)${suffix}`;
    } else {
      countEl.innerHTML = `Showing <strong>${rows.length}</strong> of ${DATA.papers.length} papers${suffix}`;
    }

    if (!rows.length) {
      listEl.innerHTML = `<div class="empty-state">No matching records. Try clearing a keyword or theme filter.</div>`;
      return;
    }

    if (state.viewMode === "defs") {
      listEl.innerHTML = rows
        .map((d) => {
          const p = papersById.get(d.paper_id);
          const multiTag =
            p && p.consistency_profile === "Multiple themes in same paper"
              ? `<span class="badge badge-multi">Multi-theme paper (${p.definition_count} defs)</span>`
              : "";
          return `
            <div class="record-row" data-paper-id="${esc(d.paper_id)}" tabindex="0" role="button">
              <div class="record-top">
                <div class="record-meta">
                  <span class="mono-id">${esc(d.def_id)} · ${esc(d.paper_id)}</span>
                  <span>${esc(d.year || "")}</span>
                  <span>·</span>
                  <span>${esc(d.journal)}</span>
                </div>
                <div style="display:flex;gap:6px;flex-wrap:wrap;">
                  ${themeBadge(d.theme)}
                  ${multiTag}
                </div>
              </div>
              <h3 class="record-title">${highlight(d.title, state.search, null)}</h3>
              <p class="record-authors">${highlight(d.authors, state.search, null)}</p>
              <blockquote class="quote-block ${themeClass(d.theme)}">“${highlight(d.definition, state.search, kwRegex)}”</blockquote>
              <div class="coding-line">
                <span><strong>1st-order code</strong> ${highlight(d.first_order_code, state.search, null)}</span>
                <span><strong>Cluster</strong> ${esc(d.subcluster)}</span>
              </div>
            </div>`;
        })
        .join("");
    } else {
      listEl.innerHTML = rows
        .map((p) => {
          const preview =
            p.definitions.length > 0
              ? `<blockquote class="quote-block ${themeClass(p.definitions[0].theme)}">“${highlight(p.definitions[0].definition, state.search, kwRegex)}”${p.definitions.length > 1 ? ` <span style="font-family:var(--font-sans);font-size:12px;color:var(--ink-muted);font-style:normal;">(+${p.definitions.length - 1} more definition${p.definitions.length > 2 ? "s" : ""} — click to inspect)</span>` : ""}</blockquote>`
              : `<div class="coding-line" style="margin-top:6px;"><span><strong>Definition status</strong> Uses the term “embodiment” without providing an explicit or implicit definition (N.A. in Additional file 2).</span></div>`;
          return `
            <div class="record-row" data-paper-id="${esc(p.paper_id)}" tabindex="0" role="button">
              <div class="record-top">
                <div class="record-meta">
                  <span class="mono-id">${esc(p.paper_id)}</span>
                  <span>${esc(p.year || "")}</span>
                  <span>·</span>
                  <span>${esc(p.journal)}</span>
                  <span>·</span>
                  <span>${esc(p.source)}</span>
                </div>
                <div style="display:flex;gap:6px;align-items:center;">
                  <span class="mono-id">${p.definition_count} def${p.definition_count === 1 ? "" : "s"}</span>
                  ${themeBadge(p.consistency_profile)}
                </div>
              </div>
              <h3 class="record-title">${highlight(p.title, state.search, null)}</h3>
              <p class="record-authors">${highlight(p.authors, state.search, null)}</p>
              ${preview}
            </div>`;
        })
        .join("");
    }

    listEl.querySelectorAll(".record-row").forEach((el) => {
      const open = () => openPaperDrawer(el.dataset.paperId);
      el.addEventListener("click", open);
      el.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          open();
        }
      });
    });
  }

  // -------------------------------------------------------------------------
  // Paper Detail Drawer
  // -------------------------------------------------------------------------
  const drawerBackdrop = document.getElementById("paper-drawer-backdrop");
  const drawerCloseBtn = document.getElementById("drawer-close");

  function openPaperDrawer(paperId) {
    const p = papersById.get(paperId);
    if (!p) return;

    document.getElementById("drawer-kicker").textContent = `${p.paper_id} · ${p.year || "n.d."} · ${p.source}`;
    document.getElementById("drawer-title").textContent = p.title;

    const doiLink = p.doi
      ? `<a href="https://doi.org/${encodeURIComponent(p.doi)}" target="_blank" rel="noopener">${esc(p.doi)}</a>`
      : '<span style="color:var(--ink-muted);">Not listed in supplement</span>';

    const defsHtml =
      p.definitions.length === 0
        ? `<div class="drawer-def-card"><p style="margin:0;color:var(--ink-secondary);"><strong>Undefined (N.A.):</strong> This article invokes prosthetic embodiment without providing an explicit or contextual definition in Additional file 2.</p></div>`
        : p.definitions
            .map(
              (d, idx) => `
              <div class="drawer-def-card">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:8px;">
                  <span class="mono-id">Definition ${idx + 1} of ${p.definitions.length} (${esc(d.def_id)})</span>
                  ${themeBadge(d.theme)}
                </div>
                <blockquote class="quote-block ${themeClass(d.theme)}" style="margin-top:0;">“${esc(d.definition)}”</blockquote>
                <div style="display:grid;gap:6px;font-size:12.5px;margin-top:10px;">
                  <div><strong style="color:var(--ink-muted);text-transform:uppercase;font-size:11px;letter-spacing:0.04em;">First-order code:</strong> ${esc(d.first_order_code)}</div>
                  <div><strong style="color:var(--ink-muted);text-transform:uppercase;font-size:11px;letter-spacing:0.04em;">Second-order code:</strong> ${esc(d.second_order_code)}</div>
                  <div><strong style="color:var(--ink-muted);text-transform:uppercase;font-size:11px;letter-spacing:0.04em;">Conceptual cluster:</strong> ${esc(d.subcluster)}</div>
                  ${
                    d.keywords.length
                      ? `<div><strong style="color:var(--ink-muted);text-transform:uppercase;font-size:11px;letter-spacing:0.04em;">Matched keywords:</strong> ${d.keywords
                          .map((kw) => `<span class="pop-tag" style="margin-left:4px;">${esc(kw)}</span>`)
                          .join("")}</div>`
                      : ""
                  }
                </div>
              </div>`
            )
            .join("");

    document.getElementById("drawer-body").innerHTML = `
      <dl class="drawer-meta-grid">
        <div><dt>Authors</dt><dd>${esc(p.authors)}</dd></div>
        <div><dt>Journal / Venue</dt><dd>${esc(p.journal)}</dd></div>
        <div><dt>DOI</dt><dd>${doiLink}</dd></div>
        <div><dt>Consistency Profile</dt><dd>${themeBadge(p.consistency_profile)}</dd></div>
      </dl>
      <h4 style="font-size:12px;text-transform:uppercase;letter-spacing:0.05em;color:var(--ink-muted);margin:0 0 10px;">
        Extracted Definitions &amp; Braun–Clarke Coding (${p.definitions.length})
      </h4>
      ${defsHtml}
    `;

    drawerBackdrop.classList.add("open");
    drawerCloseBtn.focus();
  }

  function closeDrawer() {
    drawerBackdrop.classList.remove("open");
  }

  drawerCloseBtn.addEventListener("click", closeDrawer);
  drawerBackdrop.addEventListener("click", (e) => {
    if (e.target === drawerBackdrop) closeDrawer();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && drawerBackdrop.classList.contains("open")) closeDrawer();
  });

  // -------------------------------------------------------------------------
  // Explorer control wiring
  // -------------------------------------------------------------------------
  const defSearch = document.getElementById("def-search");
  const defSearchClear = document.getElementById("def-search-clear");
  defSearch.addEventListener("input", () => {
    state.search = defSearch.value;
    defSearchClear.classList.toggle("visible", state.search.length > 0);
    renderExplorerList();
  });
  defSearchClear.addEventListener("click", () => {
    defSearch.value = "";
    state.search = "";
    defSearchClear.classList.remove("visible");
    renderExplorerList();
    defSearch.focus();
  });

  document.getElementById("def-source").addEventListener("change", (e) => {
    state.source = e.target.value;
    renderExplorerList();
  });
  yearSelect.addEventListener("change", (e) => {
    state.year = e.target.value;
    renderExplorerList();
  });
  document.getElementById("def-sort").addEventListener("change", (e) => {
    state.sort = e.target.value;
    renderExplorerList();
  });

  document.getElementById("view-defs").addEventListener("click", () => {
    state.viewMode = "defs";
    state.theme = "all";
    document.getElementById("view-defs").classList.add("active");
    document.getElementById("view-papers").classList.remove("active");
    renderThemeChips();
    renderExplorerList();
  });
  document.getElementById("view-papers").addEventListener("click", () => {
    state.viewMode = "papers";
    state.theme = "all";
    document.getElementById("view-papers").classList.add("active");
    document.getElementById("view-defs").classList.remove("active");
    renderThemeChips();
    renderExplorerList();
  });

  document.getElementById("reset-filters").addEventListener("click", () => {
    state.search = "";
    state.source = "all";
    state.year = "all";
    state.theme = "all";
    state.keyword = null;
    defSearch.value = "";
    defSearchClear.classList.remove("visible");
    document.getElementById("def-source").value = "all";
    yearSelect.value = "all";
    renderThemeChips();
    renderKeywordChips();
    renderExplorerList();
  });

  document.getElementById("export-defs-csv").addEventListener("click", () => {
    const { rows } = getFilteredItems();
    if (state.viewMode === "defs") {
      downloadCSV(
        "prosthetic_embodiment_definitions_filtered.csv",
        ["def_id", "paper_id", "year", "authors", "title", "journal", "doi", "definition", "first_order_code", "second_order_code", "theme", "subcluster"],
        rows.map((d) => [d.def_id, d.paper_id, d.year, d.authors, d.title, d.journal, d.doi, d.definition, d.first_order_code, d.second_order_code, d.theme, d.subcluster])
      );
    } else {
      downloadCSV(
        "prosthetic_embodiment_papers_filtered.csv",
        ["paper_id", "year", "authors", "title", "journal", "doi", "source", "definition_count", "consistency_profile"],
        rows.map((p) => [p.paper_id, p.year, p.authors, p.title, p.journal, p.doi, p.source, p.definition_count, p.consistency_profile])
      );
    }
  });

  // -------------------------------------------------------------------------
  // Section 2: Interactive Keyword Divergence & Temporal Chart
  // -------------------------------------------------------------------------
  function renderInteractiveVisuals() {
    // 1. Diverging keywords
    const kwEl = document.getElementById("interactive-kw-chart");
    const kws = [...DATA.keyword_stats].sort((a, b) => b.log2_odds_phen_vs_body - a.log2_odds_phen_vs_body);
    const maxCnt = 24;
    kwEl.innerHTML =
      `<div class="kw-chart-row" style="cursor:default;font-size:11.5px;font-weight:700;color:var(--ink-muted);border-bottom:1px solid var(--rule);padding-bottom:8px;margin-bottom:4px;">
        <div style="text-align:right;color:var(--phen);">← Phenomenology (n = 71)</div>
        <div style="text-align:center;">Term</div>
        <div style="text-align:left;color:var(--body);">Body Representation (n = 49) →</div>
        <div style="text-align:right;">log₂OR</div>
      </div>` +
      kws
        .map((k) => {
          const pW = (k.phenomenology / maxCnt) * 100;
          const bW = (k.body_representation / maxCnt) * 100;
          const isBridge = k.lexical_group === "Bridging";
          const sign = k.log2_odds_phen_vs_body >= 0 ? "+" : "";
          return `
            <div class="kw-chart-row ${isBridge ? "bridging" : ""}" data-kw="${esc(k.keyword)}" title="Click to filter definitions mentioning ${esc(k.keyword)}">
              <div class="kw-bar-left">
                <span class="kw-num phen">${k.phenomenology || ""}</span>
                <div class="kw-track left"><div class="kw-fill phen" style="width:${pW}%;"></div></div>
              </div>
              <div class="kw-term">${esc(k.keyword)}</div>
              <div class="kw-bar-right">
                <div class="kw-track right"><div class="kw-fill body" style="width:${bW}%;"></div></div>
                <span class="kw-num body">${k.body_representation || ""}</span>
              </div>
              <div class="kw-or">${sign}${k.log2_odds_phen_vs_body.toFixed(1)}</div>
            </div>`;
        })
        .join("");

    kwEl.querySelectorAll(".kw-chart-row[data-kw]").forEach((row) => {
      row.addEventListener("click", () => {
        state.viewMode = "defs";
        state.theme = "all";
        state.keyword = row.dataset.kw;
        document.getElementById("view-defs").classList.add("active");
        document.getElementById("view-papers").classList.remove("active");
        renderThemeChips();
        renderKeywordChips();
        renderExplorerList();
        switchTab("explorer");
        window.scrollTo({ top: 0, behavior: "smooth" });
      });
    });

    // 2. Interactive Timeline (2004-2021)
    const byYr = new Map();
    DATA.papers.forEach((p) => {
      if (!byYr.has(p.year)) byYr.set(p.year, { year: p.year, phen: 0, body: 0, multi: 0, undef: 0 });
      const rec = byYr.get(p.year);
      if (p.consistency_profile === "Phenomenology only") rec.phen++;
      else if (p.consistency_profile === "Body representation only") rec.body++;
      else if (p.consistency_profile === "Undefined (N.A.)") rec.undef++;
      else rec.multi++;
    });
    const yrList = Array.from(byYr.values()).sort((a, b) => a.year - b.year);
    const maxY = 20;
    const tlContainer = document.getElementById("interactive-timeline");

    const colsHtml = yrList
      .map((d) => {
        const tot = d.phen + d.body + d.multi + d.undef;
        const pxPerUnit = 155 / maxY;
        const seg = (val, col) =>
          val ? `<div class="tl-seg" style="height:${Math.max(4, val * pxPerUnit)}px;background:${col};"></div>` : "";
        return `
          <div class="tl-col" data-year="${d.year}">
            <div class="tl-total">${tot}</div>
            <div class="tl-stack">
              ${seg(d.phen, "#1d4ed8")}
              ${seg(d.body, "#c2410c")}
              ${seg(d.multi, "#d97706")}
              ${seg(d.undef, "#94a3b8")}
            </div>
          </div>`;
      })
      .join("");

    const lblsHtml = yrList
      .map((d) => `<div class="tl-yr">${d.year === 2021 ? "2021*" : d.year}</div>`)
      .join("");

    tlContainer.innerHTML = `
      <div class="tl-wrap">
        <div class="tl-grid">${colsHtml}</div>
        <div class="tl-labels">${lblsHtml}</div>
      </div>
      <div class="tl-readout" id="tl-readout">
        <span>Hover a year to inspect counts; click any bar to filter the Papers view to that year.</span>
        <span>
          <span style="color:var(--phen);font-weight:600;">■ Phen.</span> ·
          <span style="color:var(--body);font-weight:600;">■ Body Rep.</span> ·
          <span style="color:var(--multi);font-weight:600;">■ Multi/Mix</span> ·
          <span style="color:var(--undef);font-weight:600;">■ Undefined</span>
        </span>
      </div>`;

    const readout = document.getElementById("tl-readout");
    tlContainer.querySelectorAll(".tl-col").forEach((col) => {
      const y = Number(col.dataset.year);
      const d = byYr.get(y);
      const tot = d.phen + d.body + d.multi + d.undef;
      col.addEventListener("mouseenter", () => {
        readout.firstElementChild.innerHTML = `<strong>${y}${y === 2021 ? "*" : ""} (${tot} papers)</strong> — Phenomenology: ${d.phen} · Body Rep.: ${d.body} · Multi/Mixed: ${d.multi} · Undefined (N.A.): <strong>${d.undef}</strong>`;
      });
      col.addEventListener("click", () => {
        state.viewMode = "papers";
        state.year = String(y);
        state.theme = "all";
        state.keyword = null;
        yearSelect.value = String(y);
        document.getElementById("view-papers").classList.add("active");
        document.getElementById("view-defs").classList.remove("active");
        renderThemeChips();
        renderKeywordChips();
        renderExplorerList();
        switchTab("explorer");
        window.scrollTo({ top: 0, behavior: "smooth" });
      });
    });
  }

  // -------------------------------------------------------------------------
  // Section 3: Ownership & Agency Measures (MOESM4)
  // -------------------------------------------------------------------------
  function renderClinicalMeasuresBars() {
    const el = document.getElementById("clinical-measures-bars");
    const maxTot = 90;
    el.innerHTML = DATA.clinical_measures
      .map((m) => {
        const tot = m.ab + m.lanp + m.lawp;
        const isOwn = m.modality.includes("ownership");
        const tagCls = isOwn ? "badge-phen" : "badge-body";
        const shortMod = m.modality.startsWith("Explicit") ? "Exp." : "Imp.";
        const seg = (val, col) =>
          val ? `<div class="cm-seg" style="width:${Math.max(1.2, (val / maxTot) * 100)}%;background:${col};" title="${val}"></div>` : "";
        return `
          <div class="cm-row" data-measure="${esc(m.measure.split(" ")[0])}" title="Click to filter 98-study table">
            <div class="cm-name">
              <span class="badge ${tagCls}" style="font-size:10px;padding:1px 6px;">${shortMod}</span>
              <span>${esc(m.measure)}</span>
            </div>
            <div class="cm-bars">
              ${seg(m.ab, "#94a3b8")}
              ${seg(m.lanp, "#d97706")}
              ${seg(m.lawp, "#0f766e")}
            </div>
            <div class="cm-count">${tot} <span style="color:var(--mixed);">(LAwP=${m.lawp})</span></div>
          </div>`;
      })
      .join("");

    el.querySelectorAll(".cm-row").forEach((r) => {
      r.addEventListener("click", () => {
        const term = r.dataset.measure.toLowerCase();
        const searchBox = document.getElementById("oa-search");
        const mapped = term === "questionnaires" ? "questionnaire" : term === "skin" ? "temperature" : term === "phantom-limb" ? "phantom limb" : term;
        searchBox.value = mapped;
        state.oaSearch = mapped;
        document.getElementById("oa-search-clear").classList.add("visible");
        renderOAStudies();
      });
    });
  }

  function getFilteredOAStudies() {
    const q = state.oaSearch.trim().toLowerCase();
    return DATA.oa_studies.filter((s) => {
      if (state.oaParadigm !== "all" && s.paradigm_category !== state.oaParadigm) return false;
      if (state.oaPop === "lawp" && !s.has_lawp) return false;
      if (state.oaPop === "lanp" && !s.has_lanp) return false;
      if (state.oaPop === "ab-only" && !(s.has_ab && !s.has_lanp && !s.has_lawp)) return false;
      if (state.oaModality !== "all" && !s.modalities.includes(state.oaModality)) return false;
      if (q) {
        const hay = `${s.title} ${s.authors} ${s.paradigm_raw} ${s.paradigm_category} ${s.measures.join(" ")}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }

  function renderOAStudies() {
    const rows = getFilteredOAStudies();
    document.getElementById("oa-results-count").innerHTML = `Showing <strong>${rows.length}</strong> of ${DATA.oa_studies.length} experimental studies`;
    const tbody = document.getElementById("oa-tbody");
    if (!rows.length) {
      tbody.innerHTML = `<tr><td colspan="5" class="empty-state">No studies match these filters.</td></tr>`;
      return;
    }
    tbody.innerHTML = rows
      .map((s) => {
        const pops = [];
        if (s.able_bodied) pops.push(`<span class="pop-tag">AB: ${esc(s.able_bodied)}</span>`);
        if (s.la_no_prosthesis) pops.push(`<span class="pop-tag lanp">LAnP: ${esc(s.la_no_prosthesis)}</span>`);
        if (s.la_with_prosthesis) pops.push(`<span class="pop-tag lawp">LAwP: ${esc(s.la_with_prosthesis)}</span>`);
        const pBadgeCls =
          s.paradigm_category === "Rubber Hand Illusion (RHI)"
            ? "badge-phen"
            : s.paradigm_category === "Prosthetics in the Loop"
            ? "badge-mixed"
            : "badge-multi";
        return `
          <tr>
            <td class="mono-id">${esc(s.year || "")}</td>
            <td>
              <div style="font-weight:600;color:var(--ink);margin-bottom:2px;">${highlight(s.title, state.oaSearch, null)}</div>
              <div style="font-size:12px;color:var(--ink-muted);">${highlight(s.authors, state.oaSearch, null)}</div>
            </td>
            <td>
              <span class="badge ${pBadgeCls}" style="margin-bottom:4px;">${esc(s.paradigm_category)}</span>
              <div style="font-size:12px;color:var(--ink-muted);">${esc(s.paradigm_raw)}</div>
            </td>
            <td><div class="pop-tags">${pops.join("") || '<span class="pop-tag">—</span>'}</div></td>
            <td style="font-size:12px;color:var(--ink-secondary);">${highlight(s.measures.join(" · "), state.oaSearch, null)}</td>
          </tr>`;
      })
      .join("");
  }

  const oaSearch = document.getElementById("oa-search");
  const oaSearchClear = document.getElementById("oa-search-clear");
  oaSearch.addEventListener("input", () => {
    state.oaSearch = oaSearch.value;
    oaSearchClear.classList.toggle("visible", state.oaSearch.length > 0);
    renderOAStudies();
  });
  oaSearchClear.addEventListener("click", () => {
    oaSearch.value = "";
    state.oaSearch = "";
    oaSearchClear.classList.remove("visible");
    renderOAStudies();
  });
  document.getElementById("oa-paradigm").addEventListener("change", (e) => {
    state.oaParadigm = e.target.value;
    renderOAStudies();
  });
  document.getElementById("oa-pop").addEventListener("change", (e) => {
    state.oaPop = e.target.value;
    renderOAStudies();
  });
  document.getElementById("oa-modality").addEventListener("change", (e) => {
    state.oaModality = e.target.value;
    renderOAStudies();
  });
  document.getElementById("oa-reset").addEventListener("click", () => {
    state.oaSearch = "";
    state.oaParadigm = "all";
    state.oaPop = "all";
    state.oaModality = "all";
    oaSearch.value = "";
    oaSearchClear.classList.remove("visible");
    document.getElementById("oa-paradigm").value = "all";
    document.getElementById("oa-pop").value = "all";
    document.getElementById("oa-modality").value = "all";
    renderOAStudies();
  });
  document.getElementById("export-oa-csv").addEventListener("click", () => {
    const rows = getFilteredOAStudies();
    downloadCSV(
      "ownership_agency_studies_filtered.csv",
      ["study_id", "year", "authors", "title", "paradigm_category", "paradigm_raw", "able_bodied", "la_no_prosthesis", "la_with_prosthesis", "measures"],
      rows.map((s) => [s.study_id, s.year, s.authors, s.title, s.paradigm_category, s.paradigm_raw, s.able_bodied, s.la_no_prosthesis, s.la_with_prosthesis, s.measures.join("; ")])
    );
  });

  // -------------------------------------------------------------------------
  // Copy buttons (Protocol & BibTeX)
  // -------------------------------------------------------------------------
  document.querySelectorAll(".copy-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const txt = btn.dataset.copy || "";
      try {
        await navigator.clipboard.writeText(txt);
        const old = btn.textContent;
        btn.textContent = "Copied";
        setTimeout(() => (btn.textContent = old), 1400);
      } catch (_) {
        btn.textContent = "Select text";
      }
    });
  });

  // Initial render
  renderThemeChips();
  renderKeywordChips();
  renderExplorerList();
  renderInteractiveVisuals();
  renderClinicalMeasuresBars();
  renderOAStudies();
})();
