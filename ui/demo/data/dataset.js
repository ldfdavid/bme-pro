/* 真实数据集不入库（AGENTS.md 铁律 3：RESILIENT 数据不进 git）。
   仓库内只保留空数据集；本地查看「全部数据」页时，
   用 tools/export_dataset.py 从 xlsx 重新导出后覆盖本文件即可。 */
window.TODAY_DATASET = {
  imported: false,
  source: "未入库",
  generated: "",
  participants: 0,
  sheets: [],
  rows: {}
};
