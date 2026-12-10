/* 照护者输入（契约字段）+ 光照直控 + 本地保存 */
(function () {
  "use strict";

  var root = document.querySelector(".io");
  if (!root) return;

  window.TODAY = window.TODAY || {};
  var T = window.TODAY;
  var $ = function (id) { return document.getElementById(id); };
  function logEvent(type, payload) { if (typeof T.logEvent === "function") T.logEvent(type, payload); }

  /* ------------------------------------------------------------ 光照直控 */
  var sw = $("lightSwitch"), st = $("lightState");
  var inten = $("intensity"), intenVal = $("intensityVal");
  var kel = $("kelvin"), kelVal = $("kelvinVal"), swatch = $("kelvinSwatch");

  var STOPS = [[2000, 0xff, 0x9d, 0x4d], [3000, 0xff, 0xc0, 0x7a], [4000, 0xff, 0xf0, 0xdc],
               [5000, 0xf4, 0xf7, 0xff], [6500, 0xd7, 0xe5, 0xff]];

  function colorAt(k) {
    for (var i = 0; i < STOPS.length - 1; i++) {
      var a = STOPS[i], b = STOPS[i + 1];
      if (k >= a[0] && k <= b[0]) {
        var t = (k - a[0]) / (b[0] - a[0]);
        return "rgb(" + Math.round(a[1] + (b[1] - a[1]) * t) + "," +
          Math.round(a[2] + (b[2] - a[2]) * t) + "," + Math.round(a[3] + (b[3] - a[3]) * t) + ")";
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
    if (T.light) T.light.intensityKlx = parseFloat(inten.value);
  }

  function paintKelvin() {
    var k = parseInt(kel.value, 10);
    kelVal.textContent = k + " K";
    swatch.style.background = colorAt(k);
    if (T.light) T.light.kelvin = k;
  }

  function setOn(on, silent) {
    sw.setAttribute("aria-checked", on ? "true" : "false");
    st.textContent = on ? "已开启" : "已关闭";
    st.classList.toggle("on", on);
    root.classList.toggle("is-off", !on);
    if (T.light) T.light.on = on;
    if (!silent) logEvent("light", { on: on });
    paintIntensity();
  }

  T.light = { on: false, intensityKlx: parseFloat(inten.value), kelvin: parseInt(kel.value, 10) };

  sw.addEventListener("click", function () {
    var next = sw.getAttribute("aria-checked") !== "true";
    if (next && parseFloat(inten.value) < 2.5) {
      var prev = parseFloat(inten.value);
      inten.value = "2.5";
      paintIntensity();
      logEvent("light-clamp", { from: prev, to: 2.5, reason: "低于治疗窗下沿" });
    }
    setOn(next);
  });
  inten.addEventListener("input", paintIntensity);
  inten.addEventListener("change", function () {
    logEvent("light-param", { intensityKlx: parseFloat(inten.value), kelvin: parseInt(kel.value, 10) });
  });
  kel.addEventListener("input", paintKelvin);
  kel.addEventListener("change", function () {
    logEvent("light-param", { intensityKlx: parseFloat(inten.value), kelvin: parseInt(kel.value, 10) });
  });
  setOn(false, true);
  paintKelvin();

  /* ------------------------------------------------------------ 契约字段 */
  var P = window.TODAY_PLAN || {};
  var SUBJECT = { pid: (P.meta || {}).pid || "NA", date: (P.meta || {}).generated || "" };
  var STORE_KEY = "adlight:caregiver:" + SUBJECT.pid + ":" + SUBJECT.date;

  var MODEL = {
    patient_state: { sleep_hours: null, awakenings: null, daytime_sleepiness: 0, agitation: "none", night_event: false },
    medication: { sedative_new: false, beta_blocker: false, antipsychotic_change: false, atrial_fibrillation: false, note: "" }
  };

  function save() {
    try {
      localStorage.setItem(STORE_KEY, JSON.stringify(MODEL));
      var el = $("saveState");
      if (el) el.textContent = "本机保存 · " + (T.hhmm ? "已存 " + new Date().toTimeString().slice(0, 5) : "已存");
    } catch (e) { /* 隐私模式忽略 */ }
  }

  function load() {
    try {
      var raw = localStorage.getItem(STORE_KEY);
      if (!raw) return;
      var o = JSON.parse(raw);
      if (o && o.patient_state && o.medication) {
        MODEL.patient_state = Object.assign(MODEL.patient_state, o.patient_state);
        MODEL.medication = Object.assign(MODEL.medication, o.medication);
      }
    } catch (e) { /* ignore */ }
  }

  function reflect() {
    if ($("sleepHours")) $("sleepHours").value = MODEL.patient_state.sleep_hours == null ? "" : MODEL.patient_state.sleep_hours;
    if ($("awakenings")) $("awakenings").value = MODEL.patient_state.awakenings == null ? "" : MODEL.patient_state.awakenings;
    if ($("medNote")) $("medNote").value = MODEL.medication.note || "";
    if ($("nightEvent")) $("nightEvent").checked = !!MODEL.patient_state.night_event;
    if ($("medSedative")) $("medSedative").checked = !!MODEL.medication.sedative_new;
    if ($("medBeta")) $("medBeta").checked = !!MODEL.medication.beta_blocker;
    if ($("medAnti")) $("medAnti").checked = !!MODEL.medication.antipsychotic_change;
    if ($("medAf")) $("medAf").checked = !!MODEL.medication.atrial_fibrillation;
    document.querySelectorAll("#segSleepiness button").forEach(function (b) {
      var on = b.getAttribute("data-v") === String(MODEL.patient_state.daytime_sleepiness);
      b.classList.toggle("on", on);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
    document.querySelectorAll("#segAgitation button").forEach(function (b) {
      var on = b.getAttribute("data-v") === MODEL.patient_state.agitation;
      b.classList.toggle("on", on);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
    var el = $("saveState");
    // 隐私模式/存储被禁时 localStorage 访问可能直接抛异常，包一层 try/catch
    var saved = false;
    try { saved = !!localStorage.getItem(STORE_KEY); } catch (e) { saved = false; }
    if (el) el.textContent = "本机保存 · " + (saved ? "已保存" : "未保存");
  }

  /* 无格式错可言：只有数值越界 */
  var dialog = $("ioDialog"), dlgBody = $("dlgBody"), dlgRetry = $("dlgRetry"), dlgConfirm = $("dlgConfirm");
  var pending = null;

  function setMsg(text) {
    var el = $("msgNum");
    if (!el) return;
    el.className = "io-msg";
    if (!text) { el.hidden = true; el.textContent = ""; return; }
    el.hidden = false;
    el.textContent = text;
    el.className = "io-msg warn";
  }

  function openDialog(label, value, lo, hi, unit) {
    pending = { label: label, value: value, lo: lo, hi: hi, unit: unit };
    dlgBody.innerHTML = "「<b>" + label + "</b> = " + value + " " + unit + "」超出常见范围（" + lo + "–" + hi + " " + unit +
      "）。<br>确认按这个值保存吗？";
    if (dialog && typeof dialog.showModal === "function") dialog.showModal();
  }
  function closeDialog() {
    if (!dialog) return;
    if (typeof dialog.close === "function") dialog.close();
    pending = null;
  }

  function checkNum(key, label, lo, hi, unit, allowDialog) {
    var input = $(key === "sleep_hours" ? "sleepHours" : "awakenings");
    if (!input) return;
    var raw = input.value.trim();
    if (raw === "") {
      MODEL.patient_state[key] = null;
      setMsg("");
      save();
      return;
    }
    var v = parseFloat(raw);
    if (isNaN(v) || v < lo || v > hi) {
      setMsg(label + " 超出常见范围（" + lo + "–" + hi + " " + unit + "）");
      if (allowDialog && !isNaN(v)) openDialog(label, v, lo, hi, unit);
      return;
    }
    MODEL.patient_state[key] = v;
    setMsg("");
    save();
    logEvent("input", { field: key, value: v });
  }

  $("sleepHours").addEventListener("blur", function () { checkNum("sleep_hours", "睡眠时长", 0, 24, "h", true); });
  $("awakenings").addEventListener("blur", function () { checkNum("awakenings", "夜间觉醒", 0, 30, "次", true); });
  $("sleepHours").addEventListener("input", function () { checkNum("sleep_hours", "睡眠时长", 0, 24, "h", false); });
  $("awakenings").addEventListener("input", function () { checkNum("awakenings", "夜间觉醒", 0, 30, "次", false); });

  document.querySelectorAll("#segSleepiness button").forEach(function (b) {
    b.addEventListener("click", function () {
      MODEL.patient_state.daytime_sleepiness = parseInt(b.getAttribute("data-v"), 10);
      reflect(); save();
      logEvent("input", { field: "daytime_sleepiness", value: MODEL.patient_state.daytime_sleepiness });
    });
  });
  document.querySelectorAll("#segAgitation button").forEach(function (b) {
    b.addEventListener("click", function () {
      MODEL.patient_state.agitation = b.getAttribute("data-v");
      reflect(); save();
      logEvent("input", { field: "agitation", value: MODEL.patient_state.agitation });
    });
  });

  [["nightEvent", "patient_state", "night_event"],
   ["medSedative", "medication", "sedative_new"],
   ["medBeta", "medication", "beta_blocker"],
   ["medAnti", "medication", "antipsychotic_change"],
   ["medAf", "medication", "atrial_fibrillation"]].forEach(function (t) {
    var el = $(t[0]);
    if (!el) return;
    el.addEventListener("change", function () {
      MODEL[t[1]][t[2]] = el.checked;
      save();
      logEvent("input", { field: t[2], value: el.checked });
    });
  });

  if ($("medNote")) {
    $("medNote").addEventListener("input", function () {
      MODEL.medication.note = $("medNote").value.trim();
      save();
    });
  }

  if ($("clearLocal")) {
    $("clearLocal").addEventListener("click", function () {
      try { localStorage.removeItem(STORE_KEY); } catch (e) { /* ignore */ }
      MODEL = {
        patient_state: { sleep_hours: null, awakenings: null, daytime_sleepiness: 0, agitation: "none", night_event: false },
        medication: { sedative_new: false, beta_blocker: false, antipsychotic_change: false, atrial_fibrillation: false, note: "" }
      };
      T.caregiver = MODEL;
      reflect();
      setMsg("");
      logEvent("input-reset", {});
    });
  }

  if (dlgRetry) {
    dlgRetry.addEventListener("click", function () {
      var key = pending && pending.label === "睡眠时长" ? "sleepHours" : "awakenings";
      closeDialog();
      var input = $(key);
      if (input) { input.value = ""; input.focus(); }
      MODEL.patient_state[key === "sleepHours" ? "sleep_hours" : "awakenings"] = null;
      setMsg("");
      save();
    });
  }
  if (dlgConfirm) {
    dlgConfirm.addEventListener("click", function () {
      if (pending) {
        MODEL.patient_state[pending.label === "睡眠时长" ? "sleep_hours" : "awakenings"] = pending.value;
        logEvent("input", { field: "confirmed-out-of-range", value: pending.value });
      }
      closeDialog();
      setMsg("已按异常值保存");
      save();
    });
  }
  if (dialog) dialog.addEventListener("close", function () { pending = null; });

  /* ------------------------------------------------------------ 时间域预检
     阈值全部来自 plan.config（剂量上限 max_executable_dose 也在其中）。 */
  var KEDI_PER_KLX = 0.7;   // 4000 K 白光近似；待 B 按 CIE S 026 核实
  var CFG = P.config || {};
  var PL = CFG.planner || {};
  var SF = CFG.safety || {};
  // 与 config.planner.max_executable_dose 一致；旧 payload 缺该键时回退 1.5
  var MAX_DOSE = PL.max_executable_dose != null ? PL.max_executable_dose : 1.5;
  var CBT = (P.anchors && P.anchors.fused) ? P.anchors.fused.cbtmin_clock : null;
  var BED_H = (P.meta && P.meta.bed_clock) || 22;
  var SAFETY = PL.safety_zone || 1.7;
  var DELAY_BED = PL.delay_to_bedtime || 3;
  var NIGHT_CAP = SF.night_illuminance_cap || 10;
  // 睡眠段（自就寝起的小时）与缓冲：payload 已带 sleep_end_t，见 context 节
  var SLEEP_END = (P.context && P.context.sleep_end_t != null) ? P.context.sleep_end_t : null;
  var SLEEP_PAD = PL.sleep_padding != null ? PL.sleep_padding : 0.5;

  function p2(n) { return (n < 10 ? "0" : "") + n; }
  function minOf(s) { var m = /^(\d{1,2}):(\d{2})$/.exec(s || ""); return m ? (+m[1]) * 60 + (+m[2]) : null; }
  function hhmmOf(mn) { mn = ((Math.round(mn) % 1440) + 1440) % 1440; return p2(Math.floor(mn / 60)) + ":" + p2(mn % 60); }
  function segsOf(a, b) {
    a = ((a % 1440) + 1440) % 1440; b = ((b % 1440) + 1440) % 1440;
    return b > a ? [[a, b]] : [[a, 1440], [0, b]];
  }
  function hits(s1, s2) {
    return s1.some(function (x) { return s2.some(function (y) { return Math.min(x[1], y[1]) > Math.max(x[0], y[0]); }); });
  }
  function deadRange() {
    var pts = (P.curve || []).filter(function (c) { return c.dead; }).map(function (c) { return c.clock; });
    if (!pts.length) return null;
    return [Math.min.apply(null, pts) * 60, Math.max.apply(null, pts) * 60];
  }
  function nearShift(clockH) {
    var best = null, d = 1e9;
    (P.curve || []).forEach(function (c) {
      var dd = Math.abs(c.clock - clockH);
      if (dd < d) { d = dd; best = c; }
    });
    return best;
  }

  function recompute() {
    var st = minOf($("cmdStart") && $("cmdStart").value);
    var en = minOf($("cmdEnd") && $("cmdEnd").value);
    var box = $("precheck");
    if (st == null || en == null || !box) return null;

    var durMin = (en - st + 1440) % 1440;
    if (!durMin) durMin = 1440;
    var klx = parseFloat(inten.value);
    var kedi = klx * KEDI_PER_KLX;
    var dose = kedi * (durMin / 60);

    if ($("cmdDur")) $("cmdDur").textContent = durMin + " min";
    if ($("cmdDose")) $("cmdDose").textContent = dose.toFixed(2) + " kEDI·h";

    var win = segsOf(st, en);
    var issues = [];

    if (CBT != null) {
      var zc = CBT * 60;
      var hit1 = hits(win, segsOf(zc - SAFETY * 60, zc + SAFETY * 60));
      issues.push({ rule: "CBTmin 邻域", ok: !hit1, checked: true,
        detail: "CBTmin " + hhmmOf(zc) + " ±" + SAFETY + " h" + (hit1 ? "，与指令重叠" : "，未重叠") });
    }

    var dr = deadRange();
    if (dr) {
      var hit2 = hits(win, segsOf(dr[0], dr[1]));
      issues.push({ rule: "无治疗窗", ok: !hit2, checked: true,
        detail: hhmmOf(dr[0]) + "–" + hhmmOf(dr[1]) + (hit2 ? "，落在窗内" : "，未落入") });
    }

    var seg = nearShift(st / 60);
    if (seg && seg.shift > 0) {
      var dmin = ((BED_H * 60 - en) + 1440) % 1440;
      issues.push({ rule: "距就寝", ok: dmin / 60 >= DELAY_BED, checked: true,
        detail: "后移段，脉冲结束距就寝 " + (dmin / 60).toFixed(1) + " h（需 ≥" + DELAY_BED + "）" });
    } else {
      issues.push({ rule: "距就寝", ok: true, checked: true, detail: "前移段，不适用" });
    }

    var nightHit = hits(win, segsOf(22 * 60, 7 * 60));
    issues.push({ rule: "夜间上限", ok: !nightHit || kedi <= NIGHT_CAP, checked: true,
      detail: nightHit ? "夜间，照度 " + kedi.toFixed(1) + " kEDI（上限 " + NIGHT_CAP + "）" : "非夜间，不适用" });

    issues.push({ rule: "剂量上限", ok: dose <= MAX_DOSE, checked: true,
      detail: dose.toFixed(2) + " kEDI·h（上限 " + MAX_DOSE + "）" });

    // 与睡眠段重叠：payload 已带 sleep_end_t（自就寝起），含 sleep_padding 缓冲；
    // 换算逻辑与 ui/interaction.js 的「与睡眠段重叠」同口径（允许跨午夜平移）
    var stT = ((st - BED_H * 60) % 1440 + 1440) % 1440;
    var enT = ((en - BED_H * 60) % 1440 + 1440) % 1440;
    if (enT <= stT) enT += 1440;
    var sleepHit = false;
    if (SLEEP_END != null) {
      [0, 1440, -1440].forEach(function (sh) {
        if (!(enT + sh <= 0 - SLEEP_PAD * 60 || stT + sh >= SLEEP_END * 60 + SLEEP_PAD * 60)) {
          sleepHit = true;
        }
      });
    }
    issues.push({ rule: "睡眠重叠", ok: !sleepHit, checked: SLEEP_END != null,
      detail: SLEEP_END == null
        ? "未校验：payload 缺 sleep_end_t"
        : (sleepHit ? "与睡眠段重叠（含 " + SLEEP_PAD + " h 缓冲）"
          : "未与睡眠段重叠（起床 " + hhmmOf(SLEEP_END * 60 + BED_H * 60) + "，含 " + SLEEP_PAD + " h 缓冲）") });

    var checked = issues.filter(function (i) { return i.checked; }).length;
    var bad = issues.filter(function (i) { return i.checked && !i.ok; }).length;
    var blocked = bad > 0;

    box.className = "precheck" + (blocked ? " blocked" : "");
    var frag = document.createDocumentFragment();

    var head = document.createElement("div");
    head.className = "pc-head";
    head.innerHTML = "时间域预检 <b>" + checked + "/6 已校验</b><span" +
      (blocked ? ' class="bad">· 已拦截 ' + bad + " 条</span>" : ">· 可执行</span>");
    frag.appendChild(head);

    issues.forEach(function (i) {
      var row = document.createElement("div");
      row.className = "pc-row " + (i.checked ? (i.ok ? "ok" : "bad") : "pc-skip");
      var dot = document.createElement("span");
      dot.className = "pc-dot";
      var name = document.createElement("span");
      name.className = "pc-name";
      name.textContent = i.rule;
      var detail = document.createElement("span");
      detail.className = "pc-detail";
      detail.textContent = i.detail;
      row.appendChild(dot);
      row.appendChild(name);
      row.appendChild(detail);
      frag.appendChild(row);
    });
    box.replaceChildren(frag);

    if (sw) {
      sw.disabled = blocked;
      sw.setAttribute("aria-disabled", blocked ? "true" : "false");
      if (blocked && sw.getAttribute("aria-checked") === "true") setOn(false);
    }

    T.check = {
      blocked: blocked,
      checked: checked + "/6",
      issues: issues,
      command: {
        start_clock: hhmmOf(st),
        end_clock: hhmmOf(en),
        duration_min: durMin,
        illuminance_kedi: +kedi.toFixed(2),
        dose_kedi_h: +dose.toFixed(2),
        // 光谱枚举与后端 execution.light.SPECTRUMS 对齐：morning / evening / night
        // （night 由系统夜间安抚光使用；手动指令落在夜间时段时也标 night，
        // 并受「夜间上限」规则约束）
        spectrum: nightHit ? "night" : (parseInt(kel.value, 10) <= 3500 ? "evening" : "morning")
      }
    };
    return T.check;
  }

  ["cmdStart", "cmdEnd"].forEach(function (id) {
    if ($(id)) $(id).addEventListener("input", recompute);
  });
  inten.addEventListener("input", recompute);
  kel.addEventListener("input", recompute);
  kel.addEventListener("change", recompute);

  T.caregiver = MODEL;
  T.subject = SUBJECT;
  T.storeKey = STORE_KEY;

  load();
  reflect();
  recompute();
})();
