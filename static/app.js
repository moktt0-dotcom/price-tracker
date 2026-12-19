/* Price Tracker (Amazon.sa) — Clean Light UI & Animated ECharts */

const SERIES_COLORS = [
  { line: "#4F46E5", lineEnd: "#7C3AED", areaTop: "rgba(79, 70, 229, 0.24)", areaBot: "rgba(79, 70, 229, 0.01)" },
  { line: "#0EA5E9", lineEnd: "#06B6D4", areaTop: "rgba(14, 165, 233, 0.22)", areaBot: "rgba(14, 165, 233, 0.01)" },
  { line: "#10B981", lineEnd: "#059669", areaTop: "rgba(16, 185, 129, 0.22)", areaBot: "rgba(16, 185, 129, 0.01)" },
  { line: "#F59E0B", lineEnd: "#EA580C", areaTop: "rgba(245, 158, 11, 0.22)", areaBot: "rgba(245, 158, 11, 0.01)" },
];

const I18N = {
  en: {
    brand_name: "Price Tracker",
    nav_products: "Products",
    nav_alerts: "Alerts",
    nav_settings: "Settings",
    stores_label: "STORES",
    show_all: "Show all",
    create_store: "+ Create store",
    last_check: "Last check:",
    next_check: "Next check:",
    paused: "Paused",
    url_placeholder: "Paste a product link from one of your stores",
    btn_track: "Track",
    btn_check_now: "Check now",
    btn_checking: "Checking…",
    filter_all: "All",
    side_sub_gauge: "Target price proximity (%)",
    side_sub_spread: "Current vs Target vs Peak (SAR)",
    pipeline_waiting: "Waiting for next scheduled check or manual trigger",
    demo_banner: "Charts include test drop demo history.",
    demo_remove: "Remove it",
    kpi_tracked: "Products tracked",
    kpi_lowest: "At their lowest price",
    kpi_target: "At or below target",
    kpi_attention: "Need attention",
    chart_history_title: "Price History",
    chart_history_sub: "Animated SAR trajectory & target thresholds",
    chart_target_title: "Target Analytics",
    mode_target: "Target",
    mode_spread: "Spread",
    pipeline_title: "Automation Pipeline & Local Database",
    export_csv: "Export CSV",
    pipe_1: "1. Scheduler",
    pipe_2: "2. Store Scraper",
    pipe_3: "3. Local SQLite",
    pipe_4: "4. Drop Analyzer",
    pipe_5: "5. Telegram / Email",
    alerts_title: "Price Drop Alerts & Telegram",
    alerts_sub: "Real-time notifications via @moktt_bot and optional Email SMTP",
    btn_test_tg: "Send Telegram Ping",
    export_alerts: "Export Alerts CSV",
    history_title: "SQLite Price History",
    export_history: "Export History CSV",
    settings_title: "Scheduler & Notification Settings",
    settings_sub: "Configure automated check intervals, Telegram bot, and email alerts",
    save_settings: "Save Settings",
    create_store_title: "Create Store with Crawl4AI",
    create_store_sub: "Crawl4AI will crawl the store page, automatically learn its CSS & JSON-LD extraction pattern for titles, SAR prices, stock, and images, and save it for one-click tracking.",
    store_url_label: "Store URL or Sample Product Link",
    store_name_label: "Store Name (Optional)",
    currency_label: "Currency",
    sample_url_label: "Sample Product Page URL (Optional if homepage given above)",
    track_sample_label: "Track this sample item immediately after learning",
    btn_close: "Close",
    btn_crawl_learn: "Crawl & Learn Pattern",
    low_prefix: "Low",
    target_prefix: "Target",
    no_target: "No target",
    no_low: "No low yet",
    in_stock: "In Stock",
    out_of_stock: "Out of Stock",
    last_failed: "Last check failed",
    no_price: "No price now",
  },
  ar: {
    brand_name: "متتبع الأسعار",
    nav_products: "المنتجات",
    nav_alerts: "التنبيهات",
    nav_settings: "الإعدادات",
    stores_label: "المتاجر",
    show_all: "عرض الكل",
    create_store: "+ إضافة متجر",
    last_check: "آخر فحص:",
    next_check: "الفحص القادم:",
    paused: "متوقف مؤقتاً",
    url_placeholder: "ألصق رابط المنتج من أحد متاجرك",
    btn_track: "تتبع",
    btn_check_now: "فحص الآن",
    btn_checking: "جارٍ الفحص…",
    filter_all: "الكل",
    side_sub_gauge: "نسبة الاقتراب من السعر المستهدف (%)",
    side_sub_spread: "الحالي مقابل المستهدف والأعلى (ريال)",
    pipeline_waiting: "بانتظار الفحص المجدول التالي أو التشغيل اليدوي",
    demo_banner: "الرسوم البيانية تتضمن سجل تجربة هبوط السعر.",
    demo_remove: "إزالة",
    kpi_tracked: "المنتجات المتتبعة",
    kpi_lowest: "بأقل سعر لها",
    kpi_target: "عند السعر المستهدف أو أقل",
    kpi_attention: "تحتاج متابعة",
    chart_history_title: "سجل الأسعار",
    chart_history_sub: "مسار الأسعار بالريال السعودي والأهداف المحددة",
    chart_target_title: "تحليل السعر المستهدف",
    mode_target: "الهدف",
    mode_spread: "المقارنة",
    pipeline_title: "مسار الأتمتة وقاعدة البيانات المحلية",
    export_csv: "تصدير CSV",
    pipe_1: "١. المجدول",
    pipe_2: "٢. مستخرج المتاجر",
    pipe_3: "٣. قاعدة البيانات",
    pipe_4: "٤. محلل الهبوط",
    pipe_5: "٥. تيليجرام / البريد",
    alerts_title: "تنبيهات هبوط السعر وتيليجرام",
    alerts_sub: "إشعارات فورية عبر @moktt_bot أو البريد الإلكتروني",
    btn_test_tg: "إرسال رسالة تجريبية لتيليجرام",
    export_alerts: "تصدير التنبيهات CSV",
    history_title: "سجل الأسعار في SQLite",
    export_history: "تصدير السجل CSV",
    settings_title: "إعدادات الجدولة والإشعارات",
    settings_sub: "تخصيص فترات الفحص التلقائي وبوت تيليجرام والبريد",
    save_settings: "حفظ الإعدادات",
    create_store_title: "إضافة متجر عبر Crawl4AI",
    create_store_sub: "سيقوم Crawl4AI بزحف صفحة المتجر وتعلم نمط استخراج العنوان والسعر بالريال والتوفر والصورة تلقائياً.",
    store_url_label: "رابط المتجر أو رابط منتج تجريبي",
    store_name_label: "اسم المتجر (اختياري)",
    currency_label: "العملة",
    sample_url_label: "رابط منتج تجريبي (اختياري إذا أدخلت الصفحة الرئيسية)",
    track_sample_label: "تتبع هذا المنتج التجريبي مباشرة بعد التعلم",
    btn_close: "إغلاق",
    btn_crawl_learn: "زحف وتعلم النمط",
    low_prefix: "الأدنى",
    target_prefix: "المستهدف",
    no_target: "بدون هدف",
    no_low: "لا يوجد أدنى بعد",
    in_stock: "متوفر",
    out_of_stock: "غير متوفر",
    last_failed: "فشل آخر فحص",
    no_price: "لا يوجد سعر حالياً",
  },
};

const state = {
  dashboard: null,
  lang: localStorage.getItem("pt_lang") || "en",
  activeView: "products",
  selectedStoreDomain: "all",
  selectedProductFilter: "all",
  sideChartMode: "gauge",
  modalProductId: null,
  patternStoreId: null,
  heroChart: null,
  sideChart: null,
  modalChart: null,
  sparkCharts: [],
};

function t(key) {
  return (I18N[state.lang] && I18N[state.lang][key]) || I18N.en[key] || key;
}

function applyLanguage() {
  const isAr = state.lang === "ar";
  document.documentElement.lang = state.lang;
  document.documentElement.dir = isAr ? "rtl" : "ltr";

  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.getAttribute("data-i18n");
    if (key) el.textContent = t(key);
  });

  const urlInput = document.getElementById("quickTrackUrl");
  if (urlInput) urlInput.placeholder = t("url_placeholder");

  const langBtn = document.getElementById("langToggleBtn");
  if (langBtn) {
    langBtn.textContent = isAr ? "EN" : "عربي";
    langBtn.title = isAr ? "Switch to English" : "التبديل إلى العربية";
  }

  if (state.dashboard) {
    renderSidebarFooter();
    renderProductsGrid();
    renderChartProductTabs();
    renderHeroChart();
    renderSideChart();
    renderPipeline(state.dashboard.pipeline);
  }
}

function getFilteredProducts() {
  const products = state.dashboard?.products || [];
  if (state.selectedStoreDomain === "all") return products;
  return products.filter((p) => (p.store_domain || "amazon.sa") === state.selectedStoreDomain);
}

function getStoreMeta(domain) {
  const stores = state.dashboard?.stores || [];
  return stores.find((s) => s.domain === domain) || { name: domain || "Amazon.sa", color: "#F97316", domain: "amazon.sa" };
}

function isDark() {
  return document.body.classList.contains("dark-mode");
}

function fmtSar(val) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
  return `SAR ${Number(val).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function fmtDateTime(isoStr) {
  if (!isoStr) return "—";
  return new Date(isoStr).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

function fmtShortTime(isoStr) {
  if (!isoStr) return "—";
  return new Date(isoStr).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function showToast(msg, isError = false) {
  const wrap = document.getElementById("toastContainer");
  const el = document.createElement("div");
  el.className = `toast ${isError ? "error" : ""}`;
  el.textContent = msg;
  wrap.appendChild(el);
  setTimeout(() => {
    el.style.opacity = "0";
    el.style.transition = "opacity 0.2s ease";
    setTimeout(() => el.remove(), 220);
  }, 3400);
}

async function api(path, options = {}) {
  const resp = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new Error(data.error || `Request failed (${resp.status})`);
  }
  return data;
}

function disposeSparkCharts() {
  state.sparkCharts.forEach((c) => c.dispose());
  state.sparkCharts = [];
}

function initMainCharts() {
  if (typeof echarts === "undefined") return;
  state.heroChart = echarts.init(document.getElementById("priceHistoryChart"));
  state.sideChart = echarts.init(document.getElementById("targetAnalyticsChart"));
  window.addEventListener("resize", () => {
    state.heroChart?.resize();
    state.sideChart?.resize();
    state.modalChart?.resize();
    state.sparkCharts.forEach((c) => c.resize());
  });
}

function renderSidebarFooter() {
  const runs = state.dashboard?.pipeline_runs || [];
  const lastRun = runs[0];
  const sched = state.dashboard?.scheduler;

  document.getElementById("sidebarLastCheck").textContent = lastRun?.finished_at
    ? fmtDateTime(lastRun.finished_at)
    : lastRun?.started_at
      ? fmtDateTime(lastRun.started_at)
      : "—";

  document.getElementById("sidebarNextCheck").textContent =
    sched?.enabled && sched?.next_run_at ? fmtDateTime(sched.next_run_at) : t("paused");

  renderStoresSidebar();

  const alertCount = state.dashboard?.alerts?.length || 0;
  const badge = document.getElementById("navAlertsBadge");
  badge.textContent = String(alertCount);
  badge.classList.toggle("hidden", alertCount === 0);
}

function renderStoresSidebar() {
  const stores = state.dashboard?.stores || [];
  const wrap = document.getElementById("storesList");
  const clearBtn = document.getElementById("clearStoreFilterBtn");
  clearBtn.classList.toggle("hidden", state.selectedStoreDomain === "all");

  wrap.innerHTML = stores
    .map((s) => {
      const isSelected = state.selectedStoreDomain === s.domain || (state.selectedStoreDomain === "all" && stores.length === 1 && s.domain === "amazon.sa");
      return `
        <div class="store-item ${isSelected ? "active" : ""}" data-store-domain="${escapeHtml(s.domain)}">
          <span class="store-left">
            <span class="store-icon-box" style="background:${escapeHtml(s.color || "#F97316")}">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M6 2L3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4z"/>
                <line x1="3" y1="6" x2="21" y2="6"/>
                <path d="M16 10a4 4 0 0 1-8 0"/>
              </svg>
            </span>
            <span class="store-name">${escapeHtml(s.name)}</span>
          </span>
          <span class="store-right">
            <button type="button" class="store-pattern-btn" data-pattern-store="${s.id}" title="View learned Crawl4AI pattern">⚡</button>
            <span class="store-count">${s.product_count ?? 0}</span>
          </span>
        </div>
      `;
    })
    .join("");

  wrap.querySelectorAll(".store-item").forEach((el) => {
    el.addEventListener("click", (e) => {
      if (e.target.closest("[data-pattern-store]")) return;
      const dom = el.dataset.storeDomain;
      if (stores.length > 1) {
        state.selectedStoreDomain = state.selectedStoreDomain === dom ? "all" : dom;
        renderStoresSidebar();
        renderKpis();
        renderProductsGrid();
        renderChartProductTabs();
        renderHeroChart();
        renderSideChart();
      }
    });
  });

  wrap.querySelectorAll("[data-pattern-store]").forEach((btn) => {
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      openPatternModal(Number(btn.dataset.patternStore));
    });
  });
}

function openPatternModal(storeId) {
  const store = (state.dashboard?.stores || []).find((s) => s.id === storeId);
  if (!store) return;
  state.patternStoreId = storeId;
  document.getElementById("patternModalTitle").textContent = `${store.name} — Learned Crawl4AI Pattern`;
  document.getElementById("patternModalJson").textContent = JSON.stringify(store.pattern || {}, null, 2);
  document.getElementById("deleteStoreBtn").classList.toggle("hidden", store.domain === "amazon.sa");
  document.getElementById("patternModal").classList.remove("hidden");
}

function renderDemoBanner() {
  const history = state.dashboard?.price_history || [];
  const hasSim = history.some((r) => r.source !== "live");
  document.getElementById("demoBanner").classList.toggle("hidden", !hasSim);
}

function renderKpis() {
  const products = getFilteredProducts();
  const tracked = products.length;
  let atLowest = 0;
  let atTarget = 0;
  let attention = 0;

  products.forEach((p) => {
    const cur = p.stats?.current_price;
    const min = p.stats?.min_price;
    const avail = (p.availability || "").toLowerCase();
    if (cur === null || cur === undefined || avail.includes("unavailable") || avail.includes("out of stock")) {
      attention += 1;
      return;
    }
    if (min !== null && min !== undefined && Number(cur) <= Number(min)) {
      atLowest += 1;
    }
    if (p.target_price !== null && p.target_price !== undefined && Number(cur) <= Number(p.target_price)) {
      atTarget += 1;
    }
  });

  document.getElementById("kpiTracked").textContent = String(tracked);
  document.getElementById("kpiLowest").textContent = String(atLowest);
  document.getElementById("kpiTarget").textContent = String(atTarget);
  document.getElementById("kpiAttention").textContent = String(attention);
}

function renderProductsGrid() {
  disposeSparkCharts();
  const grid = document.getElementById("productsGrid");
  const products = getFilteredProducts();
  const history = state.dashboard?.price_history || [];

  const fallbackSvg =
    "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='120' height='120' viewBox='0 0 120 120'%3E%3Crect width='120' height='120' rx='10' fill='%23f8fafc'/%3E%3Ctext x='60' y='64' text-anchor='middle' fill='%236b7280' font-family='sans-serif' font-size='12'%3EStore Item%3C/text%3E%3C/svg%3E";

  grid.innerHTML = products
    .map((p) => {
      const st = p.stats || {};
      const cur = st.current_price;
      const avail = p.availability || "Unknown";
      const storeMeta = getStoreMeta(p.store_domain || "amazon.sa");
      const isOk = cur !== null && cur !== undefined && !avail.toLowerCase().includes("unavailable") && !avail.toLowerCase().includes("out of stock");
      const availLabel = avail.toLowerCase() === "in stock" ? t("in_stock") : avail.toLowerCase() === "out of stock" ? t("out_of_stock") : avail;
      const statusHtml = isOk
        ? `<span class="status-pill ok">${escapeHtml(availLabel)}</span>`
        : `<span class="status-pill err">${escapeHtml(t("last_failed"))}</span>`;

      const priceHtml =
        cur !== null && cur !== undefined
          ? `<div class="product-price">${fmtSar(cur)}</div>`
          : `<div class="product-price-empty">${escapeHtml(t("no_price"))}</div>`;

      const lowStr = st.min_price !== null && st.min_price !== undefined ? `${t("low_prefix")} ${fmtSar(st.min_price)}` : t("no_low");
      const targetStr =
        p.target_price !== null && p.target_price !== undefined ? `${t("target_prefix")} ${fmtSar(p.target_price)}` : t("no_target");
      const img = p.image_url || fallbackSvg;

      return `
        <article class="product-card" data-pid="${p.id}">
          <div class="product-img-wrap">
            <img class="product-img" src="${escapeHtml(img)}" alt="" onerror="this.onerror=null;this.src='${fallbackSvg}'" />
          </div>
          <div class="product-store-row">
            <span class="product-store-badge">
              <span class="store-mini-icon" style="background:${escapeHtml(storeMeta.color || "#F97316")}">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2">
                  <path d="M6 2L3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4z"/>
                </svg>
              </span>
              ${escapeHtml(storeMeta.name)}
            </span>
          </div>
          <div class="product-title" title="${escapeHtml(p.title)}">${escapeHtml(p.title)}</div>
          <div class="product-price-row">${priceHtml}</div>
          ${statusHtml}
          <div class="card-sparkline" id="spark-${p.id}"></div>
          <div class="card-footer">
            <span>${lowStr}</span>
            <button type="button" class="card-target-btn" data-open-pid="${p.id}">${targetStr}</button>
          </div>
        </article>
      `;
    })
    .join("");

  // Initialize animated mini ECharts sparkline inside each product card
  if (typeof echarts !== "undefined") {
    products.forEach((p, idx) => {
      const el = document.getElementById(`spark-${p.id}`);
      if (!el) return;
      const rows = history.filter((r) => r.product_id === p.id);
      const vals = rows.map((r) => Number(r.price));
      const plotVals = vals.length === 1 ? [vals[0], vals[0]] : vals.length === 0 ? [0, 0] : vals;
      const color = SERIES_COLORS[idx % SERIES_COLORS.length];

      const chart = echarts.init(el);
      chart.setOption({
        animation: true,
        animationDuration: 850,
        grid: { left: 2, right: 2, top: 6, bottom: 4 },
        tooltip: {
          trigger: "axis",
          confine: true,
          backgroundColor: "#111827",
          borderWidth: 0,
          textStyle: { color: "#fff", fontSize: 11 },
          formatter: (params) => (params[0] ? fmtSar(params[0].value) : ""),
        },
        xAxis: { type: "category", show: false, data: plotVals.map((_, i) => i) },
        yAxis: { type: "value", show: false, scale: true },
        series: [
          {
            type: "line",
            smooth: 0.35,
            showSymbol: vals.length <= 2,
            symbolSize: 5,
            data: plotVals,
            lineStyle: {
              width: 2.2,
              color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [
                { offset: 0, color: color.line },
                { offset: 1, color: color.lineEnd },
              ]),
            },
            itemStyle: { color: color.line },
            areaStyle: {
              color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                { offset: 0, color: color.areaTop },
                { offset: 1, color: color.areaBot },
              ]),
            },
          },
        ],
      });
      state.sparkCharts.push(chart);
    });
  }

  grid.querySelectorAll(".product-card").forEach((card) => {
    card.addEventListener("click", () => {
      openProductModal(Number(card.dataset.pid));
    });
  });
}

function renderChartProductTabs() {
  const wrap = document.getElementById("productChartTabs");
  const products = getFilteredProducts();
  const items = [{ id: "all", label: t("filter_all") }].concat(
    products.map((p) => ({ id: String(p.id), label: p.asin }))
  );
  wrap.innerHTML = items
    .map(
      (i) =>
        `<button type="button" class="pill-btn ${String(state.selectedProductFilter) === i.id ? "active" : ""}" data-filter="${i.id}">${escapeHtml(i.label)}</button>`
    )
    .join("");

  wrap.querySelectorAll("[data-filter]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.selectedProductFilter = btn.dataset.filter;
      renderChartProductTabs();
      renderHeroChart();
    });
  });
}

function renderHeroChart() {
  if (!state.heroChart || !state.dashboard) return;
  const products = getFilteredProducts();
  const { price_history } = state.dashboard;
  const dark = isDark();
  const axisLabelColor = dark ? "#94a3b8" : "#6b7280";
  const gridLineColor = dark ? "rgba(148,163,184,0.12)" : "#f1f5f9";
  const textColor = dark ? "#e2e8f0" : "#374151";

  const activeProducts =
    state.selectedProductFilter === "all"
      ? products
      : products.filter((p) => String(p.id) === String(state.selectedProductFilter));

  const series = [];
  const effectPoints = [];

  activeProducts.forEach((prod, idx) => {
    const color = SERIES_COLORS[idx % SERIES_COLORS.length];
    const rows = price_history.filter((r) => r.product_id === prod.id);
    const shortName = prod.title.length > 30 ? prod.title.slice(0, 30) + "…" : prod.title;
    const points = rows.map((r) => ({
      value: [r.scraped_at, Number(r.price)],
      source: r.source,
    }));

    const lineSeries = {
      name: shortName,
      type: "line",
      smooth: 0.35,
      showSymbol: true,
      symbol: "circle",
      symbolSize: 7,
      data: points,
      lineStyle: {
        width: 3,
        color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [
          { offset: 0, color: color.line },
          { offset: 1, color: color.lineEnd },
        ]),
        shadowBlur: 10,
        shadowColor: color.areaTop,
        shadowOffsetY: 3,
      },
      itemStyle: { color: color.line, borderColor: dark ? "#0b1120" : "#ffffff", borderWidth: 2 },
      areaStyle: {
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: color.areaTop },
          { offset: 1, color: color.areaBot },
        ]),
      },
    };

    if (activeProducts.length === 1 && prod.target_price !== null && prod.target_price !== undefined) {
      lineSeries.markLine = {
        symbol: ["none", "none"],
        data: [
          {
            yAxis: Number(prod.target_price),
            lineStyle: { color: "#10B981", type: "dashed", width: 2 },
            label: {
              position: "insideStartTop",
              formatter: `Target ${fmtSar(prod.target_price)}`,
              color: "#059669",
              backgroundColor: "#d1fae5",
              padding: [3, 8],
              borderRadius: 6,
            },
          },
        ],
      };
    }

    series.push(lineSeries);

    if (points.length > 0) {
      effectPoints.push({
        type: "effectScatter",
        coordinateSystem: "cartesian2d",
        rippleEffect: { brushType: "stroke", scale: 3.6, period: 3 },
        symbolSize: 9,
        itemStyle: { color: color.line },
        data: [points[points.length - 1]],
        tooltip: { show: false },
      });
    }
  });

  const times = price_history
    .filter((r) => activeProducts.some((p) => p.id === r.product_id))
    .map((r) => new Date(r.scraped_at).getTime())
    .filter((t) => !Number.isNaN(t));

  let xMin = null;
  let xMax = null;
  if (times.length > 0) {
    const tMin = Math.min(...times);
    const tMax = Math.max(...times);
    if (tMax - tMin < 15 * 60 * 1000) {
      xMin = tMin - 15 * 60 * 1000;
      xMax = tMax + 15 * 60 * 1000;
    }
  }

  state.heroChart.setOption(
    {
      backgroundColor: "transparent",
      animation: true,
      animationDuration: 950,
      tooltip: {
        trigger: "axis",
        backgroundColor: dark ? "#111827" : "#ffffff",
        borderColor: dark ? "#334155" : "#e5e7eb",
        borderWidth: 1,
        textStyle: { color: textColor, fontSize: 12 },
        formatter(params) {
          if (!params || !params.length) return "";
          let html = `<div style="font-weight:600;margin-bottom:4px">${fmtShortTime(params[0].value[0])}</div>`;
          params.forEach((p) => {
            if (p.seriesType === "effectScatter") return;
            html += `<div style="display:flex;justify-content:space-between;gap:14px;margin:2px 0;">
              <span>${p.marker}${escapeHtml(p.seriesName)}</span>
              <strong>${fmtSar(p.value[1])}</strong>
            </div>`;
          });
          return html;
        },
      },
      legend: {
        top: 0,
        left: 0,
        right: 0,
        type: "scroll",
        textStyle: { color: axisLabelColor, fontSize: 11 },
      },
      grid: { left: 12, right: 20, top: 44, bottom: 28, containLabel: true },
      xAxis: {
        type: "time",
        min: xMin,
        max: xMax,
        axisLine: { lineStyle: { color: gridLineColor } },
        axisLabel: {
          color: axisLabelColor,
          fontSize: 11,
          formatter: (v) =>
            new Date(v).toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit", hour12: false }),
        },
        splitLine: { show: false },
      },
      yAxis: {
        type: "value",
        scale: true,
        axisLabel: { color: axisLabelColor, fontSize: 11, formatter: (v) => `${Number(v).toLocaleString()}` },
        splitLine: { lineStyle: { color: gridLineColor } },
      },
      series: [...series, ...effectPoints],
    },
    true
  );
}

function renderSideChart() {
  if (!state.sideChart || !state.dashboard) return;
  const products = getFilteredProducts();
  const dark = isDark();
  const labelColor = dark ? "#94a3b8" : "#6b7280";

  if (state.sideChartMode === "gauge") {
    document.getElementById("sideChartSubtitle").textContent = t("side_sub_gauge");
    const gaugeData = products.slice(0, 4).map((p, idx) => {
      const cur = Number(p.stats?.current_price || 0);
      const target = Number(p.target_price || cur || 1);
      const pct = cur > 0 ? Math.min(100, Math.round((target / cur) * 100)) : 0;
      const color = SERIES_COLORS[idx % SERIES_COLORS.length];
      const yOffset = products.length === 1 ? "0%" : `${-24 + idx * 32}%`;
      return {
        value: pct,
        name: `${p.asin} · ${fmtSar(cur)}`,
        title: { offsetCenter: ["0%", yOffset], color: labelColor, fontSize: 11 },
        detail: {
          valueAnimation: true,
          offsetCenter: ["0%", `${parseFloat(yOffset) + 12}%`],
          color: color.line,
          fontSize: 12,
          fontWeight: 700,
          formatter: (val) => `${val}% to target`,
        },
        itemStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [
            { offset: 0, color: color.line },
            { offset: 1, color: color.lineEnd },
          ]),
        },
      };
    });

    state.sideChart.setOption(
      {
        backgroundColor: "transparent",
        animation: true,
        animationDuration: 1000,
        series: [
          {
            type: "gauge",
            startAngle: 90,
            endAngle: -270,
            radius: "88%",
            pointer: { show: false },
            progress: { show: true, overlap: false, roundCap: true, clip: false },
            axisLine: { lineStyle: { width: 22, color: [[1, dark ? "#1e293b" : "#f1f5f9"]] } },
            splitLine: { show: false },
            axisTick: { show: false },
            axisLabel: { show: false },
            data: gaugeData,
          },
        ],
      },
      true
    );
  } else {
    document.getElementById("sideChartSubtitle").textContent = t("side_sub_spread");
    const names = products.map((p) => p.asin);
    state.sideChart.setOption(
      {
        backgroundColor: "transparent",
        animation: true,
        tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
        legend: { top: 0, textStyle: { color: labelColor, fontSize: 11 } },
        grid: { left: 10, right: 12, top: 36, bottom: 16, containLabel: true },
        xAxis: { type: "category", data: names, axisLabel: { color: labelColor } },
        yAxis: {
          type: "value",
          axisLabel: { color: labelColor, fontSize: 10 },
          splitLine: { lineStyle: { color: dark ? "rgba(148,163,184,0.12)" : "#f1f5f9" } },
        },
        series: [
          {
            name: "Current",
            type: "bar",
            barMaxWidth: 22,
            data: products.map((p) => p.stats?.current_price || 0),
            itemStyle: { color: "#4F46E5", borderRadius: [6, 6, 0, 0] },
          },
          {
            name: "Target",
            type: "bar",
            barMaxWidth: 22,
            data: products.map((p) => p.target_price || 0),
            itemStyle: { color: "#10B981", borderRadius: [6, 6, 0, 0] },
          },
          {
            name: "Peak",
            type: "bar",
            barMaxWidth: 22,
            data: products.map((p) => p.stats?.max_price || p.stats?.current_price || 0),
            itemStyle: { color: "#F59E0B", borderRadius: [6, 6, 0, 0] },
          },
        ],
      },
      true
    );
  }
}

function renderPipeline(pipelineState) {
  if (!pipelineState) return;
  const detail = pipelineState.detail || "";
  document.getElementById("pipelineDetailText").textContent =
    detail.startsWith("Waiting for next scheduled") ? t("pipeline_waiting") : detail;
  const checkBtn = document.getElementById("checkNowBtn");
  checkBtn.disabled = Boolean(pipelineState.running);
  checkBtn.textContent = pipelineState.running ? t("btn_checking") : t("btn_check_now");

  const statuses = pipelineState.stage_statuses || {};
  ["trigger", "scrape", "database", "analyze", "notify"].forEach((stage) => {
    const st = statuses[stage] || "idle";
    const step = document.querySelector(`.pipe-step[data-stage="${stage}"]`);
    const badge = document.getElementById(`badge-${stage}`);
    if (step) {
      step.classList.remove("running", "success", "failed");
      if (st !== "idle" && st !== "pending") step.classList.add(st);
    }
    if (badge) badge.textContent = st;
  });
}

function renderTablesAndSettings() {
  const d = state.dashboard;
  const alertsBody = document.getElementById("alertsTableBody");
  alertsBody.innerHTML = d.alerts.length
    ? d.alerts
        .map(
          (a) => `<tr>
            <td>#${a.id}</td>
            <td>${escapeHtml(a.channel)}</td>
            <td>${escapeHtml(a.product_title)}</td>
            <td>${fmtSar(a.old_price)}</td>
            <td><strong>${fmtSar(a.new_price)}</strong></td>
            <td>-${a.drop_pct}%</td>
            <td><span class="status-pill ${a.status === "sent" ? "ok" : "err"}">${escapeHtml(a.status)}</span></td>
            <td>${fmtShortTime(a.created_at)}</td>
          </tr>`
        )
        .join("")
    : '<tr><td colspan="8">No alerts dispatched yet. Click any product card → "Test Drop Alert" to test Telegram delivery.</td></tr>';

  const histRows = [...d.price_history].reverse().slice(0, 100);
  document.getElementById("historyTableBody").innerHTML = histRows.length
    ? histRows
        .map(
          (r) => `<tr>
            <td>#${r.id}</td>
            <td>${escapeHtml(r.product_title)}</td>
            <td>${escapeHtml(r.asin)}</td>
            <td><strong>${fmtSar(r.price)}</strong></td>
            <td>${escapeHtml(r.availability)}</td>
            <td>${escapeHtml(r.source)}</td>
            <td>${fmtShortTime(r.scraped_at)}</td>
          </tr>`
        )
        .join("")
    : '<tr><td colspan="7">No price history yet.</td></tr>';

  const kb = ((d.db_overview?.size_bytes || 0) / 1024).toFixed(1);
  document.getElementById("dbOverviewText").textContent = `Local SQLite: price_tracker.db (${kb} KB · ${d.db_overview?.counts?.price_history || 0} price records)`;

  document.getElementById("runsTableBody").innerHTML = d.pipeline_runs.length
    ? d.pipeline_runs
        .map(
          (r) => `<tr>
            <td>#${r.id}</td>
            <td>${escapeHtml(r.trigger_type)}</td>
            <td><span class="status-pill ${r.status === "completed" ? "ok" : "err"}">${escapeHtml(r.status)}</span></td>
            <td>${r.products_checked}</td>
            <td>${r.products_succeeded}</td>
            <td>${r.drops_detected}</td>
            <td>${r.alerts_sent}</td>
            <td>${r.duration_ms} ms</td>
            <td>${escapeHtml(r.summary)}</td>
          </tr>`
        )
        .join("")
    : '<tr><td colspan="9">No runs yet.</td></tr>';

  const s = d.settings || {};
  document.getElementById("setSchedulerEnabled").checked = s.scheduler_enabled === "true";
  document.getElementById("setIntervalSeconds").value = s.interval_seconds || "1800";
  document.getElementById("setLlmModel").value = s.llm_provider_model || "replicate/openai/gpt-5.6-sol";
  document.getElementById("setLlmApiKey").value = s.llm_api_key || "";
  document.getElementById("setTelegramEnabled").checked = s.telegram_enabled === "true";
  document.getElementById("setTelegramToken").value = s.telegram_bot_token || "";
  document.getElementById("setTelegramChatId").value = s.telegram_chat_id || "";
  document.getElementById("setEmailEnabled").checked = s.email_enabled === "true";
  document.getElementById("setSmtpHost").value = s.smtp_host || "";
  document.getElementById("setSmtpPort").value = s.smtp_port || "587";
  document.getElementById("setSmtpUser").value = s.smtp_user || "";
  document.getElementById("setSmtpPass").value = s.smtp_password || "";
  document.getElementById("setEmailTo").value = s.email_to || "";
}

function openProductModal(productId) {
  const prod = state.dashboard?.products?.find((p) => p.id === productId);
  if (!prod) return;
  state.modalProductId = productId;

  document.getElementById("modalProdTitle").textContent = prod.title;
  document.getElementById("modalProdAsin").textContent = prod.asin;
  document.getElementById("modalProdLink").href = prod.url;
  document.getElementById("modalTargetInput").value = prod.target_price ?? "";
  document.getElementById("modalDropPctInput").value = prod.drop_threshold_pct ?? 1.0;

  document.getElementById("productModal").classList.remove("hidden");

  if (typeof echarts === "undefined") return;
  if (!state.modalChart) {
    state.modalChart = echarts.init(document.getElementById("modalProductChart"));
  }
  const rows = (state.dashboard?.price_history || []).filter((r) => r.product_id === productId);
  const dark = isDark();
  state.modalChart.resize();
  state.modalChart.setOption(
    {
      animation: true,
      tooltip: { trigger: "axis", formatter: (ps) => (ps[0] ? `${fmtShortTime(ps[0].value[0])}<br/><b>${fmtSar(ps[0].value[1])}</b>` : "") },
      grid: { left: 12, right: 16, top: 20, bottom: 24, containLabel: true },
      xAxis: {
        type: "time",
        axisLabel: { color: dark ? "#94a3b8" : "#6b7280", fontSize: 10 },
      },
      yAxis: {
        type: "value",
        scale: true,
        axisLabel: { color: dark ? "#94a3b8" : "#6b7280", fontSize: 10 },
      },
      series: [
        {
          type: "line",
          smooth: 0.35,
          symbolSize: 8,
          data: rows.map((r) => [r.scraped_at, Number(r.price)]),
          lineStyle: { width: 3, color: "#4F46E5" },
          itemStyle: { color: "#4F46E5" },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: "rgba(79, 70, 229, 0.25)" },
              { offset: 1, color: "rgba(79, 70, 229, 0.01)" },
            ]),
          },
        },
      ],
    },
    true
  );
}

async function refreshDashboard() {
  const data = await api("/api/dashboard?include_simulated=true");
  state.dashboard = data;
  renderSidebarFooter();
  renderDemoBanner();
  renderKpis();
  renderProductsGrid();
  renderChartProductTabs();
  renderHeroChart();
  renderSideChart();
  renderPipeline(data.pipeline);
  renderTablesAndSettings();
}

function wireEvents() {
  // Sidebar navigation
  document.querySelectorAll("#sidebarNav .nav-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("#sidebarNav .nav-item").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".view-section").forEach((v) => v.classList.remove("active"));
      btn.classList.add("active");
      state.activeView = btn.dataset.view;
      document.getElementById(`view-${state.activeView}`).classList.add("active");
      window.scrollTo({ top: 0, behavior: "instant" });
      if (state.activeView === "products") {
        setTimeout(() => {
          state.heroChart?.resize();
          state.sideChart?.resize();
          state.sparkCharts.forEach((c) => c.resize());
        }, 40);
      }
    });
  });

  // Quick track URL (supports any learned store or auto-learns new stores via Crawl4AI)
  document.getElementById("quickTrackForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const input = document.getElementById("quickTrackUrl");
    const btn = document.getElementById("quickTrackBtn");
    btn.disabled = true;
    btn.textContent = "Crawling…";
    try {
      const res = await api("/api/products", {
        method: "POST",
        body: JSON.stringify({ url: input.value.trim(), drop_threshold_pct: 1.0 }),
      });
      input.value = "";
      if (res.auto_learned_store) {
        showToast(`Crawl4AI learned ${res.auto_learned_store} & tracked item!`);
      } else {
        showToast(res.scraped ? "Product tracked & scraped live!" : `Tracked with warning: ${res.warning}`);
      }
      await refreshDashboard();
    } catch (err) {
      showToast(err.message, true);
    } finally {
      btn.disabled = false;
      btn.textContent = "Track";
    }
  });

  // Check now
  document.getElementById("checkNowBtn").addEventListener("click", async () => {
    try {
      await api("/api/pipeline/run", { method: "POST", body: JSON.stringify({ sync: false }) });
      showToast("Checking Amazon.sa prices now…");
      pollFast();
    } catch (err) {
      showToast(err.message, true);
    }
  });

  // Theme toggle
  document.getElementById("themeToggleBtn").addEventListener("click", () => {
    document.body.classList.toggle("dark-mode");
    renderHeroChart();
    renderSideChart();
  });

  // Language toggle (Arabic <-> English)
  document.getElementById("langToggleBtn").addEventListener("click", () => {
    state.lang = state.lang === "en" ? "ar" : "en";
    localStorage.setItem("pt_lang", state.lang);
    applyLanguage();
  });

  // Remove demo data
  document.getElementById("removeDemoBtn").addEventListener("click", async () => {
    try {
      const res = await api("/api/price-history/simulated", { method: "DELETE" });
      showToast(`Removed ${res.deleted} test point(s)`);
      await refreshDashboard();
    } catch (err) {
      showToast(err.message, true);
    }
  });

  // Side chart mode toggle
  document.querySelectorAll("#sideChartMode .pill-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("#sideChartMode .pill-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.sideChartMode = btn.dataset.mode;
      renderSideChart();
    });
  });

  // Create store Crawl4AI modal
  document.getElementById("createStoreBtn").addEventListener("click", () => {
    document.getElementById("learnedPatternPreview").classList.add("hidden");
    document.getElementById("storeModal").classList.remove("hidden");
  });

  document.getElementById("clearStoreFilterBtn").addEventListener("click", () => {
    state.selectedStoreDomain = "all";
    renderStoresSidebar();
    renderKpis();
    renderProductsGrid();
    renderChartProductTabs();
    renderHeroChart();
    renderSideChart();
  });

  document.getElementById("createStoreForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = document.getElementById("crawlLearnBtn");
    const preview = document.getElementById("learnedPatternPreview");
    btn.disabled = true;
    btn.textContent = "Crawl4AI Learning…";
    preview.classList.add("hidden");

    try {
      const res = await api("/api/stores/crawl-learn", {
        method: "POST",
        body: JSON.stringify({
          store_url: document.getElementById("storeLearnUrl").value.trim(),
          store_name: document.getElementById("storeLearnName").value.trim(),
          currency: document.getElementById("storeLearnCurrency").value.trim() || "SAR",
          sample_product_url: document.getElementById("storeSampleUrl").value.trim(),
          track_sample: document.getElementById("storeTrackSample").checked,
          save: true,
        }),
      });
      const pat = res.store?.pattern || {};
      const sp = res.sample_product || {};
      preview.innerHTML = `
        <div><strong>Store Learned:</strong> ${escapeHtml(res.store?.name)} (${escapeHtml(res.store?.domain)})</div>
        <div><strong>Method:</strong> ${escapeHtml(pat.learned_method || "crawl4ai")} · JSON-LD: ${pat.uses_json_ld ? "Yes" : "No"}</div>
        <div><strong>Title Selector:</strong> <code>${escapeHtml((pat.title_selectors || [])[0] || "h1")}</code></div>
        <div><strong>Price Selector:</strong> <code>${escapeHtml((pat.price_selectors || [])[0] || "auto")}</code></div>
        <div><strong>Sample Extracted:</strong> ${escapeHtml((sp.title || "").slice(0, 65))} — <strong>${escapeHtml(sp.currency || "SAR")} ${Number(sp.price || 0).toLocaleString()}</strong></div>
      `;
      preview.classList.remove("hidden");
      showToast(`Crawl4AI learned ${res.store?.name} pattern!`);
      await refreshDashboard();
    } catch (err) {
      showToast(err.message, true);
    } finally {
      btn.disabled = false;
      btn.textContent = "Crawl & Learn Pattern";
    }
  });

  document.getElementById("deleteStoreBtn").addEventListener("click", async () => {
    if (!state.patternStoreId) return;
    if (!confirm("Delete this store and its learned pattern?")) return;
    try {
      await api(`/api/stores/${state.patternStoreId}`, { method: "DELETE" });
      document.getElementById("patternModal").classList.add("hidden");
      if (state.selectedStoreDomain !== "all") state.selectedStoreDomain = "all";
      showToast("Store deleted");
      await refreshDashboard();
    } catch (err) {
      showToast(err.message, true);
    }
  });

  // Test Telegram
  document.getElementById("testTelegramBtn").addEventListener("click", async () => {
    try {
      const res = await api("/api/alerts/test-telegram", { method: "POST", body: "{}" });
      showToast(res.message || "Telegram ping delivered!");
    } catch (err) {
      showToast(err.message, true);
    }
  });

  // Settings form
  document.getElementById("settingsForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api("/api/settings", {
        method: "POST",
        body: JSON.stringify({
          scheduler_enabled: document.getElementById("setSchedulerEnabled").checked ? "true" : "false",
          interval_seconds: document.getElementById("setIntervalSeconds").value,
          llm_provider_model: document.getElementById("setLlmModel").value.trim() || "replicate/openai/gpt-5.6-sol",
          llm_api_key: document.getElementById("setLlmApiKey").value.trim(),
          telegram_enabled: document.getElementById("setTelegramEnabled").checked ? "true" : "false",
          telegram_bot_token: document.getElementById("setTelegramToken").value,
          telegram_chat_id: document.getElementById("setTelegramChatId").value,
          email_enabled: document.getElementById("setEmailEnabled").checked ? "true" : "false",
          smtp_host: document.getElementById("setSmtpHost").value,
          smtp_port: document.getElementById("setSmtpPort").value,
          smtp_user: document.getElementById("setSmtpUser").value,
          smtp_password: document.getElementById("setSmtpPass").value,
          email_to: document.getElementById("setEmailTo").value,
        }),
      });
      showToast("Settings saved");
      await refreshDashboard();
    } catch (err) {
      showToast(err.message, true);
    }
  });

  // Modal close buttons
  document.querySelectorAll("[data-close]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById(btn.dataset.close).classList.add("hidden");
    });
  });

  // Product detail modal actions
  document.getElementById("modalSaveRulesBtn").addEventListener("click", async () => {
    const pid = state.modalProductId;
    const tVal = document.getElementById("modalTargetInput").value;
    const dVal = document.getElementById("modalDropPctInput").value;
    try {
      await api(`/api/products/${pid}`, {
        method: "PATCH",
        body: JSON.stringify({
          target_price: tVal === "" ? null : Number(tVal),
          drop_threshold_pct: Number(dVal || 1.0),
        }),
      });
      showToast("Target rules saved");
      await refreshDashboard();
    } catch (err) {
      showToast(err.message, true);
    }
  });

  document.getElementById("modalScrapeBtn").addEventListener("click", async (e) => {
    const btn = e.currentTarget;
    btn.disabled = true;
    btn.textContent = "Checking…";
    try {
      await api(`/api/products/${state.modalProductId}/scrape`, { method: "POST", body: "{}" });
      showToast("Live price updated!");
      await refreshDashboard();
      openProductModal(state.modalProductId);
    } catch (err) {
      showToast(err.message, true);
    } finally {
      btn.disabled = false;
      btn.textContent = "Check Live Now";
    }
  });

  document.getElementById("modalSimDropBtn").addEventListener("click", async (e) => {
    const btn = e.currentTarget;
    btn.disabled = true;
    btn.textContent = "Sending…";
    try {
      const res = await api(`/api/products/${state.modalProductId}/simulate-drop`, {
        method: "POST",
        body: JSON.stringify({ drop_pct: 8.0 }),
      });
      showToast(`Test drop recorded (${fmtSar(res.new_price)}). Alerts sent: ${res.alerts_sent}`);
      await refreshDashboard();
      openProductModal(state.modalProductId);
    } catch (err) {
      showToast(err.message, true);
    } finally {
      btn.disabled = false;
      btn.textContent = "Test Drop Alert";
    }
  });

  document.getElementById("modalDeleteBtn").addEventListener("click", async () => {
    if (!confirm("Remove this product from Price Tracker?")) return;
    try {
      await api(`/api/products/${state.modalProductId}`, { method: "DELETE" });
      document.getElementById("productModal").classList.add("hidden");
      showToast("Product removed");
      await refreshDashboard();
    } catch (err) {
      showToast(err.message, true);
    }
  });
}

let fastPollTimer = null;
function pollFast() {
  if (fastPollTimer) clearInterval(fastPollTimer);
  let ticks = 0;
  fastPollTimer = setInterval(async () => {
    ticks += 1;
    try {
      const st = await api("/api/status");
      renderPipeline(st.pipeline);
      if (!st.pipeline.running || ticks > 40) {
        clearInterval(fastPollTimer);
        fastPollTimer = null;
        await refreshDashboard();
      }
    } catch {
      clearInterval(fastPollTimer);
    }
  }, 850);
}

window.addEventListener("DOMContentLoaded", async () => {
  wireEvents();
  applyLanguage();
  initMainCharts();
  await refreshDashboard();
  if (state.dashboard?.pipeline?.running) {
    pollFast();
  }
  setInterval(async () => {
    try {
      const st = await api("/api/status");
      renderPipeline(st.pipeline);
    } catch {
      // ignore transient errors
    }
  }, 6000);
});
