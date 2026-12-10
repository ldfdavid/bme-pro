/* bme-pro 照护者操作台
 *
 * 三件事：
 *   ① 录入患者状态  ② 录入用药变化  ③ 手动下达给光指令
 *
 * 设计边界（与 AGENTS.md 一致）：
 *   - 只在本机浏览器保存（localStorage），不上传任何数据
 *   - 校验只用**时间域硬约束**（睡眠重叠 / 禁光区 / 无治疗窗 / 距就寝 / 剂量上限）
 *   - 不在这里重算 PRC 相移——那是 Python 侧 prc_model 的职责，前端复刻会漂移
 *   - 阈值一律从 sample_plan.json 的 config 读取，不硬编码
 */
(function () {
  "use strict";

  const P = window.__PLAN__;
  if (!P) return;

  const $ = (id) => document.getElementById(id);
  const PL = P.config.planner;
  const SAFE = P.config.safety;

  const bedClock = Number(P.meta.bed_clock);
  const cbtT = Number(P.context.cbtmin_t);        // 自就寝起的小时
  const sleepEndT = Number(P.context.sleep_end_t);
  const sleepPad = Number(PL.sleep_padding ?? 0.5);

  /** 与 config.planner.max_executable_dose 保持一致（旧 payload 无此键时回退 1.5） */
  const MAX_DOSE = Number(PL.max_executable_dose ?? 1.5);

  // ---------- 时间工具 ----------
  const toT = (clockH) => (((clockH - bedClock) % 24) + 24) % 24;
  const circ = (x) => {
    const d = Math.abs(x) % 24;
    return Math.min(d, 24 - d);
  };
  const hm2h = (s) => {
    const [h, m] = s.split(":").map(Number);
    return h + m / 60;
  };
  const h2hm = (x) => {
    const t = ((Math.round(x * 60) % 1440) + 1440) % 1440;
    return String(Math.floor(t / 60)).padStart(2, "0") + ":" + String(t % 60).padStart(2, "0");
  };
  const signed = (x, d = 2) => (x === null || x === undefined ? "—" : (x >= 0 ? "+" : "") + x.toFixed(d));

  // ---------- 读取表单 ----------
  function readState() {
    return {
      sleep_hours: Number($("inSleep").value),
      awakenings: Number($("inAwaken").value),
      daytime_sleepiness: Number($("inSleepy").value),
      agitation: $("inAgitation").value,
      night_event: $("inNightEvent").checked,
    };
  }

  function readMed() {
    return {
      sedative_new: $("inSedative").checked,
      beta_blocker: $("inBeta").checked,
      antipsychotic_change: $("inAntipsych").checked,
      atrial_fibrillation: $("inAf").checked,
      note: $("inMedNote").value.trim(),
    };
  }

  function readCmd() {
    const startH = hm2h($("inStart").value || "07:00");
    const endH = hm2h($("inEnd").value || "07:30");
    let t0 = toT(startH);
    let t1 = toT(endH);
    if (t1 <= t0) t1 += 24;
    const dur = (t1 - t0) * 60;
    const illum = Number($("inIllum").value) || 0;
    return {
      enabled: $("inManual").checked,
      start_clock: $("inStart").value,
      end_clock: $("inEnd").value,
      illuminance_kedi: illum,
      spectrum: $("inSpectrum").value,
      t0,
      t1,
      duration_min: Math.round(dur),
      dose_kedi_h: (illum * dur) / 60,
    };
  }

  // ---------- 校验：时间域硬约束 ----------
  function validate(cmd) {
    const issues = [];
    const block = (text) => issues.push({ level: "block", text });
    const warn = (text) => issues.push({ level: "warn", text });
    const pass = (text) => issues.push({ level: "ok", text });

    if (cmd.duration_min <= 0) {
      block("终点必须晚于起点");
      return issues;
    }
    if (cmd.duration_min > 120) block(`时长 ${cmd.duration_min} min 超过单次上限 120 min`);

    // 与睡眠段重叠（含 0.5 h 间隔，允许跨午夜平移）
    let overlaps = false;
    for (const shift of [0, 24, -24]) {
      if (!(cmd.t1 + shift <= 0 - sleepPad || cmd.t0 + shift >= sleepEndT + sleepPad)) {
        overlaps = true;
      }
    }
    if (overlaps) block("与睡眠段重叠：不得在睡眠期间给治疗光");
    else pass("不在睡眠段内");

    const mid = (cmd.t0 + cmd.t1) / 2;
    const tau = ((mid - cbtT) % 24 + 24) % 24;

    if (circ(tau) < Number(PL.safety_zone)) block(`τ = ${tau.toFixed(2)} h，落在 CBTmin 邻域禁光区（±${PL.safety_zone} h）`);
    else pass(`τ = ${tau.toFixed(2)} h，不在禁光区`);

    if (tau >= PL.dead_zone[0] && tau <= PL.dead_zone[1]) {
      block(`τ = ${tau.toFixed(2)} h，落在无治疗窗（${PL.dead_zone[0]}–${PL.dead_zone[1]} h）`);
    } else {
      pass(`τ = ${tau.toFixed(2)} h，不在无治疗窗`);
    }

    if (tau > PL.dead_zone[1]) {
      const lSleep = 24 - cmd.t1;
      if (lSleep < PL.delay_to_bedtime) {
        block(`后移段脉冲结束距就寝仅 ${lSleep.toFixed(1)} h，要求 ≥ ${PL.delay_to_bedtime} h`);
      } else {
        pass(`后移段距就寝 ${lSleep.toFixed(1)} h ≥ ${PL.delay_to_bedtime} h`);
      }
    }

    if (cmd.dose_kedi_h > MAX_DOSE) {
      block(`剂量 ${cmd.dose_kedi_h.toFixed(2)} kEDI·h 超过可执行上限 ${MAX_DOSE}`);
    } else {
      pass(`剂量 ${cmd.dose_kedi_h.toFixed(2)} kEDI·h ≤ 上限 ${MAX_DOSE}`);
    }

    if (cmd.spectrum === "night" && cmd.illuminance_kedi > Number(SAFE.night_illuminance_cap)) {
      block(`夜间光谱照度 ${cmd.illuminance_kedi} kEDI 超过夜间上限 ${SAFE.night_illuminance_cap} kEDI`);
    }

    return issues;
  }

  // ---------- 用药 / 状态对状态机的影响 ----------
  function stateImpact(med) {
    if (med.atrial_fibrillation) {
      return { code: "S7", level: "stop", text: "房颤：心率通道不适格，临床联锁生效 → 停光、转人工随访" };
    }
    if (med.sedative_new || med.antipsychotic_change) {
      return { code: "S5", level: "stop", text: "新增/加量镇静催眠药或调整抗精神病药 → 用药暂停期，不给光" };
    }
    if (med.beta_blocker) {
      return { code: "S3", level: "warn", text: "β 阻滞剂：心率情境效度 0.4，心率通道降权（仍可出方案）" };
    }
    return null;
  }

  // ---------- 渲染 ----------
  function render() {
    const st = readState();
    const med = readMed();
    const cmd = readCmd();

    $("cmdDerived").textContent = cmd.duration_min > 0
      ? `${cmd.duration_min} min @ ${cmd.illuminance_kedi.toFixed(1)} kEDI = ${cmd.dose_kedi_h.toFixed(2)} kEDI·h`
      : "—";

    const impact = stateImpact(med);
    $("medEffect").textContent = impact ? `${impact.code}：${impact.text}` : "无用药相关状态切换";

    const issues = cmd.enabled ? validate(cmd) : [];
    const blocked = issues.some((i) => i.level === "block") || (impact && impact.level === "stop");

    const base = P.plan;
    const rows = [];

    // 系统建议
    rows.push(
      `<div class="cr-row"><span class="cr-k">系统建议</span><span class="cr-v">` +
        (base.give_light
          ? `${base.clock.start}–${base.clock.end}，${base.dose_kedi_h.toFixed(2)} kEDI·h`
          : "今日不给光") +
        `</span></div>`
    );

    // 手动指令
    if (cmd.enabled) {
      rows.push(
        `<div class="cr-row"><span class="cr-k">手动指令</span><span class="cr-v">` +
          `${cmd.start_clock}–${cmd.end_clock}，${cmd.dose_kedi_h.toFixed(2)} kEDI·h（${cmd.duration_min} min）` +
          `</span></div>`
      );
    }

    // 状态机
    if (impact) {
      rows.push(
        `<div class="cr-row"><span class="cr-k">状态切换</span><span class="cr-v ${impact.level === "stop" ? "bad" : "warnv"}">` +
          `${impact.code} · ${impact.text}</span></div>`
      );
    }

    // 患者状态摘要
    rows.push(
      `<div class="cr-row"><span class="cr-k">状态摘要</span><span class="cr-v">` +
        `睡眠 ${st.sleep_hours} h，觉醒 ${st.awakenings} 次，嗜睡 ${st.daytime_sleepiness}/10，` +
        `激越 ${st.agitation}${st.night_event ? "，昨夜有离床/跌倒" : ""}` +
        `</span></div>`
    );

    // 校验结果
    if (cmd.enabled && issues.length) {
      const lis = issues
        .map((i) => `<li class="${i.level}">${i.level === "block" ? "✗" : i.level === "warn" ? "!" : "✓"} ${i.text}</li>`)
        .join("");
      rows.push(`<div class="cr-row"><span class="cr-k">约束校验</span><ul class="cr-list">${lis}</ul></div>`);
    }

    // 结论
    const verdict = blocked
      ? `<span class="bad">不可执行</span> — ${impact && impact.level === "stop" ? "状态机已禁止给光" : "存在硬约束冲突"}`
      : cmd.enabled
      ? `<span class="good">可执行</span> — 时间域约束全部通过；相移预测需回后端计算`
      : `<span class="neutral">未启用手动指令</span> — 按系统建议执行`;

    rows.push(`<div class="cr-verdict">${verdict}</div>`);

    $("consoleReport").innerHTML = rows.join("");
    $("btnExport").disabled = false;
    return { st, med, cmd, issues, blocked, impact };
  }

  // ---------- 持久化 ----------
  const KEY = `adlight:caregiver:${P.meta.pid}:${P.meta.generated}`;

  function snapshot() {
    const { st, med, cmd, issues, blocked, impact } = render();
    return {
      schema: "adlight.caregiver-input/1",
      generated_at: new Date().toISOString(),
      subject: { pid: P.meta.pid, date: P.meta.generated },
      patient_state: st,
      medication: med,
      manual_command: cmd.enabled
        ? {
            start_clock: cmd.start_clock,
            end_clock: cmd.end_clock,
            duration_min: cmd.duration_min,
            illuminance_kedi: cmd.illuminance_kedi,
            dose_kedi_h: Number(cmd.dose_kedi_h.toFixed(3)),
            spectrum: cmd.spectrum,
          }
        : null,
      precheck: {
        state: impact ? impact.code : P.state.code,
        blocked: Boolean(blocked),
        issues: issues.map((i) => ({ level: i.level, text: i.text })),
      },
      base_plan: {
        give_light: P.plan.give_light,
        clock: P.plan.clock,
        dose_kedi_h: P.plan.dose_kedi_h,
      },
    };
  }

  function save() {
    try {
      localStorage.setItem(KEY, JSON.stringify(snapshot()));
      $("saveHint").textContent = "已保存到本机";
    } catch (e) {
      $("saveHint").textContent = "本机保存失败（可能禁用了 localStorage）";
    }
  }

  function restore() {
    let raw = null;
    try {
      raw = localStorage.getItem(KEY);
    } catch (e) {
      return;
    }
    if (!raw) return;
    try {
      const d = JSON.parse(raw);
      const s = d.patient_state || {};
      const m = d.medication || {};
      const c = d.manual_command || {};
      if (s.sleep_hours !== undefined) $("inSleep").value = s.sleep_hours;
      if (s.awakenings !== undefined) $("inAwaken").value = s.awakenings;
      if (s.daytime_sleepiness !== undefined) $("inSleepy").value = s.daytime_sleepiness;
      if (s.agitation) $("inAgitation").value = s.agitation;
      $("inNightEvent").checked = Boolean(s.night_event);
      $("inSedative").checked = Boolean(m.sedative_new);
      $("inBeta").checked = Boolean(m.beta_blocker);
      $("inAntipsych").checked = Boolean(m.antipsychotic_change);
      $("inAf").checked = Boolean(m.atrial_fibrillation);
      $("inMedNote").value = m.note || "";
      if (c.start_clock) {
        $("inManual").checked = true;
        $("inStart").value = c.start_clock;
        $("inEnd").value = c.end_clock;
        $("inIllum").value = c.illuminance_kedi;
        if (c.spectrum) $("inSpectrum").value = c.spectrum;
      }
    } catch (e) {
      /* 数据损坏就忽略，不阻断界面 */
    }
  }

  // ---------- 导出 ----------
  function exportJson() {
    const data = snapshot();
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `caregiver-input-${P.meta.pid}-${P.meta.generated}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    $("saveHint").textContent = "已导出 JSON，可交给后端重算";
  }

  // ---------- 绑定 ----------
  function bind() {
    const formIds = ["formState", "formMed", "formCmd"];
    formIds.forEach((fid) => {
      const el = $(fid);
      if (el) {
        el.addEventListener("input", () => {
          render();
          save();
        });
        el.addEventListener("change", () => {
          render();
          save();
        });
        el.addEventListener("submit", (e) => e.preventDefault());
      }
    });

    $("btnExport").addEventListener("click", exportJson);
    $("btnReset").addEventListener("click", () => {
      try {
        localStorage.removeItem(KEY);
      } catch (e) {
        /* ignore */
      }
      $("inSleep").value = 7.5;
      $("inAwaken").value = 6;
      $("inSleepy").value = 4;
      $("inAgitation").value = "none";
      $("inNightEvent").checked = false;
      $("inSedative").checked = false;
      $("inBeta").checked = false;
      $("inAntipsych").checked = false;
      $("inAf").checked = false;
      $("inMedNote").value = "";
      $("inManual").checked = false;
      $("inStart").value = "07:00";
      $("inEnd").value = "07:30";
      $("inIllum").value = 2.3;
      $("inSpectrum").value = "morning";
      $("saveHint").textContent = "已清空";
      render();
    });
  }

  restore();
  bind();
  render();
  $("saveHint").textContent = "输入会自动保存在本机";
})();
