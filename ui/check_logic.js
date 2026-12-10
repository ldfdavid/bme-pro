/* 交互面板的纯逻辑验证：用最小假 DOM 跑 interaction.js 的校验分支。
   只验证"哪条约束被触发"，不验证浏览器渲染。

   运行方式：**人工运行**（CI 流水线没有 node，不自动跑本脚本）。
   提交前由人工在本机执行并确认全部通过：

       node ui/check_logic.js

   断言常数一律从 ui/sample_plan.json 推导（config.planner.safety_zone /
   dead_zone / max_executable_dose、context.sleep_end_t 等），不在本文件
   里复制字面量——config 一改，这里跟着 payload 走，不会漂移。
*/
const fs = require("fs");
const path = require("path");

const root = path.resolve(__dirname, "..");
const planPath = path.join(root, "ui", "sample_plan.json");
const code = fs.readFileSync(path.join(root, "ui", "interaction.js"), "utf8");
const PLAN = JSON.parse(fs.readFileSync(planPath, "utf8"));

function runScenario(name, overrides) {
  const store = new Map();
  const el = (id) => {
    if (!store.has(id)) {
      store.set(id, {
        value: "",
        checked: false,
        textContent: "",
        innerHTML: "",
        disabled: false,
        addEventListener() {},
      });
    }
    return store.get(id);
  };
  const base = {
    inSleep: "7.5", inAwaken: "6", inSleepy: "4", inAgitation: "none",
    inMedNote: "", inStart: "07:00", inEnd: "07:30", inIllum: "2.3", inSpectrum: "morning",
  };
  const vals = Object.assign({}, base, overrides || {});
  for (const [k, v] of Object.entries(vals)) el(k).value = v;
  for (const k of ["inNightEvent", "inSedative", "inBeta", "inAntipsych", "inAf", "inManual"]) {
    el(k).checked = Boolean((overrides || {})[k]);
  }

  const document = {
    getElementById: el,
    createElement: () => ({ click() {}, style: {} }),
    body: { appendChild() {}, removeChild() {} },
  };
  const window = { __PLAN__: PLAN };
  const localStorage = { getItem: () => null, setItem() {}, removeItem() {} };
  const Blob = class {};
  const URL = { createObjectURL: () => "blob:", revokeObjectURL() {} };

  const fn = new Function("window", "document", "localStorage", "Blob", "URL", code);
  fn(window, document, localStorage, Blob, URL);

  const html = el("consoleReport").innerHTML;
  const blocks = (html.match(/class="block"/g) || []).length;
  const oks = (html.match(/class="ok"/g) || []).length;
  const bad = /不可执行/.test(html);
  const good = /class="good"/.test(html);

  console.log(`\n[${name}]`);
  console.log(`  硬约束冲突 ${blocks} 条 / 通过 ${oks} 条 / 结论：${bad ? "不可执行" : good ? "可执行" : "未启用"}`);
  const texts = [...html.matchAll(/<li class="(block|warn|ok)">([^<]*)<\/li>/g)];
  texts.slice(0, 6).forEach((m) => console.log(`    ${m[2].trim()}`));
  return { blocks, bad };
}

const P = PLAN.context;
const cbt = Number(P.cbtmin_t);
const bed = Number(PLAN.meta.bed_clock);
const sleepEndT = Number(P.sleep_end_t);
const hm = (t) => {
  const v = ((Math.round(((t + 24) % 24) * 60) % 1440) + 1440) % 1440;
  return String(Math.floor(v / 60)).padStart(2, "0") + ":" + String(v % 60).padStart(2, "0");
};
const clockOf = (tSinceBed) => hm(tSinceBed + bed);

// 阈值一律从 payload 的 config 推导（interaction.js 同源读取）
const CFG = PLAN.config || {};
const PL = CFG.planner || {};
const SAFETY = Number(PL.safety_zone ?? 1.7);
const DZ = PL.dead_zone && PL.dead_zone.length === 2 ? PL.dead_zone : [6.7, 12.7];
const MAX_DOSE = Number(PL.max_executable_dose ?? 1.5);

let fail = 0;
function expect(cond, msg) {
  if (!cond) {
    console.log(`  x 期望失败：${msg}`);
    fail++;
  } else {
    console.log(`  v ${msg}`);
  }
}

console.log(`参照：CBTmin(钟点)~${hm(cbt + bed)}，睡眠结束~${clockOf(sleepEndT)}，` +
  `无治疗窗 τ∈[${DZ[0]}, ${DZ[1]}] h，剂量上限 ${MAX_DOSE} kEDI·h`);

let r = runScenario("手动 07:00-07:30", { inManual: true });
expect(r.blocks === 0 && !r.bad, "正常时段应无冲突（剂量 2.3 kEDI × 0.5 h = 1.15 ≤ 上限）");

// 取禁光半径的 1/5 作偏移，保证落在 ±safety_zone 内且由 payload 推导
const nearCbt = clockOf(cbt + SAFETY * 0.2);
r = runScenario(`手动 ${nearCbt}（CBTmin 邻域）`, {
  inManual: true, inStart: nearCbt, inEnd: hm(cbt + SAFETY * 0.2 + 1 / 6 + bed),
});
expect(r.blocks >= 1 && r.bad, "CBTmin 邻域必须被拦");

const deadMid = (DZ[0] + DZ[1]) / 2;
const deadStart = clockOf(cbt + deadMid);
r = runScenario(`手动 ${deadStart}（无治疗窗）`, {
  inManual: true, inStart: deadStart, inEnd: hm(cbt + deadMid + 0.5 + bed),
});
expect(r.blocks >= 1 && r.bad, "无治疗窗必须被拦");

const inSleep = clockOf(sleepEndT * 0.25);
r = runScenario(`手动 ${inSleep}（睡眠段内）`, {
  inManual: true, inStart: inSleep, inEnd: hm(sleepEndT * 0.25 + 0.5 + bed),
});
expect(r.blocks >= 1 && r.bad, "睡眠段内必须被拦");

// 剂量 = MAX_DOSE kEDI × 2 h = 2×MAX_DOSE，必超上限
r = runScenario(`剂量超限 ${MAX_DOSE} kEDI x 120 min`, {
  inManual: true, inIllum: String(MAX_DOSE), inStart: "07:00", inEnd: "09:00",
});
expect(r.blocks >= 1 && r.bad, "剂量超限必须被拦");

r = runScenario("新增镇静药", { inSedative: true });
expect(r.bad, "镇静药应触发 S5 且禁止给光");

r = runScenario("房颤", { inAf: true });
expect(r.bad, "房颤应触发 S7 且禁止给光");

r = runScenario("未启用手动指令", {});
expect(r.blocks === 0, "未启用时不应报冲突");

console.log(`\n结果：${fail === 0 ? "全部通过" : fail + " 项不符合预期"}`);
process.exit(fail === 0 ? 0 : 1);
