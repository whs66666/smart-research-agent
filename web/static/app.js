const $ = (id) => document.getElementById(id);

/** Anthropic/MiniMax 等可能返回 content 为块数组，marked 需要字符串 */
function contentToMarkdownString(v) {
  if (v == null || v === "") return "";
  if (typeof v === "string") return v;
  if (Array.isArray(v)) {
    return v
      .map((block) => {
        if (typeof block === "string") return block;
        if (block && typeof block === "object") {
          if (block.type === "text" && block.text != null) return String(block.text);
          if (block.type === "thinking" && block.thinking != null) return String(block.thinking);
          if (block.text != null) return String(block.text);
        }
        return "";
      })
      .filter(Boolean)
      .join("\n\n");
  }
  if (typeof v === "object") return JSON.stringify(v, null, 2);
  return String(v);
}

function renderMarkdown(el, text) {
  const s = contentToMarkdownString(text);
  if (!s) {
    el.innerHTML = "<p>（无内容）</p>";
    return;
  }
  const raw = marked.parse(s, { breaks: true });
  el.innerHTML = DOMPurify.sanitize(raw);
}

function show(el, on) {
  el.classList.toggle("hidden", !on);
}

let lastMarkdown = "";

async function pollJob(jobId) {
  const r = await fetch(`/api/research/status/${jobId}`);
  if (!r.ok) throw new Error("无法获取任务状态");
  return r.json();
}

$("research-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const topic = $("topic").value.trim();
  const provider = $("provider").value;
  const verbose = $("verbose").checked;

  show($("error-box"), false);
  show($("results"), false);
  show($("status-bar"), true);
  $("submit-btn").disabled = true;
  $("status-text").textContent = "已提交任务，正在检索与索引 PDF…";

  try {
    const start = await fetch("/api/research/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ topic, provider, verbose_tools: verbose }),
    });
    if (!start.ok) {
      const err = await start.json().catch(() => ({}));
      throw new Error(err.detail || `启动失败 (${start.status})`);
    }
    const { job_id: jobId } = await start.json();

    let data;
    for (;;) {
      await new Promise((res) => setTimeout(res, 1200));
      data = await pollJob(jobId);
      if (data.status !== "running") break;
    }

    show($("status-bar"), false);

    if (data.status === "error") {
      show($("error-box"), true);
      $("error-text").textContent = data.message || "未知错误";
      return;
    }

    $("indexed").textContent = data.indexed || "";
    renderMarkdown($("agent-md"), data.agent_summary);
    renderMarkdown($("report-md"), data.report);

    const debugEl = $("agent-debug");
    const debugTitleWrap = $("debug-title-wrap");
    const log = (data.tool_log || "").trim();
    if (verbose && log) {
      show(debugTitleWrap, true);
      show(debugEl, true);
      debugEl.textContent = log;
    } else {
      show(debugTitleWrap, false);
      show(debugEl, false);
    }

    lastMarkdown =
      "# 智能科研助手输出\n\n" +
      "## 阶段 1：Agent 执行摘要\n\n" +
      contentToMarkdownString(data.agent_summary) +
      "\n\n## 阶段 2：对比报告\n\n" +
      contentToMarkdownString(data.report);

    show($("results"), true);
  } catch (err) {
    show($("status-bar"), false);
    show($("error-box"), true);
    $("error-text").textContent = err.message || String(err);
  } finally {
    $("submit-btn").disabled = false;
  }
});

$("download-btn").addEventListener("click", () => {
  if (!lastMarkdown) return;
  const blob = new Blob([lastMarkdown], { type: "text/markdown;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "research_report.md";
  a.click();
  URL.revokeObjectURL(a.href);
});

// Layout toggle logic
const layoutToggleBtn = $("layout-toggle-btn");
const mainGrid = document.querySelector(".main-grid");
const layoutToggleText = $("layout-toggle-text");
const layoutIcon = document.querySelector(".layout-icon");

if (layoutToggleBtn && mainGrid) {
  layoutToggleBtn.addEventListener("click", () => {
    mainGrid.classList.toggle("layout-vertical");
    const isVertical = mainGrid.classList.contains("layout-vertical");
    layoutToggleText.textContent = isVertical ? "右置视图" : "下置视图";
    if (isVertical) {
      layoutIcon.innerHTML = '<rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect><line x1="12" y1="3" x2="12" y2="21"></line>';
    } else {
      layoutIcon.innerHTML = '<rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect><line x1="3" y1="12" x2="21" y2="12"></line>';
    }
  });
}

// Theme toggle logic
const themeToggleBtn = $("theme-toggle-btn");
const themeIcon = document.querySelector(".theme-icon");

function updateThemeIcon(theme) {
  if (theme === "dark") {
    // Moon icon
    themeIcon.innerHTML = '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"></path>';
  } else {
    // Sun icon
    themeIcon.innerHTML = '<circle cx="12" cy="12" r="5"></circle><line x1="12" y1="1" x2="12" y2="3"></line><line x1="12" y1="21" x2="12" y2="23"></line><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"></line><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"></line><line x1="1" y1="12" x2="3" y2="12"></line><line x1="21" y1="12" x2="23" y2="12"></line><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"></line><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"></line>';
  }
}

if (themeToggleBtn) {
  // Init icon based on current theme (set by inline script in head)
  const currentTheme = document.documentElement.getAttribute("data-theme") || "light";
  updateThemeIcon(currentTheme);

  themeToggleBtn.addEventListener("click", () => {
    let theme = document.documentElement.getAttribute("data-theme");
    if (theme === "dark") {
      theme = "light";
    } else {
      theme = "dark";
    }
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("app-theme", theme);
    updateThemeIcon(theme);
  });
}
