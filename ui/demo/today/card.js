/* 今日卡片（融合建议）+ 六指标 + 「为什么」（默认折叠） */
(function () {
  "use strict";

  var P = window.TODAY_PLAN;
  var $ = function (id) { return document.getElementById(id); };
  var NS = "http://www.w3.org/2000/svg";
  var T = (window.TODAY = window.TODAY || {});

  function pad(n) { return (n < 10 ? "0" : "") + n; }
  function hm(h) {
    if (h == null) return "—";
    var t = Math.round(h * 60) % 1440;
    return pad(Math.floor(t / 60)) + ":" + pad(t % 60);
  }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }

  if (!P) {
    var c = $("cardToday");
    if (c) c.classList.add("is-empty");
    return;
  }

  var CFG = P.config || {};
  var MAX_SHIFT = (CFG.safety && CFG.safety.max_shift_per_day) || 0.5;
  var SAFETY_ZONE = (CFG.planner && CFG.planner.safety_zone) || 1.7;
  var pl = P.plan || {};
  var ph = P.phenotype || {};
  var mt = P.metrics || {};
  var give = !!pl.give_light;

  /* ---------------------------------------------------------- 今日卡片 */
  var card = $("cardToday");
  if (card) card.classList.toggle("no-light", !give);

  if ($("ctClock")) {
    $("ctClock").textContent = give && pl.clock ? pl.clock.start + "–" + pl.clock.end : "0 lx";
  }
  if ($("ctDose")) {
    $("ctDose").textContent = give
      ? (pl.duration_min || 0) + " min · " + (pl.dose_kedi_h || 0).toFixed(2) + " kEDI·h · " + (pl.illuminance_kedi || 0).toFixed(1) + " kEDI"
      : "今日不给光";
  }
  if ($("ctPheno")) $("ctPheno").textContent = ph.label || "—";
  if ($("ctReason")) $("ctReason").textContent = give ? (pl.reason || "") : "不给光：" + (pl.reason || "条件不满足") + "｜执行状态 " + (pl.execution && pl.execution.reason_code ? pl.execution.reason_code : "LIVE_GATE_BLOCKED");
  if ($("ctState")) $("ctState").textContent = (P.state ? P.state.code : "—") + " · " + (P.state ? P.state.note : "");
  if ($("ctMeta")) {
    $("ctMeta").textContent = (P.meta ? P.meta.pid : "") + " · " + (P.meta ? P.meta.generated : "") +
      " · " + (P.meta ? P.meta.nights : "—") + " 夜 · 置信 " + (pl.confidence != null ? pl.confidence.toFixed(2) : "—");
  }
  if ($("ctConstraints")) {
    $("ctConstraints").textContent = "已通过 " + ((pl.constraints || []).length) + " 条硬约束 · " + ((pl.alternatives || []).length) + " 个备选";
  }
  if ($("ctAdvice")) {
    $("ctAdvice").textContent = give
      ? pl.clock.start + "–" + pl.clock.end + " 给光 " + pl.duration_min + " min（" +
        (pl.dose_kedi_h || 0).toFixed(2) + " kEDI·h）；单日上限 " + MAX_SHIFT + " h，连续 3 天无改善转维持。"
      : "不给光：" + (pl.reason || "条件不满足") + "；保持监测，明日复评。";
  }

  T.metrics = {
    sleepMidpointHours: mt.sleepMidpointHours,
    baselineMidpointHours: (mt.baseline || {}).sleepMidpointHours,
    n: mt.nights,
    sd: 0.9,
    se: 0.34,
    thresholdSE: 1.2,
    thresholdMinutes: 24,
    deltaMinutes: Math.round((mt.sleepMidpointHours - (mt.baseline || {}).sleepMidpointHours) * 60),
    deltaSE: +(((mt.sleepMidpointHours - (mt.baseline || {}).sleepMidpointHours) / 0.34).toFixed(2)),
    efficiency: mt.sleepEfficiency,
    baselineEfficiency: (mt.baseline || {}).sleepEfficiency,
    wasoMinutes: mt.wasoMinutes,
    baselineWasoMinutes: 31,
    amplitude: mt.amplitudeStepsPerHour,
    baselineAmplitude: 46.2,
    napMinutes: mt.napMinutes,
    missing: mt.missingRate
  };
  T.advice = give
    ? { verdict: ph.label, deltaMinutes: Math.round(T.metrics.deltaMinutes), deltaSE: +T.metrics.deltaSE.toFixed(2),
        measure: pl.clock.start + "–" + pl.clock.end + " 给光 " + pl.duration_min + " min",
        limit: "单日相移上限 " + MAX_SHIFT + " h" }
    : { verdict: ph.label, measure: "今日不给光", limit: "单日相移上限 " + MAX_SHIFT + " h" };

  /* ---------------------------------------------------------- 六指标 */
  var metricsBox = $("metrics");
  if (metricsBox) {
    var delta = function (v, b, unit, digits) {
      if (v == null || b == null) return "";
      var d = v - b;
      return (d >= 0 ? "+" : "−") + Math.abs(d).toFixed(digits == null ? 0 : digits) + " " + unit + " vs 基线";
    };
    var cells = [
      ["睡眠中点", hm(mt.sleepMidpointHours), delta(mt.sleepMidpointHours, (mt.baseline || {}).sleepMidpointHours, "h", 1)],
      ["睡眠效率", Math.round((mt.sleepEfficiency || 0) * 100) + "%", delta((mt.sleepEfficiency || 0) * 100, ((mt.baseline || {}).sleepEfficiency || 0) * 100, "pp", 1)],
      ["入睡后觉醒", (mt.wasoMinutes || 0) + " min", delta(mt.wasoMinutes, 31, "min")],
      ["日间小睡", (mt.napMinutes || 0) + " min", "单日累计"],
      ["活动振幅", (mt.amplitudeStepsPerHour || 0).toFixed(1), "步/小时（M10−L5）"],
      ["数据缺失", Math.round((mt.missingRate || 0) * 100) + "%", (mt.missingRate || 0) < 0.2 ? "低于 20%，正常运行" : "超 20%，已降权"]
    ];
    metricsBox.innerHTML = cells.map(function (c) {
      return '<div class="metric"><span class="m-label">' + c[0] + '</span><div class="m-value">' +
        esc(c[1]) + '</div><div class="m-delta">' + esc(c[2]) + "</div></div>";
    }).join("");
  }

  /* ---------------------------------------------------------- 为什么：锚点 */
  var an = P.anchors || {};
  var rows = [];
  if (an.behavioral) rows.push(["行为锚点（睡眠中点）", an.behavioral]);
  (an.thermal || []).forEach(function (t, i) { rows.push(["皮温锚点 " + (i + 1), t]); });
  if (an.fused) rows.push(["融合", an.fused]);
  var anBox = $("wAnchors");
  if (anBox) {
    anBox.innerHTML = "<h3>相位锚点</h3>" + rows.map(function (r) {
      return '<div class="anchor-row"><span class="an-name">' + esc(r[0]) + '</span>' +
        '<span class="an-t">CBTmin ' + hm(r[1].cbtmin_clock) + '</span>' +
        '<span class="an-s">σ ' + (r[1].sigma_h != null ? r[1].sigma_h.toFixed(2) : "—") + " h</span>" +
        '<span class="an-n">' + esc((r[1].notes || [])[0] || "") + "</span></div>";
    }).join("") + '<p class="w-note">' + (an.fused && an.fused.consistent ? "跨族一致性通过" : "跨族不一致，已降权") + "</p>";
  }

  /* ---------------------------------------------------------- 为什么：分型 */
  var phBox = $("wPheno");
  if (phBox) {
    phBox.innerHTML = "<h3>分型与策略</h3>" +
      '<p class="ph-label">' + esc(ph.label || "—") + ' <span class="ph-strategy">' + esc(ph.strategy || "") + "</span></p>" +
      "<ul class=\"ph-list\">" + (ph.reasons || []).map(function (r) { return "<li>" + esc(r) + "</li>"; }).join("") + "</ul>";
  }

  /* ---------------------------------------------------------- 为什么：PRC */
  var prc = $("prcMini");
  if (prc && P.curve && P.curve.length) {
    var W = 880, H = 250, L = 46, R = 18, TT = 18, B = 34;
    var x0 = L, x1 = W - R, y0 = TT, y1 = H - B;
    var vals = P.curve.map(function (c) { return c.shift; });
    var lo = Math.min.apply(null, vals), hi = Math.max.apply(null, vals);
    var padY = 0.15;
    lo -= padY; hi += padY;
    function cx(clock) { return x0 + (clock / 24) * (x1 - x0); }
    function cy(v) { return y1 - ((v - lo) / (hi - lo)) * (y1 - y0); }

    var svg = "";
    // 禁光区（CBTmin ± safety_zone）
    P.curve.forEach(function (c, i) {
      if (!c.safety) return;
      var next = P.curve[i + 1];
      var w = (next ? cx(next.clock) : cx(24)) - cx(c.clock);
      svg += '<rect x="' + cx(c.clock).toFixed(1) + '" y="' + y0 + '" width="' + Math.max(0.5, w).toFixed(1) +
        '" height="' + (y1 - y0) + '" fill="rgba(224,86,79,0.07)"/>';
    });
    // 无治疗窗
    P.curve.forEach(function (c, i) {
      if (!c.dead) return;
      var next = P.curve[i + 1];
      var w = (next ? cx(next.clock) : cx(24)) - cx(c.clock);
      svg += '<rect x="' + cx(c.clock).toFixed(1) + '" y="' + y0 + '" width="' + Math.max(0.5, w).toFixed(1) +
        '" height="' + (y1 - y0) + '" fill="rgba(237,234,228,0.05)"/>';
    });
    // 零线
    svg += '<line x1="' + x0 + '" y1="' + cy(0) + '" x2="' + x1 + '" y2="' + cy(0) + '" stroke="rgba(237,234,228,.28)"/>';
    // 钟点刻度
    [0, 6, 12, 18, 24].forEach(function (h) {
      svg += '<text x="' + cx(h) + '" y="' + (y1 + 18) + '" text-anchor="middle" font-family="ui-monospace,Consolas,monospace" font-size="10" fill="#717780">' + pad(h) + ":00</text>";
    });
    // 曲线
    var d = P.curve.map(function (c, i) { return (i ? "L" : "M") + cx(c.clock).toFixed(1) + "," + cy(c.shift).toFixed(1); }).join(" ");
    svg += '<path d="' + d + '" fill="none" stroke="#edeae4" stroke-width="1.8"/>';
    // CBTmin
    var cb = (P.anchors && P.anchors.fused) ? P.anchors.fused.cbtmin_clock : null;
    if (cb != null) {
      svg += '<line x1="' + cx(cb) + '" y1="' + y0 + '" x2="' + cx(cb) + '" y2="' + y1 + '" stroke="rgba(224,162,80,.55)" stroke-dasharray="3 4"/>';
      svg += '<text x="' + (cx(cb) + 5) + '" y="' + (y0 + 12) + '" font-size="9.5" fill="#e0a250" font-family="system-ui">CBTmin</text>';
    }
    // 今日时点
    if (pl.clock && pl.clock.midpoint) {
      var mh = parseInt(pl.clock.midpoint.split(":")[0], 10) + parseInt(pl.clock.midpoint.split(":")[1], 10) / 60;
      var nearest = P.curve.reduce(function (a, b) { return Math.abs(b.clock - mh) < Math.abs(a.clock - mh) ? b : a; });
      svg += '<circle cx="' + cx(nearest.clock) + '" cy="' + cy(nearest.shift) + '" r="4.5" fill="#e0a250"/>';
      svg += '<text x="' + cx(nearest.clock) + '" y="' + (cy(nearest.shift) - 12) + '" text-anchor="middle" font-size="10" fill="#e0a250" font-family="ui-monospace,Consolas,monospace">' + esc(pl.clock.start) + "</text>";
    }
    prc.innerHTML = svg;
  }

  var prcNote = $("prcNote");
  if (prcNote) {
    prcNote.textContent =
      "红色底色＝禁光区（CBTmin ±" + SAFETY_ZONE + " h）；灰色底色＝无治疗窗；" +
      "虚线＝CBTmin；琥珀点＝今日选定时点。纵轴为相移（h，延迟为正）。";
  }

  /* ---------------------------------------------------------- 为什么：偏倚条 */
  var bias = $("biasStrip");
  if (bias && P.bias_sensitivity) {
    bias.innerHTML = P.bias_sensitivity.map(function (b) {
      var cls = b.give_light ? "b-on" : "b-off";
      var label = b.give_light && b.clock ? b.clock : "不给光";
      return '<div class="b-cell ' + cls + '" title="bias ' + b.bias_h + ' h">' +
        '<span class="b-clock">' + esc(label) + "</span>" +
        '<span class="b-bias">' + (b.bias_h > 0 ? "+" : "") + b.bias_h + "h</span></div>";
    }).join("");
  }

  /* ---------------------------------------------------------- 为什么：约束 / 备选 / 预算 */
  var cst = $("wConstraints");
  if (cst) {
    cst.innerHTML = "<h3>约束</h3><ul class=\"w-list\">" +
      (pl.constraints || []).map(function (c) { return "<li>" + esc(c) + "</li>"; }).join("") + "</ul>";
  }
  var alt = $("wAlt");
  if (alt && pl.alternatives) {
    alt.innerHTML = "<h3>备选</h3><table class=\"mini\"><thead><tr><th>时点</th><th>时长</th><th>相移</th><th>代价</th></tr></thead><tbody>" +
      pl.alternatives.map(function (a) {
        return "<tr><td>" + esc(a.clock) + "</td><td>" + (a.duration_min || "—") + " min</td><td>" +
          (a.shift != null ? a.shift : "—") + "</td><td>" + (a.cost != null ? a.cost : "—") + "</td></tr>";
      }).join("") + "</tbody></table>";
  }
  var bud = $("wBudget");
  if (bud && P.budget && P.budget.table) {
    bud.innerHTML = "<h3>误差预算</h3><table class=\"mini\"><thead><tr><th>夜数</th><th>σ (h)</th><th>损失</th></tr></thead><tbody>" +
      P.budget.table.map(function (r) {
        return "<tr><td>" + r.nights + "</td><td>" + r.sigma.toFixed(2) + "</td><td>" + (r.loss * 100).toFixed(1) + "%</td></tr>";
      }).join("") + "</tbody></table>";
    if ($("wBudgetMsg")) $("wBudgetMsg").textContent = P.budget.message || "";
  }
})();
