/* bme-pro 照护者终端原型
 * 纯原生 JS：读取 window.__PLAN__（由 scripts/export_ui.py 生成），渲染全部面板。
 * 也可以改成 fetch('sample_plan.json') 接后端。
 */
(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const plan = window.__PLAN__ || null;

  // Issue #39 P4：四种执行结果的照护者文案（与 docs/20-layers/execution/README.md 同源）
  const EXECUTION_STATUS_TEXT = {
    executed: { label: "已按处方给光", detail: "时点、剂量与处方一致；夜间安抚光单独记账，不计入治疗剂量。" },
    adjusted: { label: "已调整后执行", detail: "只做了时点平移或剂量下调，方向与处方一致，没有加量；当日预算不足时只发了部分段（BUDGET_TRUNCATED）。" },
    deferred: { label: "今日不给光", detail: "人不在家 / 设备未就绪 / 实时门控未通过 / 处方本身不给光；保持监测，明日复评。" },
    refused:  { label: "转人工确认", detail: "跌倒、新增光敏药物、时点平移会改变方向，或当日预算不足到一段都没发（BUDGET_EXCEEDED）；系统不自动给光，需照护者判断。" },
  };
  window.__EXECUTION_STATUS__ = EXECUTION_STATUS_TEXT;

  // ---------- 小工具 ----------
  const hhmm = (h) => {
    if (h === null || h === undefined) return "—";
    const t = ((Math.round(h * 60) % 1440) + 1440) % 1440;
    return String(Math.floor(t / 60)).padStart(2, "0") + ":" + String(t % 60).padStart(2, "0");
  };
  const parseHM = (s) => {
    if (!s) return null;
    const [h, m] = s.split(":").map(Number);
    return h + m / 60;
  };
  const wrap24 = (h) => ((h % 24) + 24) % 24;
  const esc = (s) =>
    String(s === null || s === undefined ? "" : s).replace(/[&<>"]/g, (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])
    );
  const pct = (x) => (x * 100).toFixed(1) + "%";
  const signed = (x, d = 2) => (x === null || x === undefined ? "—" : (x >= 0 ? "+" : "") + x.toFixed(d));

  // ---------- 头部 ----------
  function renderHeader(p) {
    $("subtitle").textContent =
      `${p.meta.pid} · ${p.meta.generated} · ${p.meta.nights} 夜 · ` +
      (p.meta.use_thermal ? "双点皮温已接入" : "仅行为锚点（无皮温）");

    const deg = p.degradation.level;
    const degCls = deg === "normal" ? "ok" : deg === "reduced" ? "warn" : "stop";
    // S5 = 用药暂停期不给光（见 interaction.js 的 stateImpact），不能用 ok 色，
    // 归入警示色；S6/S7 为停光档
    const stateCls = ["S6", "S7"].includes(p.state.code) ? "stop"
      : p.state.code === "S5" ? "warn" : "ok";
    $("badges").innerHTML = [
      `<span class="badge">${esc(p.state.code)} ${esc(p.state.note)}</span>`,
      `<span class="badge ${stateCls}">${esc(p.phenotype.label)}</span>`,
      `<span class="badge ${degCls}">降级：${esc(deg)}</span>`,
      `<span class="badge">模式：${esc(p.plan.mode)}</span>`,
    ].join("");
  }

  // ---------- 今日卡片 ----------
  function renderHero(p) {
    const pl = p.plan;
    const c = pl.clock;
    const on = pl.give_light;

    const left = on
      ? `<div class="verdict">
           <span class="label">今日给光</span>
           <span class="big">${esc(c.start)} – ${esc(c.end)}</span>
           <span class="reason">中点 ${esc(c.midpoint)} · 剂量 ${pl.dose_kedi_h.toFixed(2)} kEDI·h ·
             ${pl.duration_min} min @ ${pl.illuminance_kedi.toFixed(1)} kEDI</span>
           <div class="kv">
             <div><div class="k">预测相移 Δφ̂</div><div class="v">${signed(pl.predicted_shift)} h <small>目标 ${signed(pl.target_shift)} h</small></div></div>
             <div><div class="k">置信度</div><div class="v">${pl.confidence.toFixed(2)}</div></div>
             <div><div class="k">τ（距 CBTmin）</div><div class="v">${pl.tau.toFixed(2)} h</div></div>
             <div><div class="k">运行模式</div><div class="v">${esc(pl.mode)}</div></div>
           </div>
         </div>`
      : `<div class="verdict">
           <span class="label">今日不给光</span>
           <span class="big off">0 lx</span>
           <span class="reason">${esc(pl.reason)}</span>
           <span class="reason">${esc(p.state.code)} · ${esc(p.state.note)}</span>
           <div class="kv">
             <div><div class="k">目标相移</div><div class="v">${signed(pl.target_shift)} h</div></div>
             <div><div class="k">运行模式</div><div class="v">${esc(pl.mode)}</div></div>
           </div>
         </div>`;

    const ph = p.phenotype;
    const right = `<div class="patho">
        <h3>分型与策略</h3>
        <span class="pill">${esc(ph.label)}</span>
        <div style="font-size:13px;color:#4b5563">${esc(ph.strategy)}</div>
        <ul>${ph.reasons.map((r) => `<li>${esc(r)}</li>`).join("")}</ul>
      </div>`;

    $("hero").innerHTML =
      `<div class="hero-card ${on ? "" : "no-light"}">${left}</div>` + right;
  }

  // ---------- PRC 图 ----------
  function renderChart(p) {
    const W = 1040, H = 340;
    const PAD = { l: 56, r: 18, t: 26, b: 44 };
    const curve = p.curve;
    const shifts = curve.map((d) => d.shift);
    let lo = Math.min(...shifts), hi = Math.max(...shifts);
    const pad = (hi - lo) * 0.12 || 0.1;
    lo -= pad; hi += pad;

    const x = (h) => PAD.l + (wrap24(h) / 24) * (W - PAD.l - PAD.r);
    const y = (v) => PAD.t + ((hi - v) / (hi - lo)) * (H - PAD.t - PAD.b);

    const cbt = p.anchors.fused.cbtmin_clock;
    const zones = [];
    const addZone = (t0, t1, fill, label) => {
      // 处理跨午夜：拆成最多两段
      const a = wrap24(t0), b = wrap24(t1);
      const pieces = a <= b ? [[a, b]] : [[a, 24], [0, b]];
      pieces.forEach(([s, e], i) => {
        if (e - s <= 0.001) return;
        zones.push(`<rect x="${x(s).toFixed(1)}" y="${PAD.t}" width="${(x(e) - x(s)).toFixed(1)}"
          height="${H - PAD.t - PAD.b}" fill="${fill}"/>`);
        if (label && i === 0) {
          zones.push(`<text x="${((x(s) + x(e)) / 2).toFixed(1)}" y="${PAD.t + 14}"
            text-anchor="middle" font-size="11" fill="#6b7280">${label}</text>`);
        }
      });
    };
    addZone(cbt - 1.7, cbt + 1.7, "#eef2ff", "CBTmin 禁光");
    addZone(cbt + 6.7, cbt + 12.7, "#f3f4f6", "无治疗窗");

    // 给光窗口
    let band = "";
    if (p.plan.give_light && p.plan.clock) {
      let s = parseHM(p.plan.clock.start), e = parseHM(p.plan.clock.end);
      if (e <= s) e += 24;
      band =
        `<rect x="${x(s).toFixed(1)}" y="${PAD.t}" width="${Math.max(3, (x(e) - x(s))).toFixed(1)}"
           height="${H - PAD.t - PAD.b}" fill="#1d4ed8" opacity="0.14"/>` +
        `<line x1="${x(s).toFixed(1)}" y1="${PAD.t}" x2="${x(s).toFixed(1)}" y2="${H - PAD.b}"
           stroke="#1d4ed8" stroke-dasharray="4 3"/>`;
    }

    const path = curve
      .map((d, i) => `${i === 0 ? "M" : "L"}${x(d.clock).toFixed(1)},${y(d.shift).toFixed(1)}`)
      .join(" ");

    const ticks = [];
    for (let h = 0; h <= 24; h += 3) {
      const xx = PAD.l + (h / 24) * (W - PAD.l - PAD.r);
      ticks.push(`<line x1="${xx}" y1="${H - PAD.b}" x2="${xx}" y2="${H - PAD.b + 4}" stroke="#9ca3af"/>`);
      ticks.push(`<text x="${xx}" y="${H - PAD.b + 18}" text-anchor="middle" font-size="11" fill="#6b7280">${String(h).padStart(2, "0")}</text>`);
    }

    const zeroY = y(0).toFixed(1);
    const cbtMark =
      `<line x1="${x(cbt).toFixed(1)}" y1="${PAD.t}" x2="${x(cbt).toFixed(1)}" y2="${H - PAD.b}"
         stroke="#111827" stroke-width="1.5"/>` +
      `<circle cx="${x(cbt).toFixed(1)}" cy="${PAD.t + 6}" r="3.5" fill="#111827"/>` +
      `<text x="${(x(cbt) + 6).toFixed(1)}" y="${PAD.t + 10}" font-size="11" fill="#111827">
         CBTmin ${hhmm(cbt)}</text>`;

    $("chart").innerHTML =
      `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="PRC 曲线">
        <rect x="0" y="0" width="${W}" height="${H}" fill="#fff"/>
        ${zones.join("")}
        ${band}
        ${ticks.join("")}
        <line x1="${PAD.l}" y1="${zeroY}" x2="${W - PAD.r}" y2="${zeroY}" stroke="#9ca3af" stroke-dasharray="2 3"/>
        <text x="${PAD.l - 8}" y="${(+zeroY + 4).toFixed(1)}" text-anchor="end" font-size="11" fill="#6b7280">0</text>
        <path d="${path}" fill="none" stroke="#1d4ed8" stroke-width="2.4"/>
        ${cbtMark}
        <text x="${W - PAD.r}" y="${PAD.t + 12}" text-anchor="end" font-size="11" fill="#6b7280">
          Δφ（h）：正为延迟，负为前移</text>
      </svg>`;
  }

  // ---------- 锚点 ----------
  function renderAnchors(p) {
    const rows = [];
    const a = p.anchors.behavioral;
    rows.push(row("行为族", hhmm(a.cbtmin_clock), a.method, a.sigma_h, ""));
    p.anchors.thermal.forEach((t) => {
      rows.push(row("温度族", hhmm(t.cbtmin_clock), t.method, t.sigma_h, ""));
    });
    const f = p.anchors.fused;
    rows.push(
      `<div class="anchor-row fused">
        <div class="who">融合</div>
        <div class="val">${esc(hhmm(f.cbtmin_clock))}</div>
        <div class="method">${esc(f.notes.join("；"))}</div>
        <div class="sig">σ ${f.sigma_h.toFixed(2)} h</div>
      </div>`
    );
    $("anchors").innerHTML = rows.join("");

    function row(who, clock, method, sigma, extra) {
      return `<div class="anchor-row">
        <div class="who">${esc(who)}</div>
        <div class="val">${esc(clock)}</div>
        <div class="method">${esc(method)}${extra}</div>
        <div class="sig">σ ${sigma.toFixed(2)} h</div>
      </div>`;
    }
  }

  // ---------- 偏倚敏感性 ----------
  function renderBias(p) {
    const cells = p.bias_sensitivity.map((r) => {
      const cls = ["cell"];
      if (r.bias_h === 0) cls.push("base");
      if (!r.give_light) cls.push("off");
      const clock = r.give_light ? esc(r.clock) : "不给光";
      return `<div class="${cls.join(" ")}">
        <div class="b">${signed(r.bias_h, 1)} h</div>
        <div class="c">${clock}</div>
        <div class="s">${r.shift === null ? "—" : signed(r.shift)} h</div>
      </div>`;
    });
    $("bias").innerHTML =
      `<div class="grid">${cells.join("")}</div>
       <div class="legend">b = 估计值 − 真值。b 越大说明真实相位越早，推荐时点应相应后移；
       出现"不给光"表示该偏倚下已无可行候选（安全兜底生效）。</div>`;
  }

  // ---------- 误差预算 ----------
  function renderBudget(p) {
    const b = p.budget;
    const rows = b.table
      .map(
        (r) => `<tr><td>${r.nights}</td><td>${r.sigma.toFixed(2)} h</td><td>${pct(r.loss)}</td></tr>`
      )
      .join("");
    $("budget").innerHTML = `
      <table>
        <thead><tr><th>夜数</th><th>总误差 e(n)</th><th>峰顶幅度损失</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
      <div class="message">${esc(b.message)}　偏倚 b = ${b.bias_h.toFixed(2)} h，单夜 σ = ${b.sigma_night_h.toFixed(2)} h</div>`;
  }

  // ---------- 约束 ----------
  function renderConstraints(p) {
    const items = (p.plan.constraints || []).map((c) => `<li>${esc(c)}</li>`).join("");
    const alts = (p.plan.alternatives || [])
      .map(
        (a) => `<li>备选 ${esc(a.clock)}（${a.duration_min} min，${a.dose.toFixed(2)} kEDI·h，
               Δφ̂ ${signed(a.shift)} h，代价 ${a.cost.toFixed(3)}）</li>`
      )
      .join("");
    $("constraints").innerHTML = `<ul>${items}${alts}</ul>`;
  }

  // ---------- 启动 ----------
  function boot() {
    if (!plan) {
      $("subtitle").textContent = "未找到方案数据：先运行 python scripts/export_ui.py";
      return;
    }
    renderHeader(plan);
    renderHero(plan);
    renderChart(plan);
    renderAnchors(plan);
    renderBias(plan);
    renderBudget(plan);
    renderConstraints(plan);
    $("footer-note").textContent =
      plan.meta.note + " 生成于 " + plan.meta.generated + " · bme-pro " + plan.meta.version;
  }

  boot();
})();
