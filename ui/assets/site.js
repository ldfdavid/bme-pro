/* ==========================================================================
   站内行为：左栏生成 / 抽屉 / 滚动进度 / 入场 / 锚点高亮 / 接口占位页填充
   数据来自 assets/site.config.js（window.SITE）
   ========================================================================== */

(function () {
  "use strict";

  var S = window.SITE;
  if (!S) return;

  var rail = document.getElementById("rail");
  var railBody = document.getElementById("railBody");
  var scrim = document.getElementById("scrim");
  var menuBtn = document.getElementById("menuBtn");
  var here = document.body.getAttribute("data-page") || "home";

  /* ------------------------------------------------------------ 接口占位页
     先处理 query，确定当前节点，再渲染左栏，避免高亮错位。 */
  var slot = document.getElementById("slot");
  var current = S.tree.filter(function (n) { return n.id === here; })[0];

  if (slot) {
    var key = new URLSearchParams(location.search).get("b") || "background";
    var node = S.tree.filter(function (n) { return n.id === key; })[0] || S.tree[1];
    current = node;
    document.title = node.title + " · 接口占位 · " + S.meta.title;
    document.body.setAttribute("data-page", node.id);
  }

  /* ------------------------------------------------------------ 左栏 */
  function renderRail() {
    if (!railBody) return;
    var ROOT = document.documentElement.getAttribute("data-root") || "";
    var html = "";

    S.tree.forEach(function (n, i) {
      // 交互演示：独立于七支，插在“总览”之后
      if (i === 1 && S.demo) {
        var dcur = here === "demo" ? ' aria-current="page"' : "";
        var dtag = S.demo.status === "ready" ? "" : '<span class="tag">待建</span>';
        html +=
          '<li class="rail-demo"><a href="' + ROOT + S.demo.path + '"' + dcur + ">" +
          '<span class="num">▷</span><span>' + S.demo.title + "</span>" + dtag + "</a></li>";
      }
      var cur = n.id === (current && current.id) ? ' aria-current="page"' : "";
      var tag = n.status === "ready" ? "" : '<span class="tag">待建</span>';
      html +=
        "<li><a href=\"" + ROOT + n.path + "\"" + cur + ">" +
        '<span class="num">' + n.idx + "</span><span>" + n.title + "</span>" + tag +
        "</a>";
      if (n.sections) {
        html += '<ul class="sub">';
        n.sections.forEach(function (s) {
          var href = n.id === (current && current.id)
            ? "#" + s.id
            : ROOT + n.path.replace(/\?.*$/, "") + "#" + s.id;
          html += '<li><a href="' + href + '" data-sec="' + s.id + '">' + s.label + "</a></li>";
        });
        html += "</ul>";
      }
      html += "</li>";
    });

    railBody.innerHTML = '<nav class="tree" aria-label="站点结构"><ul>' + html + "</ul></nav>";
  }

  /* ------------------------------------------------------------ 抽屉 */
  function openDrawer(open) {
    if (!rail) return;
    rail.classList.toggle("open", open);
    if (scrim) scrim.hidden = !open;
    if (menuBtn) menuBtn.setAttribute("aria-expanded", String(open));
    document.body.style.overflow = open ? "hidden" : "";
  }

  if (menuBtn) {
    menuBtn.addEventListener("click", function () {
      openDrawer(!rail.classList.contains("open"));
    });
  }
  if (scrim) scrim.addEventListener("click", function () { openDrawer(false); });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && rail && rail.classList.contains("open")) openDrawer(false);
  });
  if (rail) {
    rail.addEventListener("click", function (e) {
      if (e.target.closest("a") && window.matchMedia("(max-width: 1080px)").matches) openDrawer(false);
    });
  }

  /* ------------------------------------------------------------ 滚动进度 */
  var bar = document.querySelector(".progress i");
  function onScroll() {
    if (!bar) return;
    var h = document.documentElement.scrollHeight - window.innerHeight;
    var y = window.pageYOffset || document.documentElement.scrollTop;
    bar.style.width = (h > 0 ? Math.min(100, (y / h) * 100) : 0) + "%";
  }
  window.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("resize", onScroll);

  /* ------------------------------------------------------------ 入场 */
  var rvs = document.querySelectorAll(".rv");
  if ("IntersectionObserver" in window) {
    var io = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (en) {
          if (en.isIntersecting) {
            en.target.classList.add("in");
            io.unobserve(en.target);
          }
        });
      },
      { threshold: 0.1, rootMargin: "0px 0px -6% 0px" }
    );
    rvs.forEach(function (el) { io.observe(el); });
  } else {
    rvs.forEach(function (el) { el.classList.add("in"); });
  }
  // 安全网：入场动画只做装饰，任何情况下都不允许内容保持不可见
  setTimeout(function () {
    rvs.forEach(function (el) { el.classList.add("in"); });
  }, 1800);

  /* ------------------------------------------------------------ 页内锚点高亮 */
  var secs = document.querySelectorAll("section[id]");
  var links = document.querySelectorAll('.tree .sub a[data-sec]');
  if (secs.length && links.length && "IntersectionObserver" in window) {
    var so = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (en) {
          if (!en.isIntersecting) return;
          var id = en.target.id;
          links.forEach(function (a) {
            if (a.getAttribute("data-sec") === id) a.setAttribute("aria-current", "true");
            else a.removeAttribute("aria-current");
          });
        });
      },
      { rootMargin: "-42% 0px -52% 0px", threshold: 0 }
    );
    secs.forEach(function (s) { so.observe(s); });
  }

  renderRail();
  onScroll();

  /* ------------------------------------------------------------ 填充占位页 */
  if (slot && current && current.outline) {
    var put = function (sel, val) {
      var el = slot.querySelector(sel);
      if (el) el.textContent = val;
    };
    put("[data-idx]", current.idx);
    put("[data-title]", current.title);
    put("[data-q]", current.q);
    put("[data-owner]", "负责人 " + current.owner);
    put("[data-path]", "/modules/" + current.id + "/");

    var ol = slot.querySelector("[data-outline]");
    if (ol) {
      current.outline.forEach(function (line) {
        var li = document.createElement("li");
        li.textContent = line;
        ol.appendChild(li);
      });
    }
  }
})();
