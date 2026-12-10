# C5 · 离线演示（断网可用）

## 验收步骤

1. 断开网络（关 Wi-Fi / 拔网线）。
2. 双击 `ui/index.html` 进入整站，或 `ui/demo/today/index.html` 进入控制面板。
3. 走完整流程：今日卡片（结论 + 分型 + 建议）→ 六指标 → 偏倚敏感性 →
   照护者输入（用药 / 状态 / 手动指令）→ 校验 → 导出 JSON。
4. 全程无外部请求；`node ui/check_logic.js`（本机需 Node，人工步骤）输出「结果：全部通过」。

## 为什么能断网

- `ui/sample_plan.js` 用 `window.__PLAN__` 全局变量，`file://` 下不触发同源策略；
  直接 `fetch('sample_plan.json')` 会被浏览器拦截，所以导出脚本同时写 JSON 与 JS 两份。
- 样式、脚本、SVG 全部本地相对路径；`ui/` 下无 CDN 字体、无外部 `<script src>`。
- 演示子站的数据在 `ui/demo/today/data.js` 的 `TODAY_DATA` 里，不请求 API。

静态核对命令（应无输出）：

```bash
grep -rn "https\?://" ui/ --include=*.html --include=*.js | grep -v "^\s*//" || true
```

浏览器实机断网演示由答辩彩排完成（C6 脚本），代码侧只保证零外部资源依赖。

## 复现命令

```bash
uv run python scripts/export_ui.py --target demo --tendency early --scenario delayed
node ui/check_logic.js
```

演示载荷是 `--target demo --tendency early --scenario delayed`：显式指定演示用强制分型，
真实数据路径（`scripts/plan_real.py`）没有 `--scenario`，分型只能由数据得出。
