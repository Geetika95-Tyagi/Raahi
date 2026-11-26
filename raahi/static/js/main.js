/* Raahi front-end: dynamic browsing, quick planner, range labels, map. */
(function () {
  "use strict";

  const STATIC = "/static/img/scenes/";

  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  const inr = (n) => "₹" + Number(n).toLocaleString("en-IN");

  function debounce(fn, ms) {
    let t;
    return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); };
  }

  function destCard(d) {
    const reason = d.reason ? `<div class="reason">✨ ${esc(d.reason)}</div>` : "";
    return `<a class="card" href="/destination/${d.id}">
      <div class="card-media">
        <img src="${STATIC}${esc(d.scene)}.svg" alt="${esc(d.category)} illustration" loading="lazy" style="filter: hue-rotate(${(d.id * 47) % 70 - 35}deg) saturate(1.15)">
        <span class="chip" style="background:${esc(d.color)}">${esc(d.icon)} ${esc(d.category)}</span>
        <span class="score">${esc(d.rating)}</span>
      </div>
      <div class="card-body">
        <h3>${esc(d.name)}</h3>
        <div class="loc">📍 ${esc(d.city)}, ${esc(d.state)}</div>
        ${reason}
        <div class="card-meta">
          <span class="price">${inr(d.avg_cost_per_day)}<small class="muted">/day</small></span>
          <span class="muted">🗓️ ${esc(d.best_season)}</span>
        </div>
      </div>
    </a>`;
  }

  function pkgCard(p) {
    const places = p.places.map((x) => `<span>${esc(x)}</span>`).join("");
    return `<a class="card pkg-card" href="/package/${p.id}">
      <div class="card-media">
        <img src="${STATIC}${esc(p.scene)}.svg" alt="${esc(p.theme)} illustration" loading="lazy">
        <span class="chip" style="background:${esc(p.color)}">${esc(p.icon)} ${esc(p.theme)}</span>
        <span class="duration">${p.duration_days}D / ${p.duration_days - 1}N</span>
      </div>
      <div class="card-body">
        <h3>${esc(p.title)}</h3>
        <div class="places">${places}</div>
        <div class="muted" style="font-size:.88rem">${esc(p.highlights)}</div>
        <div class="card-meta">
          <span><span class="big-price">${inr(p.price)}</span> <small class="muted">/person</small></span>
          <span class="btn small">View</span>
        </div>
      </div>
    </a>`;
  }

  const skeletons = (n) => Array.from({ length: n }, () => '<div class="skeleton"></div>').join("");
  const emptyState = (msg) => `<div class="empty" style="grid-column:1/-1"><div class="big">🧭</div>${msg}</div>`;

  function formParams(form) {
    const params = new URLSearchParams();
    const fd = new FormData(form);
    const interests = fd.getAll("interests");
    if (interests.length) params.set("interests", interests.join(","));
    for (const [k, v] of fd.entries()) {
      if (k === "interests" || v === "") continue;
      const el = form.querySelector(`[name="${k}"]`);
      if (el && el.dataset.any && v === el.dataset.any) continue; // slider at "Any"
      params.set(k, v);
    }
    return params;
  }

  async function getJSON(url) {
    const res = await fetch(url, { headers: { Accept: "application/json" } });
    if (!res.ok) throw new Error(res.statusText);
    return res.json();
  }

  // --- range slider labels ---------------------------------------------------
  document.querySelectorAll('input[type=range][data-out]').forEach((r) => {
    const out = document.getElementById(r.dataset.out);
    const update = () => {
      if (!out) return;
      if (r.dataset.any && r.value === r.dataset.any) out.textContent = "Any";
      else out.textContent = r.dataset.unit ? `${r.value} ${r.dataset.unit}` : inr(r.value);
    };
    r.addEventListener("input", update);
    update();
  });

  // --- flash auto-dismiss ----------------------------------------------------
  setTimeout(() => document.querySelectorAll(".flash").forEach((f) => f.remove()), 6000);

  // --- quick planner (home) --------------------------------------------------
  const planner = document.getElementById("planner-form");
  if (planner) {
    const out = document.getElementById("planner-results");
    const run = async () => {
      out.innerHTML = skeletons(4);
      try {
        const data = await getJSON("/api/recommend?n=8&" + formParams(planner));
        out.innerHTML = data.results.length ? data.results.map(destCard).join("") : emptyState("No matches — try widening your budget.");
      } catch (e) {
        out.innerHTML = emptyState("Couldn't load recommendations. Please retry.");
      }
    };
    planner.addEventListener("submit", (e) => { e.preventDefault(); run(); });
    planner.addEventListener("change", debounce(run, 250));
    run();
  }

  // --- explore page ----------------------------------------------------------
  const explore = document.getElementById("explore-form");
  if (explore) {
    const out = document.getElementById("explore-results");
    const count = document.getElementById("result-count");
    const run = async () => {
      out.innerHTML = skeletons(6);
      const params = formParams(explore);
      history.replaceState(null, "", "?" + params);
      try {
        const data = await getJSON("/api/destinations?" + params);
        count.textContent = `${data.count} destination${data.count === 1 ? "" : "s"} found`;
        out.innerHTML = data.count ? data.results.map(destCard).join("") : emptyState("No destinations match these filters.");
      } catch (e) {
        out.innerHTML = emptyState("Couldn't load destinations. Please retry.");
      }
    };
    explore.addEventListener("input", debounce(run, 300));
    explore.addEventListener("change", debounce(run, 100));
    run();
  }

  // --- packages page ---------------------------------------------------------
  const pkgForm = document.getElementById("pkg-form");
  if (pkgForm) {
    const out = document.getElementById("pkg-results");
    const count = document.getElementById("pkg-count");
    const run = async () => {
      out.innerHTML = skeletons(6);
      try {
        const data = await getJSON("/api/packages?" + formParams(pkgForm));
        count.textContent = `${data.count} package${data.count === 1 ? "" : "s"} available`;
        out.innerHTML = data.count ? data.results.map(pkgCard).join("") : emptyState("No packages match — try a higher budget or longer trip.");
      } catch (e) {
        out.innerHTML = emptyState("Couldn't load packages. Please retry.");
      }
    };
    pkgForm.addEventListener("input", debounce(run, 250));
    run();
  }

  // --- leaflet map -----------------------------------------------------------
  window.initMap = function () {
    const el = document.getElementById("map");
    if (!el || typeof L === "undefined") return;
    const lat = parseFloat(el.dataset.lat), lng = parseFloat(el.dataset.lng);
    const map = L.map(el, { scrollWheelZoom: false }).setView([lat, lng], 9);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 18, attribution: "&copy; OpenStreetMap contributors",
    }).addTo(map);
    const icon = L.divIcon({ className: "", html: '<div style="font-size:34px;filter:drop-shadow(0 4px 6px rgba(0,0,0,.3))">📍</div>', iconSize: [34, 34], iconAnchor: [17, 32] });
    L.marker([lat, lng], { icon }).addTo(map).bindPopup(el.dataset.name);
  };
})();
