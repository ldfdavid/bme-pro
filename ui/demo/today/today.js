/* ==========================================================================
   今日：今日建议（占位 · 有数据后自动生成） / 今日指标 / 近 15 日曲线
   数据来自 data.js（window.TODAY_DATA，示例数据为 TODAY_SAMPLE）
   ========================================================================== */
(function () {
  "use strict";

  var NS = "http://www.w3.org/2000/svg";
  var EMPTY = window.TODAY_DATA || { series: [], today: null };
  var SAMPLE = window.TODAY_SAMPLE;
  var useSample = /[?&]sample=1/.test(location.search);
  var data = useSample && SAMPLE ? SAMPLE : EMPTY;
  var has = !!(data.today && data.series && data.series.length);

  var $ = function (id) { return document.getElementById(id); };
  var setText = function (id, t) { var el = $(id); if (el) el.textContent = t; };
  var pad = function (n) { return (n < 10 ? "0" : "") + n; };

  function hhmm(h) {
    if (h == null) return "—";
    var t = Math.round(h * 60);
    return pad(Math.floor(t / 60) % 24) + ":" + pad(t % 60);
  }
  function pct(v) { return Math.round(v * 100) + "%"; }
  function signedNum(v, digits) {
    var d = digits == null ? 0 : digits;
    return (v >= 0 ? "+" : "−") + Math.abs(v).toFixed(d);
  }
  function signedMin(m) { return (m >= 0 ? "+" : "−") + Math.abs(Math.round(m)) + " min"; }

  function median(arr) {
    var a = arr.slice().sort(function (x, y) { return x - y; });
    var m = Math.floor(a.length / 2);
    return a.length % 2 ? a[m] : (a[m - 1] + a[m]) / 2;
  }
  function stdev(arr) {
    var mu = arr.reduce(function (s, v) { return s + v; }, 0) / arr.length;
    var v = arr.reduce(function (s, x) { return s + (x - mu) * (x - mu); }, 0) / (arr.length - 1);
    return Math.sqrt(v);
  }

  /* ---------------------------------------------------------- 头部状态 */
  setText("dataState", has ? (useSample ? "示例数据" : "已接入") : "待输入");
  setText(
    "todayDate",
    has
      ? data.date + " · 第 " + (data.series.length + 1) + " 天 · 基线取前 " + data.series.length + " 天"
      : (data.date || "") + " · 等待数据"
  );
  if (useSample) {
    var note = $("sampleNote");
    if (note) note.hidden = false;
    var pf = document.querySelector(".page-foot");
    if (pf) pf.innerHTML = '数据来源：示例数据，非真实记录。<a href="?">回到空状态</a>';
  }

  var adviceBody = $("adviceBody");

  /* ---------------------------------------------------------- 指标 */
  var mids = has ? data.series.map(function (s) { return s.mid; }) : [];
  var base = has ? median(mids) : null;
  var sd = has ? stdev(mids) : null;
  var se = has ? sd / Math.sqrt(mids.length) : null;
  var th = has ? se * 1.2 : null;
  var phi = has ? data.today.mid - base : null;

  /* ---------------------------------------------------------- 今日建议
     判定 → 措施 → 边界。导入的用药/状态只作附注，不改变判定。 */
  window.TODAY = window.TODAY || {};
  window.TODAY.imported = window.TODAY.imported || { state: "", med: "" };

  function round5(h) { return Math.round(h * 12) / 12; }
  function esc(s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function renderAdvice() {
    var im = window.TODAY.imported || {};
    var srcLine = [im.state, im.med].filter(Boolean).join(" · ");
    var src = srcLine ? '<p class="ao-src">已导入：' + esc(srcLine) + "</p>" : "";

    if (!has) {
      setText("adviceState", "待输入");
      adviceBody.innerHTML = '<span class="a-empty">等待数据输入 · 有数据后自动生成</span>' + src;
      window.TODAY.advice = null;
      return;
    }

    var d = data.today.mid - base;   // 小时，正为延迟
    var z = d / se;                  // 以 SE 计
    var abs = Math.abs(z);
    var mins = (d >= 0 ? "+" : "−") + Math.round(Math.abs(d) * 60) + " min（" + abs.toFixed(1) + " SE）";
    var kind, measure;

    if (abs > 1.2) {
      if (d > 0) {
        kind = "延迟型";
        var start = round5(data.today.mid + 3);
        measure = "晨间前移窗 " + hhmm(start) + "–" + hhmm(start + 0.5) + " 给光 30 min · 7.0 klx · 4000 K";
      } else {
        kind = "提前型";
        measure = "暂不加晨光（会进一步前移）· 维持当前时点，观察 3 夜";
      }
    } else if (abs > 0.4) {
      kind = "微调档";
      measure = "维持，今日不给光；明日把给光时点" + (d > 0 ? "前移" : "后移") + " 15 min";
    } else {
      kind = "稳定";
      measure = "维持，今日不给光（|Δφ| ≤ 0.4 SE）";
    }

    setText("adviceState", useSample ? "示例" : "已生成");
    window.TODAY.advice = {
      verdict: kind,
      deltaMinutes: Math.round(d * 60),
      deltaSE: +abs.toFixed(2),
      measure: measure,
      limit: "单日相移上限 0.5 h；连续 3 天无改善转维持"
    };
    adviceBody.innerHTML =
      '<p class="ao-row"><span>判定</span>' + (abs > 1.2 ? kind + " · " : "") + mins + "</p>" +
      '<p class="ao-row"><span>措施</span>' + measure + "</p>" +
      '<p class="ao-row"><span>边界</span>单日相移上限 0.5 h；连续 3 天无改善转维持</p>' +
      src;
  }

  window.TODAY.renderAdvice = renderAdvice;
  renderAdvice();

  function medOf(key) { return median(data.series.map(function (s) { return s[key]; })); }

  /* ---------------------------------------------------------- 对外快照
     导出模块只读这些字段，不再自己算一遍。 */
  window.TODAY = window.TODAY || {};
  window.TODAY.events = window.TODAY.events || [];
  window.TODAY.sample = useSample;
  window.TODAY.hasData = has;
  window.TODAY.date = data.date;
  window.TODAY.dayIndex = has ? data.series.length + 1 : null;
  window.TODAY.baselineDays = has ? data.series.length : 0;
  window.TODAY.hhmm = hhmm;

  window.TODAY.now = function () {
    var d = new Date();
    var off = -d.getTimezoneOffset();
    var local = new Date(d.getTime() + off * 60000).toISOString().slice(0, 19);
    var sign = off >= 0 ? "+" : "-";
    return local + sign + pad(Math.floor(Math.abs(off) / 60)) + ":" + pad(Math.abs(off) % 60);
  };

  window.TODAY.logEvent = function (type, payload) {
    var e = { at: window.TODAY.now(), event: type };
    if (payload) for (var k in payload) if (Object.prototype.hasOwnProperty.call(payload, k)) e[k] = payload[k];
    window.TODAY.events.push(e);
    return e;
  };

  window.TODAY.metrics = has
    ? {
        sleepMidpointHours: data.today.mid,
        baselineMidpointHours: base,
        n: mids.length,
        sd: sd,
        se: se,
        thresholdSE: 1.2,
        thresholdMinutes: th * 60,
        deltaMinutes: (data.today.mid - base) * 60,
        deltaSE: (data.today.mid - base) / se,
        efficiency: data.today.eff,
        baselineEfficiency: medOf("eff"),
        wasoMinutes: data.today.waso,
        baselineWasoMinutes: medOf("waso"),
        amplitude: data.today.amp,
        baselineAmplitude: medOf("amp"),
        napMinutes: data.today.nap,
        missing: data.today.miss
      }
    : null;

  var items = [
    {
      k: "睡眠中点",
      v: has ? hhmm(data.today.mid) : "—",
      d: has ? "基线 " + hhmm(base) : "待输入"
    },
    {
      k: "相位偏差 Δφ",
      v: has ? signedMin(phi * 60) : "—",
      d: has ? (phi / se).toFixed(1) + " SE · 阈值 1.2 SE（±" + Math.round(th * 60) + " min）" : "待输入",
      tone: has && Math.abs(phi) > th ? "up" : ""
    },
    {
      k: "睡眠效率",
      v: has ? pct(data.today.eff) : "—",
      d: has ? signedNum((data.today.eff - medOf("eff")) * 100) + " pp vs 基线" : "待输入"
    },
    {
      k: "入睡后觉醒",
      v: has ? data.today.waso + " min" : "—",
      d: has ? signedNum(data.today.waso - medOf("waso")) + " min vs 基线" : "待输入"
    },
    {
      k: "活动振幅",
      v: has ? data.today.amp.toFixed(2) : "—",
      d: has ? signedNum(data.today.amp - medOf("amp"), 2) + " vs 基线" : "待输入"
    },
    {
      k: "数据缺失",
      v: has ? pct(data.today.miss) : "—",
      d: has ? (data.today.miss > 0.2 ? "已降权 · " : "") + "20% 降权 / 50% 安全模式" : "待输入"
    }
  ];

  var box = $("metrics");
  items.forEach(function (it) {
    var cell = document.createElement("div");
    cell.className = "metric";
    var lab = document.createElement("span");
    lab.className = "m-label";
    lab.textContent = it.k;
    var val = document.createElement("div");
    val.className = "m-value" + (has ? "" : " is-empty");
    val.textContent = it.v;
    var dl = document.createElement("div");
    dl.className = "m-delta" + (it.tone ? " " + it.tone : "");
    dl.textContent = it.d;
    cell.appendChild(lab);
    cell.appendChild(val);
    cell.appendChild(dl);
    box.appendChild(cell);
  });

  /* ---------------------------------------------------------- 曲线 */
  var svg = $("chart");
  var wrap = $("chartWrap");
  var tip = $("tip");
  var N = 15;
  var vals = has ? mids.concat([data.today.mid]) : [];

  var lo = has ? Math.min.apply(null, vals) - 0.45 : 1.6;
  var hi = has ? Math.max.apply(null, vals) + 0.45 : 4.4;
  lo = Math.floor(lo * 2) / 2;
  hi = Math.ceil(hi * 2) / 2;

  var geom = { W: 880, x0: 66, x1: 852 };

  function drawChart() {
    svg.innerHTML = "";
    var narrow = window.innerWidth < 760;
    var W = narrow ? 380 : 880;
    var H = has ? (narrow ? 300 : 360) : (narrow ? 210 : 268);
    var L = narrow ? 44 : 66, R = narrow ? 16 : 28, T = narrow ? 24 : 30, B = narrow ? 44 : 50;
    var x0 = L, x1 = W - R, y0 = T, y1 = H - B;
    var fs = narrow ? 9.5 : 10;
    var step = narrow ? 4 : 3;

    geom = { W: W, x0: x0, x1: x1 };

    svg.setAttribute("viewBox", "0 0 " + W + " " + H);

    function px(i) { return x0 + (i / (N - 1)) * (x1 - x0); }
    function py(v) { return y1 - ((v - lo) / (hi - lo)) * (y1 - y0); }

    function el(name, attrs, textContent) {
      var n = document.createElementNS(NS, name);
      for (var k in attrs) if (Object.prototype.hasOwnProperty.call(attrs, k)) n.setAttribute(k, attrs[k]);
      if (textContent != null) n.textContent = textContent;
      svg.appendChild(n);
      return n;
    }

    // 横向网格 + 纵轴时间
    for (var v = Math.ceil(lo); v <= hi; v++) {
      el("line", { x1: x0, y1: py(v), x2: x1, y2: py(v), stroke: "rgba(237,234,228,0.07)", "stroke-width": 1 });
      el("text", {
        x: x0 - 8, y: py(v) + 4, "text-anchor": "end",
        "font-family": "ui-monospace, Consolas, monospace", "font-size": fs, fill: "#717780"
      }, hhmm(v));
    }
    el("line", { x1: x0, y1: y1, x2: x1, y2: y1, stroke: "rgba(237,234,228,0.16)", "stroke-width": 1 });

    // 横轴日期
    var labels = has
      ? data.series.map(function (s) { return s.d; }).concat(["今日"])
      : (function () {
          var a = [];
          for (var j = 0; j < N; j++) a.push(j === N - 1 ? "今日" : "D-" + (N - 1 - j));
          return a;
        })();

    for (var i = 0; i < N; i++) {
      if (i % step !== 0 && i !== N - 1) continue;
      el("text", {
        x: px(i), y: y1 + 20, "text-anchor": "middle",
        "font-family": "ui-monospace, Consolas, monospace", "font-size": fs,
        fill: i === N - 1 ? "#e0a250" : "#717780"
      }, labels[i]);
    }

    window.TODAY.chart = {
      title: "近 15 日 · 睡眠中点",
      dates: labels.slice(0),
      valuesHours: has ? vals.slice(0) : [],
      baselineHours: has ? base : null,
      bandHours: has ? [base - th, base + th] : null,
      todayHours: has ? data.today.mid : null
    };

    if (!has) return;

    // ±1.2 SE 色带 + 基线
    el("rect", {
      x: x0, y: py(base + th), width: x1 - x0, height: Math.max(1, py(base - th) - py(base + th)),
      fill: "rgba(224,162,80,0.10)"
    });
    el("line", {
      x1: x0, y1: py(base), x2: x1, y2: py(base),
      stroke: "rgba(224,162,80,0.6)", "stroke-width": 1.2, "stroke-dasharray": "5 4"
    });

    // 折线（14 日 + 今日，连成一条）
    var pts = vals.map(function (m, k) { return px(k) + "," + py(m); }).join(" ");
    el("polyline", {
      points: pts, fill: "none", stroke: "rgba(237,234,228,0.75)", "stroke-width": narrow ? 1.4 : 1.6,
      "stroke-linejoin": "round", "stroke-linecap": "round"
    });
    mids.forEach(function (m, k) {
      el("circle", { cx: px(k), cy: py(m), r: narrow ? 2 : 2.6, fill: "rgba(237,234,228,0.65)" });
    });

    // 今日
    var tx = px(N - 1), ty = py(data.today.mid);
    el("circle", { cx: tx, cy: ty, r: narrow ? 8 : 10, fill: "rgba(224,162,80,0.16)" });
    el("circle", { cx: tx, cy: ty, r: narrow ? 3.8 : 4.6, fill: "#e0a250" });
    el("text", {
      x: tx, y: ty - 14, "text-anchor": "end",
      "font-family": "ui-monospace, Consolas, monospace", "font-size": fs + 1, fill: "#e0a250"
    }, hhmm(data.today.mid));

    var ce = $("chartEmpty");
    if (ce) ce.remove();
  }

  drawChart();

  var rt;
  window.addEventListener("resize", function () {
    clearTimeout(rt);
    rt = setTimeout(drawChart, 160);
  });

  /* ---------------------------------------------------------- 悬停提示 */
  if (has) {
    wrap.addEventListener("mousemove", function (e) {
      var r = svg.getBoundingClientRect();
      var vx = ((e.clientX - r.left) / r.width) * geom.W;
      var i = Math.round((vx - geom.x0) / ((geom.x1 - geom.x0) / (N - 1)));
      if (i < 0 || i > N - 1) { tip.hidden = true; return; }
      var labels = data.series.map(function (s) { return s.d; }).concat(["今日"]);
      tip.hidden = false;
      tip.innerHTML = "<b>" + labels[i] + "</b><span>" + hhmm(vals[i]) + "</span>";
      tip.style.left = (e.clientX - r.left + 14) + "px";
      tip.style.top = (e.clientY - r.top - 10) + "px";
    });
    wrap.addEventListener("mouseleave", function () { tip.hidden = true; });
  }
})();
