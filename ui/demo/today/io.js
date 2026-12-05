/* ==========================================================================
   今日 · 输入校验 + 光照控制
   · 格式错 → 红框 + “请输入正确的格式”
   · 数值异常 → 黄框 + 确认框（输错了，重输 / 确认导入）
   · 确认导入 → 交给 today.js 用已有数据算一条建议
   ========================================================================== */
(function () {
  "use strict";

  var root = document.querySelector(".io");
  if (!root) return;

  window.TODAY = window.TODAY || {};
  function logEvent(type, payload) {
    if (typeof window.TODAY.logEvent === "function") window.TODAY.logEvent(type, payload);
  }

  /* ---------------------------------------------------------- 光照控制 */
  var sw = document.getElementById("lightSwitch");
  var st = document.getElementById("lightState");
  var inten = document.getElementById("intensity");
  var intenVal = document.getElementById("intensityVal");
  var kel = document.getElementById("kelvin");
  var kelVal = document.getElementById("kelvinVal");
  var swatch = document.getElementById("kelvinSwatch");

  var STOPS = [
    [2000, 0xff, 0x9d, 0x4d],
    [3000, 0xff, 0xc0, 0x7a],
    [4000, 0xff, 0xf0, 0xdc],
    [5000, 0xf4, 0xf7, 0xff],
    [6500, 0xd7, 0xe5, 0xff]
  ];

  function colorAt(k) {
    for (var i = 0; i < STOPS.length - 1; i++) {
      var a = STOPS[i], b = STOPS[i + 1];
      if (k >= a[0] && k <= b[0]) {
        var t = (k - a[0]) / (b[0] - a[0]);
        return "rgb(" +
          Math.round(a[1] + (b[1] - a[1]) * t) + "," +
          Math.round(a[2] + (b[2] - a[2]) * t) + "," +
          Math.round(a[3] + (b[3] - a[3]) * t) + ")";
      }
    }
    var l = STOPS[STOPS.length - 1];
    return "rgb(" + l[1] + "," + l[2] + "," + l[3] + ")";
  }

  function paintIntensity() {
    var p = (parseFloat(inten.value) / 10) * 100;
    var off = root.classList.contains("is-off");
    inten.style.background = off
      ? "linear-gradient(to right, rgba(255,255,255,0.14), rgba(255,255,255,0.14)) center / 100% 3px no-repeat"
      : "linear-gradient(to right, #e0a250 0%, #e0a250 " + p + "%, rgba(255,255,255,0.14) " + p +
        "%, rgba(255,255,255,0.14) 100%) center / 100% 3px no-repeat";
    intenVal.textContent = parseFloat(inten.value).toFixed(1) + " klx";
    if (window.TODAY.light) window.TODAY.light.intensityKlx = parseFloat(inten.value);
  }

  function paintKelvin() {
    var k = parseInt(kel.value, 10);
    kelVal.textContent = k + " K";
    swatch.style.background = colorAt(k);
    if (window.TODAY.light) window.TODAY.light.kelvin = k;
  }

  function setOn(on, silent) {
    sw.setAttribute("aria-checked", on ? "true" : "false");
    st.textContent = on ? "已开启" : "已关闭";
    st.classList.toggle("on", on);
    root.classList.toggle("is-off", !on);
    if (window.TODAY.light) window.TODAY.light.on = on;
    if (!silent) logEvent("light", { on: on });
    paintIntensity();
  }

  window.TODAY.light = {
    on: false,
    intensityKlx: parseFloat(inten.value),
    kelvin: parseInt(kel.value, 10)
  };

  if (sw) sw.addEventListener("click", function () { setOn(sw.getAttribute("aria-checked") !== "true"); });
  if (inten) {
    inten.addEventListener("input", paintIntensity);
    inten.addEventListener("change", function () {
      logEvent("light-param", { intensityKlx: parseFloat(inten.value), kelvin: parseInt(kel.value, 10) });
    });
  }
  if (kel) {
    kel.addEventListener("input", paintKelvin);
    kel.addEventListener("change", function () {
      logEvent("light-param", { intensityKlx: parseFloat(inten.value), kelvin: parseInt(kel.value, 10) });
    });
  }
  if (sw) setOn(false, true);
  if (kel) paintKelvin();

  /* ---------------------------------------------------------- 输入校验 */
  var F = {
    state: { field: "fieldState", input: "ptState", msg: "msgState" },
    med: { field: "fieldMed", input: "medDose", msg: "msgDose" }
  };

  var RE_MED = /^\s*([\u4e00-\u9fa5A-Za-z][\u4e00-\u9fa5A-Za-z0-9·\-]{0,19})\s*([0-9]+(?:\.[0-9]+)?)\s*(mg|g|μg|ug|ml|mL|片|粒|贴|滴|IU)\s*$/;
  var RE_STATE = /^\s*([\u4e00-\u9fa5]{2,10})\s*([0-9]+(?:\.[0-9]+)?)\s*(次|回|分钟|分|min|小时|时|h|%)?\s*$/;

  function medRange(unit) {
    switch (unit) {
      case "mg": return [0.1, 2000];
      case "g": return [0.001, 2];
      case "μg": return [1, 2000000];
      case "ml": case "mL": return [0.1, 500];
      case "片": case "粒": return [0.25, 40];
      case "贴": return [0.5, 20];
      case "滴": return [0.5, 100];
      case "IU": return [1, 100000];
      default: return null;
    }
  }

  function stateRange(unit) {
    if (!unit) return [0, 500];
    if (/次|回/.test(unit)) return [0, 30];
    if (/分钟|分|min/.test(unit)) return [0, 480];
    if (/小时|时|h/.test(unit)) return [0, 24];
    if (unit === "%") return [0, 100];
    return [0, 500];
  }

  function parseMed(raw) {
    var m = RE_MED.exec(raw);
    if (!m) return null;
    var unit = m[3] === "ug" ? "μg" : m[3];
    var r = medRange(unit);
    if (!r) return null;
    return { name: m[1], num: parseFloat(m[2]), unit: unit, min: r[0], max: r[1] };
  }

  function parseState(raw) {
    var m = RE_STATE.exec(raw);
    if (!m) return null;
    var unit = m[3] || "";
    var r = stateRange(unit);
    return { name: m[1], num: parseFloat(m[2]), unit: unit, min: r[0], max: r[1] };
  }

  var dialog = document.getElementById("ioDialog");
  var dlgBody = document.getElementById("dlgBody");
  var dlgRetry = document.getElementById("dlgRetry");
  var dlgConfirm = document.getElementById("dlgConfirm");

  var pending = null;
  var confirmed = { state: null, med: null };
  var timers = {};

  function esc(s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function setMsg(key, text, type) {
    var el = document.getElementById(F[key].msg);
    var field = document.getElementById(F[key].field);
    if (!el || !field) return;
    field.classList.remove("is-error", "is-warn");
    el.className = "io-msg";
    if (!text) { el.hidden = true; el.textContent = ""; return; }
    el.hidden = false;
    el.textContent = text;
    el.className = "io-msg " + type;
    field.classList.add(type === "error" ? "is-error" : "is-warn");
  }

  function pushImport(key, raw) {
    if (!window.TODAY) return;
    window.TODAY.imported = window.TODAY.imported || { state: "", med: "" };
    window.TODAY.imported[key] = raw;
    if (typeof window.TODAY.renderAdvice === "function") window.TODAY.renderAdvice();
  }

  function openDialog(key, raw, p) {
    pending = { key: key, raw: raw };
    var unit = p.unit ? " " + p.unit : "";
    dlgBody.innerHTML =
      "「<b>" + esc(raw) + "</b>」的数值超出常见范围（" + p.min + "–" + p.max + unit + "）。<br>确认按这个值导入吗？";
    if (dialog && typeof dialog.showModal === "function") dialog.showModal();
    else if (dialog) dialog.setAttribute("open", "");
  }

  function closeDialog() {
    if (!dialog) return;
    if (typeof dialog.close === "function") dialog.close();
    else dialog.removeAttribute("open");
    pending = null;
  }

  var lastSig = {};
  function logField(key, value, status) {
    var sig = status + "|" + value;
    if (lastSig[key] === sig) return;
    lastSig[key] = sig;
    logEvent("input", {
      field: key === "med" ? "medication" : "patientState",
      value: value,
      status: status
    });
  }

  function validate(key, allowDialog) {
    var input = document.getElementById(F[key].input);
    if (!input) return;
    var raw = input.value.trim();

    if (!raw) {
      setMsg(key, "", "");
      confirmed[key] = null;
      pushImport(key, "");
      logField(key, "", "cleared");
      return;
    }

    var p = key === "med" ? parseMed(raw) : parseState(raw);

    if (!p) {
      setMsg(key, "请输入正确的格式", "error");
      confirmed[key] = null;
      pushImport(key, "");
      logField(key, raw, "format-error");
      return;
    }

    if (p.num < p.min || p.num > p.max) {
      if (confirmed[key] === raw) {
        setMsg(key, "已按异常值导入 · 仍记录", "warn");
        pushImport(key, raw);
        logField(key, raw, "range-confirmed");
        return;
      }
      setMsg(key, "超出常见范围（" + p.min + "–" + p.max + (p.unit ? " " + p.unit : "") + "）", "warn");
      pushImport(key, "");
      logField(key, raw, "range-warn");
      if (allowDialog) openDialog(key, raw, p);
      return;
    }

    setMsg(key, "", "");
    confirmed[key] = null;
    pushImport(key, raw);
    logField(key, raw, "ok");
  }

  Object.keys(F).forEach(function (key) {
    var input = document.getElementById(F[key].input);
    if (!input) return;

    input.addEventListener("input", function () {
      clearTimeout(timers[key]);
      timers[key] = setTimeout(function () { validate(key, false); }, 450);
    });

    input.addEventListener("blur", function () {
      clearTimeout(timers[key]);
      validate(key, true);
    });

    input.addEventListener("keydown", function (e) {
      if (e.key === "Enter") {
        e.preventDefault();
        clearTimeout(timers[key]);
        validate(key, true);
      }
    });
  });

  if (dlgRetry) {
    dlgRetry.addEventListener("click", function () {
      var key = pending ? pending.key : null;
      closeDialog();
      if (!key) return;
      var input = document.getElementById(F[key].input);
      if (input) { input.value = ""; input.focus(); }
      confirmed[key] = null;
      setMsg(key, "", "");
      pushImport(key, "");
      logField(key, "", "retry");
    });
  }

  if (dlgConfirm) {
    dlgConfirm.addEventListener("click", function () {
      if (!pending) { closeDialog(); return; }
      var key = pending.key;
      var raw = pending.raw;
      closeDialog();
      confirmed[key] = raw;
      setMsg(key, "已按异常值导入 · 仍记录", "warn");
      pushImport(key, raw);
      logField(key, raw, "range-confirmed");
    });
  }

  if (dialog) {
    dialog.addEventListener("close", function () { pending = null; });
  }
})();
