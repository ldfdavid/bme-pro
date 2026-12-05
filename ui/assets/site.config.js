/* ==========================================================================
   站点配置 —— 子站接入只改这一个文件
   · tree 的每一项 = 左栏一个节点 + 总页一张入口卡
   · status: "ready"（已成页）| "soon"（接口预留，正文未建）
   · 接入子站时：把 status 改成 ready，path 指向它自己的入口页
   ========================================================================== */

window.SITE = {
  "meta": {
    "title": "准闭环自适应光疗系统",
    "cohort": "BME1101",
    "term": "2026.12"
  },
  "demo": {
    "id": "demo",
    "title": "控制面板",
    "path": "demo/today/index.html",
    "status": "ready",
    "owner": "C",
    "note": "进入即今日操作界面；数据未接入时显示空状态。"
  },
  "tree": [
    {
      "id": "home",
      "idx": "00",
      "title": "总览",
      "path": "index.html",
      "status": "ready",
      "sections": [
        { "id": "top", "label": "论点" },
        { "id": "branches", "label": "七支入口" }
      ]
    },
    {
      "id": "background",
      "idx": "01",
      "title": "背景与动机",
      "path": "slot.html?b=background",
      "status": "soon",
      "owner": "D",
      "q": "为什么靶点是节律、为什么手段是光？",
      "outline": [
        "1.1 节律紊乱是独立于认知症状的干预靶点",
        "1.2 光为什么能当控制量：三条非视觉效应与可测剂量",
        "1.3 证据强度：小到中等，且不一致",
        "1.4 瓶颈定位：参数共变，唯时点有共识"
      ]
    },
    {
      "id": "problem",
      "idx": "02",
      "title": "核心问题",
      "path": "slot.html?b=problem",
      "status": "soon",
      "owner": "A",
      "q": "这么大的领域，你具体在解哪一个可证伪的问题？",
      "outline": [
        "2.1 三层递进：哪一层已由文献回答、哪一层要做",
        "2.2 三个可证伪命题 P1–P3",
        "2.3 三条工程壁垒",
        "2.4 项目边界"
      ]
    },
    {
      "id": "architecture",
      "idx": "03",
      "title": "系统方案",
      "path": "modules/architecture/index.html",
      "status": "ready",
      "owner": "A · B · C",
      "q": "四层怎么分工，一天的数据怎么变成一张处方？",
      "outline": [
        "3.1 设计依据：为什么把控制量选成“时点”",
        "3.2 系统组织：四层与两条数据流",
        "3.3 决策核心：PRC 与带约束反解",
        "3.4 待补：两道门 / 分型 / 状态机 / 夜间门控"
      ],
      "sections": [
        { "id": "design", "label": "设计依据" },
        { "id": "structure", "label": "四层组织" },
        { "id": "prc", "label": "PRC 与反解" },
        { "id": "open", "label": "待补四块" }
      ]
    },
    {
      "id": "innovation",
      "idx": "04",
      "title": "创新点",
      "path": "slot.html?b=innovation",
      "status": "soon",
      "owner": "A",
      "q": "和现在大家做的固定参数光疗，差在哪？",
      "outline": [
        "4.1 事件与伪迹的分离",
        "4.2 PRC 的工程反解",
        "4.3 不确定性驱动的渐进处方与失效安全"
      ]
    },
    {
      "id": "validation",
      "idx": "05",
      "title": "验证",
      "path": "slot.html?b=validation",
      "status": "soon",
      "owner": "B",
      "q": "怎么证明，又只敢声称到什么程度？",
      "outline": [
        "5.1 数据与四档条件 C0–C3",
        "5.2 受试者内参照与外推边界",
        "5.3 评价指标（七项）",
        "5.4 风险与预期成果"
      ]
    },
    {
      "id": "plan",
      "idx": "06",
      "title": "计划",
      "path": "modules/plan/index.html",
      "status": "ready",
      "owner": "A",
      "q": "十二月还剩四周，谁在什么时候交什么？",
      "outline": [
        "6.1 已完成 / 未完成",
        "6.2 十二月排期",
        "6.3 风险与依赖"
      ],
      "sections": [
        { "id": "status", "label": "完成情况" },
        { "id": "timeline", "label": "十二月排期" },
        { "id": "risks", "label": "风险与依赖" }
      ]
    },
    {
      "id": "appendix",
      "idx": "A",
      "title": "附录",
      "path": "slot.html?b=appendix",
      "status": "soon",
      "owner": "D",
      "q": "术语、设定值、参考文献——答辩问答的底稿。",
      "outline": [
        "A.1 术语表",
        "A.2 设定值总表与敏感性档位",
        "A.3 参考文献"
      ]
    }
  ]
};
