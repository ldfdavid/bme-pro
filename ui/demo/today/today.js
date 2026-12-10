/* 近 15 日睡眠中点曲线（数据来自 data.js；plan 为合成时用示例序列）。 */
(function () {
  "use strict";

  var NS = "http://www.w3.org/2000/svg";
  var EMPTY = window.TODAY_DATA || { series: [], today: null };
  var SAMPLE = window.TODAY_SAMPLE;
  var planDemo = !!(window.TODAY_PLAN && window.TODAY_PLAN.demo);
  var useSample = planDemo || /[?&]sample=1/.test(location.search);
  var data = useSample && SAMPLE ? SAMPLE : EMPTY;
  var has = !!(data.today && data.series && data.series.length);

  var T = (window.TODAY = window.TODAY || {});
  var $ = function (id) { return document.getElementById(id); };
  var pad = function (n) { return (n < 10 ? "0" : "") + n; };

  function hhmm(h) {
    if (h == null) return "—";
    var t = Math.round(h * 60);
    return pad(Math.floor(t / 60) % 24) + ":" + pad(t % 60);
  }
  T.hhmm = hhmm;

  T.events = T.events || [];
  T.now = function () {
    var d = new Date();
    var off = -d.getTimezoneOffset();
    var local = new Date(d.getTime() + off * 60000).toISOString().slice(0, 19);
    return local + (off >= 0 ? "+" : "-") + pad(Math.floor(Math.abs(off) / 60)) + ":" + pad(Math.abs(off) % 60);
  };
  T.logEvent = function (type, payload) {
    var e = { at: T.now(), event: type };
    if (payload) for (var k in payload) if (Object.prototype.hasOwnProperty.call(payload, k)) e[k] = payload[k];
    T.events.push(e);
    return e;
  };

  var svg = $("chart");
  var wrap = $("chartWrap");
  var tip = $("tip");
  if (!svg) return;

  var N = 15;
  var mids = has ? data.series.map(function (s) { return s.mid; }) : [];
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
    var L = narrow ? 44 : 66, R = narrow ? 16 : 28, TT = narrow ? 24 : 30, B = narrow ? 44 : 50;
    var x0 = L, x1 = W - R, y0 = TT, y1 = H - B;
    var fs = narrow ? 9.5 : 10;
    var step = narrow ? 4 : 3;
    geom = { W: W, x0: x0, x1: x1 };
    svg.setAttribute("viewBox", "0 0 " + W + " " + H);
    var narrowQ = narrow;

    function px(i) { return x0 + (i / (N - 1)) * (x1 - x0); }
    function py(v) { return y1 - ((v - lo) / (hi - lo)) * (y1 - y0); }
    function el(name, attrs, txt) {
      var n = document.createElementNS(NS, name);
      for (var k in attrs) if (Object.prototype.hasOwnProperty.call(attrs, k)) n.setAttribute(k, attrs[k]);
      if (txt != null) n.textContent = txt;
      svg.appendChild(n);
      return n;
    }

    for (var v = Math.ceil(lo); v <= hi; v++) {
      el("line", { x1: x0, y1: py(v), x2: x1, y2: py(v), stroke: "rgba(237,234,228,0.07)", "stroke-width": 1 });
      el("text", { x: x0 - 8, y: py(v) + 4, "text-anchor": "end",
        "font-family": "ui-monospace, Consolas, monospace", "font-size": fs, fill: "#717780" }, hhmm(v));
    }
    el("line", { x1: x0, y1: y1, x2: x1, y2: y1, stroke: "rgba(237,234,228,0.16)", "stroke-width": 1 });

    var labels = has ? data.series.map(function (s) { return s.d; }).concat(["今日"])
      : (function () { var a = []; for (var j = 0; j < N; j++) a.push(j === N - 1 ? "今日" : "D-" + (N - 1 - j)); return a; })();

    for (var i = 0; i < N; i++) {
      if (i % step !== 0 && i !== N - 1) continue;
      el("text", { x: px(i), y: y1 + 20, "text-anchor": "middle",
        "font-family": "ui-monospace, Consolas, monospace", "font-size": fs,
        fill: i === N - 1 ? "#e0a250" : "#717780" }, labels[i]);
    }

    T.chart = {
      title: "近 15 日 · 睡眠中点",
      dates: labels.slice(0),
      valuesHours: has ? vals.slice(0) : [],
      baselineHours: null,
      bandHours: null,
      todayHours: has ? data.today.mid : null
    };

    if (!has) return;

    var pts = vals.map(function (m, k) { return px(k) + "," + py(m); }).join(" ");
    el("polyline", { points: pts, fill: "none", stroke: "rgba(237,234,228,0.75)", "stroke-width": narrowQ ? 1.4 : 1.6,
      "stroke-linejoin": "round", "stroke-linecap": "round" });
    mids.forEach(function (m, k) { el("circle", { cx: px(k), cy: py(m), r: narrowQ ? 2 : 2.6, fill: "rgba(237,234,228,0.65)" }); });

    var tx = px(N - 1), ty = py(data.today.mid);
    el("circle", { cx: tx, cy: ty, r: narrowQ ? 8 : 10, fill: "rgba(224,162,80,0.16)" });
    el("circle", { cx: tx, cy: ty, r: narrowQ ? 3.8 : 4.6, fill: "#e0a250" });
    el("text", { x: tx, y: ty - 14, "text-anchor": "end",
      "font-family": "ui-monospace, Consolas, monospace", "font-size": fs + 1, fill: "#e0a250" }, hhmm(data.today.mid));

    var ce = $("chartEmpty");
    if (ce) ce.remove();
  }

  drawChart();
  var rt;
  window.addEventListener("resize", function () { clearTimeout(rt); rt = setTimeout(drawChart, 160); });

  if (has && wrap && tip) {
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
