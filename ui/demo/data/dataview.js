/* 数据表：性别 × 指标（含总表）。数据集来自 dataset.js。 */
(function () {
  "use strict";

  var D = window.TODAY_DATASET;
  if (!D) return;

  var sexBtns = document.querySelectorAll("[data-sex]");
  var metBtns = document.querySelectorAll("[data-met]");
  var thead = document.getElementById("dvHead");
  var body = document.getElementById("dvBody");
  var empty = document.getElementById("dvEmpty");
  var caption = document.getElementById("dvCaption");
  var state = { sex: "F", metric: "总表" };
  var SEX_NAME = { F: "女", M: "男" };

  function metaOf(sex, metric) {
    for (var i = 0; i < D.sheets.length; i++) {
      var s = D.sheets[i];
      if (s.sex === sex && s.metric === metric) return s;
    }
    return null;
  }

  function esc(v) {
    return String(v == null ? "—" : v).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }

  function render() {
    var meta = metaOf(state.sex, state.metric);
    var rows = (D.rows || {})[state.sex + "|" + state.metric] || [];

    sexBtns.forEach(function (b) {
      b.classList.toggle("on", b.getAttribute("data-sex") === state.sex);
    });
    metBtns.forEach(function (b) {
      b.classList.toggle("on", b.getAttribute("data-met") === state.metric);
    });

    if (caption) {
      caption.textContent = meta
        ? SEX_NAME[state.sex] + " · " + state.metric + "　" + meta.rows + " 人" +
          (meta.unit !== "—" ? " · 单位 " + meta.unit : "") + " · 按年龄组降序"
        : "";
    }

    if (!D.imported || !rows.length) {
      if (thead) thead.innerHTML = "<tr><th>参与者</th><th>年龄组</th><th>有效夜数</th><th>值</th></tr>";
      if (body) body.innerHTML = "";
      if (empty) empty.hidden = false;
      return;
    }

    if (empty) empty.hidden = true;

    var cols = meta ? meta.columns : ["参与者", "年龄组", "有效夜数", "值"];
    if (thead) {
      thead.innerHTML = "<tr>" + cols.map(function (c) { return "<th>" + esc(c) + "</th>"; }).join("") + "</tr>";
    }

    var isWide = state.metric === "总表";
    var metrics = ["睡眠中点", "睡眠效率", "入睡后觉醒", "日间小睡", "活动振幅", "数据缺失"];
    if (body) {
      body.innerHTML = rows.map(function (r) {
        if (isWide) {
          return "<tr><td>" + esc(r.id) + "</td><td>" + esc(r.age) + "</td><td class='num'>" + r.nights +
            "</td>" + metrics.map(function (m) { return "<td class='num'>" + esc(r[m]) + "</td>"; }).join("") + "</tr>";
        }
        return "<tr><td>" + esc(r.id) + "</td><td>" + esc(r.age) + "</td><td class='num'>" + r.nights +
          "</td><td class='num'>" + esc(r.value) + "</td></tr>";
      }).join("");
    }
  }

  sexBtns.forEach(function (b) {
    b.addEventListener("click", function () { state.sex = b.getAttribute("data-sex"); render(); });
  });
  metBtns.forEach(function (b) {
    b.addEventListener("click", function () { state.metric = b.getAttribute("data-met"); render(); });
  });

  render();
})();
