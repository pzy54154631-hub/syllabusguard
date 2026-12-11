/* SyllabusGuard · Smart Course Study Workbench
   Clean course materials vault (Syllabus / Textbook / Teacher Notes / PPT),
   homework & exam mistake memory, context-aware Socratic tutor, and smart study notes.
   Zero build, zero innerHTML with untrusted data, zero external network assets. */
"use strict";

(() => {
  if (typeof window === "undefined" || typeof document === "undefined") return;
  if (location.protocol === "file:") return;

  const PROVIDER_KEY = "syllabusguard.llm.session.v1";
  const UI_KEY = "syllabusguard.ui_language";
  const VIEW_KEY = "syllabusguard.view_mode";
  const ACTIVE_COURSE_KEY = "syllabusguard.active_course_id";

  const TEXT = {
    "zh-CN": {
      tagline: "课程资料库 · 作业考试错题记忆 · 苏格拉底助教 · 智能学习笔记",
      legacyToggle: "政策合规 / 评测工具",
      studyToggle: "返回：智能课程学习工作台",
      newCourse: "+ 新建课程",
      sampleCourse: "⚡ 载入示例课程",
      deleteCourse: "删除当前课",
      chooseCourse: "选择或新建一门课程…",
      materialsTitle: "课程资料库",
      materialsSub: "一次拖入多个文件、文件夹或 ZIP，自动拆分并分类入库",
      kindAuto: "✨ 智能自动分类",
      kindSyllabus: "课程大纲",
      kindTextbook: "教材章节",
      kindNotes: "老师 Note",
      kindSlides: "课件 PPT",
      kindHomework: "作业/实验",
      kindExam: "考试/真题",
      autoSplitLabel: "自动拆分大文档 / 作业合集（如 HW1-2 拆开、长教材按章拆分）",
      dropTitle: "拖入一大堆文件 / 文件夹 / ZIP（或点击多选）",
      dropHint: "支持 .pdf / .pptx / .md / .txt / .zip，自动拆分章节并识别大纲、教材、讲义、作业与考试",
      pasteToggle: "或直接粘贴讲义 / 大纲文字",
      pasteTitlePh: "资料标题（如：第3周老师讲义）",
      pasteBodyPh: "粘贴大纲、教材段落或老师笔记内容…",
      pasteAdd: "存入课程资料库",
      uploading: "正在解析、自动拆分与分类…",
      uploadedOk: "批量整理完成，对话和智能笔记现在会自动引用全部资料。",
      batchSummaryTitle: "✨ 智能拆分与分类结果",
      batchDismiss: "收起",
      matFilterAll: "全部",
      noMaterials: "还没有上传资料。一次拖入多份 PDF / PPT / 作业 / ZIP 即可自动拆分分类。",
      preview: "查看原文",
      del: "删除",
      mistakeBoxTitle: "作业 & 考试错题记忆",
      mistakeBoxSub: "AI 每次对话都会记住这里未攻克的错题",
      addMistakeQuick: "+ 记录作业/考试错题",
      openCount: "待攻克",
      masteredCount: "已掌握",
      noMistakesShort: "还没有错题记录，每次 HW 或考试后顺手记一条，AI 会自动帮你盯防。",
      tabChat: "苏格拉底对话",
      tabRecords: "作业与考试错题",
      tabNotes: "智能学习笔记",
      memMaterials: "份资料已入上下文",
      memMistakes: "条待复盘错题自动关联",
      memQuestions: "条历史提问已记忆",
      liveBadge: "在线模型",
      offlineBadge: "本地模式",
      chatWelcomeTitle: "开始针对这门课的苏格拉底式学习",
      chatWelcomeBody: "直接问任何概念、PPT 某一页、作业思路或考试错题。助教会结合你上传的资料和过往错题，一步步引导你自己想通，而不是干巴巴背答案。",
      chatPlaceholder: "输入你的问题（Enter 发送，Shift+Enter 换行）…",
      chatSend: "发送",
      chatSending: "思考中…",
      citedLabel: "引用资料",
      recalledLabel: "记住过往错题",
      logFromChat: "+ 记入错题本",
      quick1: "结合我上传的 PPT/讲义，用苏格拉底方式考考我最容易搞混的概念",
      quick2: "我之前作业/考试里的错题还是有点糊涂，能一步步引导我重新理清吗？",
      quick3: "帮我拆解一下当前这门课最核心的推导前提，先别直接给最终答案",
      focusClear: "取消定向错题",
      focusBanner: "正在针对错题专项复习：",
      recFormTitle: "记录一次作业 / 考试错题",
      recKind: "类型",
      recKindHw: "作业 (HW)",
      recKindExam: "考试 (Exam)",
      recKindQuiz: "小测 (Quiz)",
      recKindLab: "实验 (Lab)",
      recTitle: "名称（如 HW 3 / 期中考试）",
      recProblem: "题号（如 第3题）",
      recScore: "得分（可选，如 82/100）",
      recTopic: "涉及知识点（必填）",
      recMistake: "错了什么 / 卡在哪里（必填）",
      recCause: "错因归类（如 概念混淆 / 公式记错 / 边界漏看）",
      recFix: "订正思路 / 避坑提醒（可选）",
      recSubmit: "保存到错题档案",
      filterAll: "全部",
      filterOpen: "待攻克",
      filterReviewing: "复习中",
      filterMastered: "已掌握",
      statusOpen: "待攻克",
      statusReviewing: "复习中",
      statusMastered: "已掌握",
      reviewWithTutor: "苏格拉底复习这题",
      markNext: "切换掌握状态",
      weakTopicsLabel: "高频薄弱知识点：",
      notesHead: "自动汇总「课程资料 + 历史提问 + 作业/考试错题」生成个人复习总笔记",
      notesFocusPh: "可选复习主题（如：期中总复习 / 贝叶斯与正则化，留空则全课汇总）",
      notesGen: "✨ 一键生成智能学习笔记",
      notesGenerating: "正在整合资料、错题与历史提问生成笔记…",
      notesEdit: "编辑 Markdown",
      notesPreview: "预览效果",
      notesSave: "保存修改",
      notesCopy: "复制",
      notesDownload: "下载 .md",
      notesCopied: "已复制 Markdown 笔记",
      notesSaved: "笔记修改已保存",
      notesEmptyTitle: "一键把资料、提问和错题变成你的专属复习笔记",
      notesEmptyBody: "点击上方按钮，AI 会综合你上传的所有大纲/教材/老师 Note/PPT、你历次问过的问题、以及作业与考试错题，生成结构化复习笔记和考前自测追问。",
      emptyCourseTitle: "先建一门课，或一键载入示例课程体验",
      emptyCourseBody: "把你的课程大纲、教材 PDF、老师 Note 或 PPT 丢进来，再随手记下作业与考试的错题——苏格拉底助教就能记住你的上下文，随时帮你理清思路并自动整理智能学习笔记。",
      modalNewTitle: "新建课程学习空间",
      modalCourseName: "课程名称（如：概率与统计建模 / 操作系统）",
      modalCourseCode: "课程编号（可选，如：STAT 3570 / CS 162）",
      modalSyllabusOpt: "课程大纲摘要（可选，建完后也可直接拖入 PDF/PPT）",
      modalCreate: "创建课程",
      modalCancel: "取消",
      confirmDeleteCourse: "确定删除这门课以及它的所有资料、错题和笔记吗？",
    },
    "en-US": {
      tagline: "Course Materials · Homework & Exam Mistake Memory · Socratic Tutor · Smart Notes",
      legacyToggle: "Policy / Eval View",
      studyToggle: "Back to Study Workbench",
      newCourse: "+ New Course",
      sampleCourse: "⚡ Load Sample Course",
      deleteCourse: "Delete Course",
      chooseCourse: "Choose or create a course…",
      materialsTitle: "Course Materials",
      materialsSub: "Drop multiple files, a folder, or a .zip — auto-split & auto-classified",
      kindAuto: "✨ Auto-Classify",
      kindSyllabus: "Syllabus",
      kindTextbook: "Textbook",
      kindNotes: "Teacher Notes",
      kindSlides: "Slides (PPT)",
      kindHomework: "Homework / Lab",
      kindExam: "Exam / Quiz",
      autoSplitLabel: "Auto-split multi-chapter docs & combined HW packs (e.g., HW1–2)",
      dropTitle: "Drop multiple files / folder / .zip (or click to pick)",
      dropHint: "Supports .pdf / .pptx / .md / .txt / .zip — auto-splits & sorts into Syllabus, Textbook, Notes, PPT, HW & Exams",
      pasteToggle: "Or paste lecture notes / syllabus text",
      pasteTitlePh: "Material title (e.g., Week 3 Lecture Notes)",
      pasteBodyPh: "Paste syllabus, textbook excerpt, or teacher notes…",
      pasteAdd: "Add to Materials",
      uploading: "Parsing, auto-splitting & classifying…",
      uploadedOk: "Batch import complete. Chat & smart notes now cite everything.",
      batchSummaryTitle: "✨ Auto-Split & Classification Summary",
      batchDismiss: "Hide",
      matFilterAll: "All",
      noMaterials: "No materials yet. Drop a pile of PDFs, PPTs, homeworks, or a .zip to auto-organize.",
      preview: "View text",
      del: "Delete",
      mistakeBoxTitle: "Homework & Exam Mistakes",
      mistakeBoxSub: "Your tutor remembers open mistakes across every turn",
      addMistakeQuick: "+ Log HW / Exam Mistake",
      openCount: "Open",
      masteredCount: "Mastered",
      noMistakesShort: "No mistakes logged yet. Record HW or exam misses so the tutor watches out for them.",
      tabChat: "Socratic Tutor",
      tabRecords: "HW & Exam Log",
      tabNotes: "Smart Study Notes",
      memMaterials: "materials indexed",
      memMistakes: "open mistakes remembered",
      memQuestions: "past questions tracked",
      liveBadge: "Live LLM",
      offlineBadge: "Local Mode",
      chatWelcomeTitle: "Ask anything about your course",
      chatWelcomeBody: "Ask about a textbook concept, a specific slide, a homework step, or an exam mistake. The tutor grounds hints in your uploaded files and remembers past mistakes without dumping answers.",
      chatPlaceholder: "Ask your Socratic tutor (Enter to send, Shift+Enter for newline)…",
      chatSend: "Send",
      chatSending: "Thinking…",
      citedLabel: "Sources",
      recalledLabel: "Recalled Mistakes",
      logFromChat: "+ Log as Mistake",
      quick1: "Quiz me Socratically on the trickiest concept in my uploaded slides/notes",
      quick2: "Walk me step by step through my open homework/exam mistakes",
      quick3: "Help me unpack the core assumptions here without giving away the final answer",
      focusClear: "Clear focus",
      focusBanner: "Focused mistake review: ",
      recFormTitle: "Log a Homework or Exam Mistake",
      recKind: "Type",
      recKindHw: "Homework",
      recKindExam: "Exam",
      recKindQuiz: "Quiz",
      recKindLab: "Lab",
      recTitle: "Assessment (e.g., HW 3 / Midterm 1)",
      recProblem: "Problem (e.g., Q3)",
      recScore: "Score (optional, e.g., 82/100)",
      recTopic: "Topic / Concept (required)",
      recMistake: "What went wrong? (required)",
      recCause: "Root cause (e.g., Concept mix-up / Order error)",
      recFix: "Correction / takeaway (optional)",
      recSubmit: "Save Record",
      filterAll: "All",
      filterOpen: "Open",
      filterReviewing: "Reviewing",
      filterMastered: "Mastered",
      statusOpen: "Open",
      statusReviewing: "Reviewing",
      statusMastered: "Mastered",
      reviewWithTutor: "Socratic Review",
      markNext: "Cycle Status",
      weakTopicsLabel: "Recurring weak topics: ",
      notesHead: "Synthesize uploaded materials + all past questions + HW/exam mistakes into one smart study guide",
      notesFocusPh: "Optional focus (e.g., Midterm Review / Chapter 3; blank for full course)",
      notesGen: "✨ Generate Smart Study Notes",
      notesGenerating: "Synthesizing materials, mistakes, and past questions…",
      notesEdit: "Edit Markdown",
      notesPreview: "Preview",
      notesSave: "Save Changes",
      notesCopy: "Copy",
      notesDownload: "Download .md",
      notesCopied: "Copied Markdown note",
      notesSaved: "Saved note changes",
      notesEmptyTitle: "Turn your slides, questions & mistakes into a tailored study guide",
      notesEmptyBody: "Click Generate above to synthesize all uploaded syllabus/textbook/teacher notes/PPTs, every question you asked, and your HW/exam mistake patterns into one clean Markdown guide.",
      emptyCourseTitle: "Create a course or load the sample course to try immediately",
      emptyCourseBody: "Upload your syllabus, textbook PDF, teacher notes, or PPT slides, log homework & exam mistakes as you go, and let the Socratic tutor remember everything and write smart study notes.",
      modalNewTitle: "New Course Workspace",
      modalCourseName: "Course name (e.g., Probability & Statistical Modeling)",
      modalCourseCode: "Course code (optional, e.g., STAT 3570)",
      modalSyllabusOpt: "Syllabus summary (optional — you can upload PDF/PPT after)",
      modalCreate: "Create Course",
      modalCancel: "Cancel",
      confirmDeleteCourse: "Delete this course along with all uploaded materials, mistakes, and notes?",
    },
  };

  const state = {
    lang: "zh-CN",
    viewMode: "study", // "study" | "legacy"
    courses: [],
    activeId: null,
    snapshot: null,
    activeTab: "chat", // "chat" | "records" | "notes"
    uploadKind: "auto", // "auto" or specific MaterialKind
    autoSplit: true,
    materialFilter: "all",
    lastBatchReport: null,
    recordFilter: "all",
    focusRecord: null,
    activeNoteId: null,
    editingNote: false,
    serverModel: null,
    busyChat: false,
    busyNote: false,
    busyUpload: false,
  };

  try {
    const storedLang = localStorage.getItem(UI_KEY);
    if (storedLang === "en-US" || storedLang === "zh-CN") {
      state.lang = storedLang;
    } else if (navigator.language && !navigator.language.toLowerCase().startsWith("zh")) {
      state.lang = "en-US";
    }
    const storedView = localStorage.getItem(VIEW_KEY);
    if (storedView === "legacy" || storedView === "study") state.viewMode = storedView;
    const storedCourse = localStorage.getItem(ACTIVE_COURSE_KEY);
    if (storedCourse) state.activeId = storedCourse;
  } catch { /* ignore storage restrictions */ }

  const T = (key) => (TEXT[state.lang] || TEXT["zh-CN"])[key] || key;

  function el(tag, attrs = {}, ...children) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === undefined || v === null || v === false) continue;
      if (k === "class") node.className = v;
      else if (k === "text") node.textContent = v;
      else if (k.startsWith("on") && typeof v === "function") node.addEventListener(k.slice(2), v);
      else if (v === true) node.setAttribute(k, "");
      else node.setAttribute(k, String(v));
    }
    for (const child of children.flat()) {
      if (child === undefined || child === null || child === false) continue;
      node.append(typeof child === "string" ? document.createTextNode(child) : child);
    }
    return node;
  }

  function llmHeaders() {
    try {
      const saved = JSON.parse(sessionStorage.getItem(PROVIDER_KEY) || "null");
      if (saved && saved.preset === "offline") return { "X-LLM-Mode": "offline" };
      if (saved && saved.url && saved.model) {
        return {
          "X-LLM-Base-URL": saved.url,
          "X-LLM-Model": saved.model,
          "X-LLM-API-Key": saved.key || "",
        };
      }
    } catch { /* ignore */ }
    return {};
  }

  function activeModelLabel() {
    try {
      const saved = JSON.parse(sessionStorage.getItem(PROVIDER_KEY) || "null");
      if (saved && saved.preset === "offline") return null;
      if (saved && saved.model) return saved.model;
    } catch { /* ignore */ }
    return state.serverModel;
  }

  async function api(path, options = {}) {
    const headers = {
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...llmHeaders(),
      ...(options.headers || {}),
    };
    const resp = await fetch(path, {
      method: options.method || (options.body ? "POST" : "GET"),
      headers,
      body: options.body ? JSON.stringify(options.body) : undefined,
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      const detail = typeof data.detail === "string" ? data.detail : `HTTP ${resp.status}`;
      throw new Error(detail);
    }
    return data;
  }

  function prettifyLatex(expr) {
    return String(expr || "")
      .replace(/\\text\{([^}]*)\}/g, "$1")
      .replace(/\\mathrm\{([^}]*)\}/g, "$1")
      .replace(/\\mathbf\{([^}]*)\}/g, "$1")
      .replace(/\\mathbb\{R\}/g, "ℝ").replace(/\\mathbb\{N\}/g, "ℕ").replace(/\\mathbb\{Z\}/g, "ℤ")
      .replace(/\\frac\{([^}]*)\}\{([^}]*)\}/g, "($1)/($2)")
      .replace(/\\nabla\^2/g, "∇²").replace(/\\nabla/g, "∇")
      .replace(/\\partial\^2/g, "∂²").replace(/\\partial/g, "∂")
      .replace(/\\langle/g, "⟨").replace(/\\rangle/g, "⟩")
      .replace(/\\succeq/g, "⪰").replace(/\\preceq/g, "⪯")
      .replace(/\\leq\b/g, "≤").replace(/\\geq\b/g, "≥").replace(/\\le\b/g, "≤").replace(/\\ge\b/g, "≥")
      .replace(/\\neq\b/g, "≠").replace(/\\approx\b/g, "≈").replace(/\\propto\b/g, "∝")
      .replace(/\\mapsto\b/g, "↦").replace(/\\iff\b/g, "⇔").replace(/\\implies\b/g, "⇒").replace(/\\to\b/g, "→")
      .replace(/\\forall\b/g, "∀").replace(/\\exists\b/g, "∃").replace(/\\in\b/g, "∈")
      .replace(/\\theta\b/g, "θ").replace(/\\lambda\b/g, "λ").replace(/\\alpha\b/g, "α")
      .replace(/\\beta\b/g, "β").replace(/\\sigma\b/g, "σ").replace(/\\mu\b/g, "μ")
      .replace(/\\pi\b/g, "π").replace(/\\Sigma\b/g, "Σ").replace(/\\sum\b/g, "Σ")
      .replace(/\\mid\b/g, " | ").replace(/\\cdot\b/g, "·").replace(/\\times\b/g, "×")
      .replace(/\\infty\b/g, "∞").replace(/\\\|/g, "‖").replace(/\\left|\\right/g, "")
      .replace(/\^2\b/g, "²").replace(/\s+/g, " ").trim();
  }

  function renderInline(text) {
    const frag = document.createDocumentFragment();
    const pattern = /(\*\*[^*]+\*\*|`[^`]+`|\$\$[^$]+\$\$|\$[^$\n]+\$)/g;
    let last = 0;
    let m;
    while ((m = pattern.exec(text)) !== null) {
      if (m.index > last) frag.append(document.createTextNode(text.slice(last, m.index)));
      const tok = m[0];
      if (tok.startsWith("**")) frag.append(el("strong", { text: tok.slice(2, -2) }));
      else if (tok.startsWith("`")) frag.append(el("code", { text: tok.slice(1, -1) }));
      else if (tok.startsWith("$$")) frag.append(el("code", { text: prettifyLatex(tok.slice(2, -2)) }));
      else if (tok.startsWith("$")) frag.append(el("code", { text: prettifyLatex(tok.slice(1, -1)) }));
      last = pattern.lastIndex;
    }
    if (last < text.length) frag.append(document.createTextNode(text.slice(last)));
    return frag;
  }

  function renderMarkdown(md) {
    const wrap = el("div", { class: "sw-md" });
    const lines = String(md || "").replace(/\r\n/g, "\n").split("\n");
    let ul = null;
    let ol = null;
    const flushLists = () => {
      if (ul) { wrap.append(ul); ul = null; }
      if (ol) { wrap.append(ol); ol = null; }
    };
    for (const rawLine of lines) {
      const line = rawLine.trimEnd();
      const trimmed = line.trim();
      if (!trimmed) { flushLists(); continue; }
      if (trimmed.startsWith("### ")) {
        flushLists();
        wrap.append(el("h3", {}, renderInline(trimmed.slice(4))));
      } else if (trimmed.startsWith("## ")) {
        flushLists();
        wrap.append(el("h2", {}, renderInline(trimmed.slice(3))));
      } else if (trimmed.startsWith("# ")) {
        flushLists();
        wrap.append(el("h1", {}, renderInline(trimmed.slice(2))));
      } else if (trimmed.startsWith("> ")) {
        flushLists();
        wrap.append(el("blockquote", {}, renderInline(trimmed.slice(2))));
      } else if (/^[-*•]\s+/.test(trimmed)) {
        if (ol) { wrap.append(ol); ol = null; }
        if (!ul) ul = el("ul");
        ul.append(el("li", {}, renderInline(trimmed.replace(/^[-*•]\s+/, ""))));
      } else if (/^\d+\.\s+/.test(trimmed)) {
        if (ul) { wrap.append(ul); ul = null; }
        if (!ol) ol = el("ol");
        ol.append(el("li", {}, renderInline(trimmed.replace(/^\d+\.\s+/, ""))));
      } else {
        flushLists();
        wrap.append(el("p", {}, renderInline(trimmed)));
      }
    }
    flushLists();
    return wrap;
  }

  function arrayBufferToBase64(buffer) {
    const bytes = new Uint8Array(buffer);
    let binary = "";
    const step = 0x8000;
    for (let i = 0; i < bytes.length; i += step) {
      binary += String.fromCharCode.apply(null, bytes.subarray(i, i + step));
    }
    return btoa(binary);
  }

  function kindLabel(kind) {
    const map = {
      syllabus: T("kindSyllabus"),
      textbook: T("kindTextbook"),
      teacher_notes: T("kindNotes"),
      slides: T("kindSlides"),
      homework: T("kindHomework"),
      exam: T("kindExam"),
    };
    return map[kind] || kind;
  }

  function recordKindLabel(kind) {
    const map = {
      homework: T("recKindHw"),
      exam: T("recKindExam"),
      quiz: T("recKindQuiz"),
      lab: T("recKindLab"),
    };
    return map[kind] || kind;
  }

  function statusLabel(status) {
    if (status === "mastered") return T("statusMastered");
    if (status === "reviewing") return T("statusReviewing");
    return T("statusOpen");
  }

  function nextStatus(status) {
    if (status === "open") return "reviewing";
    if (status === "reviewing") return "mastered";
    return "open";
  }

  const modebarMount = document.getElementById("sw-modebar");
  const workbenchMount = document.getElementById("study-workbench");
  if (!modebarMount || !workbenchMount) return;

  const legacyLayout = document.querySelector("main.layout");
  const legacySupportBar = document.querySelector(".support-bar");
  const legacyFooter = document.querySelector(".site-footer");
  const taglineEl = document.querySelector(".tagline");
  const originalTagline = taglineEl ? taglineEl.textContent : "";

  function applyViewMode() {
    const studyOn = state.viewMode === "study";
    workbenchMount.hidden = !studyOn;
    if (legacyLayout) legacyLayout.hidden = studyOn;
    if (legacySupportBar) legacySupportBar.hidden = studyOn;
    if (legacyFooter) legacyFooter.hidden = studyOn;
    if (taglineEl) {
      taglineEl.textContent = studyOn ? T("tagline") : originalTagline;
    }
    try { localStorage.setItem(VIEW_KEY, state.viewMode); } catch { /* ignore */ }
  }

  function renderModeBar() {
    const studyOn = state.viewMode === "study";
    const leftControls = el("div", { class: "sw-course-controls" });
    if (studyOn) {
      const sel = el("select", {
        class: "sw-course-select",
        id: "sw-course-select",
        "aria-label": T("chooseCourse"),
        onchange: async (e) => {
          const val = e.target.value;
          if (!val) return;
          await selectCourse(val);
        },
      });
      if (!state.courses.length) {
        sel.append(el("option", { value: "", text: T("chooseCourse") }));
      } else {
        for (const c of state.courses) {
          const badge = ` (${c.materials_count || 0} 资料 · ${c.mistakes_open_count || 0} 错题)`;
          sel.append(el("option", {
            value: c.workspace_id,
            text: c.title + (state.lang === "zh-CN" ? badge : ` (${c.materials_count || 0} docs · ${c.mistakes_open_count || 0} open)`),
            selected: c.workspace_id === state.activeId,
          }));
        }
      }
      leftControls.append(
        sel,
        el("button", { class: "sw-btn primary", type: "button", id: "sw-new-course-btn", text: T("newCourse"), onclick: openNewCourseDialog }),
        el("button", { class: "sw-btn", type: "button", id: "sw-sample-course-btn", text: T("sampleCourse"), onclick: handleSeedSample }),
      );
      if (state.activeId) {
        leftControls.append(el("button", {
          class: "sw-btn danger",
          type: "button",
          text: T("deleteCourse"),
          onclick: handleDeleteCourse,
        }));
      }
    }

    const toggleBtn = el("button", {
      class: studyOn ? "sw-btn ghost small" : "sw-btn primary small",
      type: "button",
      id: "sw-view-toggle",
      text: studyOn ? T("legacyToggle") : T("studyToggle"),
      onclick: () => {
        state.viewMode = studyOn ? "legacy" : "study";
        applyViewMode();
        renderAll();
      },
    });

    modebarMount.replaceChildren(leftControls, toggleBtn);
  }

  let newCourseDialog = null;
  function openNewCourseDialog() {
    if (newCourseDialog) newCourseDialog.remove();
    const titleInput = el("input", { class: "sw-input", type: "text", id: "sw-new-title", placeholder: T("modalCourseName"), required: true });
    const codeInput = el("input", { class: "sw-input", type: "text", id: "sw-new-code", placeholder: T("modalCourseCode") });
    const sylInput = el("textarea", { class: "sw-textarea", id: "sw-new-syl", rows: "4", placeholder: T("modalSyllabusOpt") });
    const errLine = el("p", { class: "sw-status err" });

    const form = el("form", {
      class: "sw-dialog-form",
      onsubmit: async (e) => {
        e.preventDefault();
        const title = titleInput.value.trim();
        if (!title) return;
        errLine.textContent = "";
        try {
          const snap = await api("/api/study/courses", {
            body: {
              title,
              course_id: codeInput.value.trim() || undefined,
              syllabus_text: sylInput.value.trim(),
              ui_language: state.lang,
            },
          });
          newCourseDialog.close();
          await refreshCourses(snap.course.workspace_id, snap);
        } catch (err) {
          errLine.textContent = err.message;
        }
      },
    },
      el("div", { class: "sw-field" }, el("label", { text: T("modalCourseName") }), titleInput),
      el("div", { class: "sw-field" }, el("label", { text: T("modalCourseCode") }), codeInput),
      el("div", { class: "sw-field" }, el("label", { text: T("modalSyllabusOpt") }), sylInput),
      errLine,
      el("div", { style: "display:flex;justify-content:flex-end;gap:0.5rem;" },
        el("button", { class: "sw-btn", type: "button", text: T("modalCancel"), onclick: () => newCourseDialog.close() }),
        el("button", { class: "sw-btn primary", type: "submit", text: T("modalCreate") }),
      ),
    );

    newCourseDialog = el("dialog", { class: "modal" },
      el("div", { class: "modal-head" }, el("h2", { text: T("modalNewTitle") })),
      form,
    );
    document.body.append(newCourseDialog);
    newCourseDialog.showModal();
    titleInput.focus();
  }

  async function openMaterialPreview(materialId) {
    try {
      const data = await api(`/api/study/courses/${state.activeId}/materials/${materialId}`);
      const mat = data.material;
      const dlg = el("dialog", { class: "modal" },
        el("div", { class: "modal-head" },
          el("h2", { text: `${mat.title} (${kindLabel(mat.kind)})` }),
          el("button", { class: "sw-btn small", type: "button", text: "✕", onclick: () => { dlg.close(); dlg.remove(); } }),
        ),
        el("pre", {
          style: "max-height:60vh;overflow:auto;white-space:pre-wrap;font-size:0.84rem;background:var(--surface-sunken);padding:0.85rem;border-radius:8px;border:1px solid var(--rule);",
          text: mat.content_text || "",
        }),
      );
      document.body.append(dlg);
      dlg.showModal();
    } catch (err) {
      alert(err.message);
    }
  }

  async function handleSeedSample() {
    try {
      const snap = await api(`/api/study/courses/sample?ui_language=${encodeURIComponent(state.lang)}`, { method: "POST" });
      await refreshCourses(snap.course.workspace_id, snap);
    } catch (err) {
      alert(err.message);
    }
  }

  async function handleDeleteCourse() {
    if (!state.activeId) return;
    if (!confirm(T("confirmDeleteCourse"))) return;
    try {
      await api(`/api/study/courses/${state.activeId}`, { method: "DELETE" });
      state.activeId = null;
      state.snapshot = null;
      state.focusRecord = null;
      state.activeNoteId = null;
      await refreshCourses();
    } catch (err) {
      alert(err.message);
    }
  }

  async function refreshCourses(selectId = null, preloadedSnap = null) {
    const data = await api("/api/study/courses");
    state.courses = data.courses || [];
    const target = selectId || state.activeId || (state.courses[0] && state.courses[0].workspace_id) || null;
    if (target && state.courses.some(c => c.workspace_id === target)) {
      state.activeId = target;
      try { localStorage.setItem(ACTIVE_COURSE_KEY, target); } catch { /* ignore */ }
      if (preloadedSnap && preloadedSnap.course.workspace_id === target) {
        state.snapshot = preloadedSnap;
      } else {
        state.snapshot = await api(`/api/study/courses/${target}`);
      }
      syncActiveNote();
    } else if (state.courses.length) {
      await selectCourse(state.courses[0].workspace_id);
      return;
    } else {
      state.activeId = null;
      state.snapshot = null;
    }
    renderAll();
  }

  async function selectCourse(workspaceId) {
    state.activeId = workspaceId;
    state.focusRecord = null;
    state.editingNote = false;
    state.lastBatchReport = null;
    state.materialFilter = "all";
    try { localStorage.setItem(ACTIVE_COURSE_KEY, workspaceId); } catch { /* ignore */ }
    state.snapshot = await api(`/api/study/courses/${workspaceId}`);
    syncActiveNote();
    renderAll();
  }

  function syncActiveNote() {
    const notes = (state.snapshot && state.snapshot.notes) || [];
    if (!notes.length) {
      state.activeNoteId = null;
    } else if (!notes.some(n => n.note_id === state.activeNoteId)) {
      state.activeNoteId = notes[0].note_id;
    }
  }

  async function collectDroppedFiles(dataTransfer) {
    const collected = [];
    const items = dataTransfer && dataTransfer.items ? Array.from(dataTransfer.items) : [];
    const hasEntries = items.some(it => typeof it.webkitGetAsEntry === "function");
    if (hasEntries) {
      async function walk(entry) {
        if (!entry) return;
        if (entry.isFile) {
          await new Promise((resolve) => {
            entry.file(f => { collected.push(f); resolve(); }, () => resolve());
          });
        } else if (entry.isDirectory) {
          const reader = entry.createReader();
          let batch = [];
          do {
            batch = await new Promise((resolve) => reader.readEntries(resolve, () => resolve([])));
            for (const child of batch) await walk(child);
          } while (batch.length > 0);
        }
      }
      for (const item of items) {
        const entry = item.webkitGetAsEntry && item.webkitGetAsEntry();
        if (entry) await walk(entry);
      }
    }
    if (!collected.length && dataTransfer && dataTransfer.files) {
      return Array.from(dataTransfer.files);
    }
    return collected;
  }

  function buildSidebar() {
    const snap = state.snapshot;
    const aside = el("aside");

    // 1. Course Materials Card
    const uploadStatus = el("p", { class: "sw-status", id: "sw-upload-status" });
    const fileInput = el("input", {
      type: "file",
      id: "sw-file-input",
      multiple: true,
      accept: ".pdf,.pptx,.md,.markdown,.txt,.zip",
      style: "display:none",
      onchange: async (e) => {
        const files = e.target.files ? Array.from(e.target.files) : [];
        if (files.length) await uploadFilesBatch(files, uploadStatus);
        fileInput.value = "";
      },
    });

    const kindPills = el("div", { class: "sw-kind-pills" });
    for (const [k, labelKey] of [
      ["auto", "kindAuto"],
      ["syllabus", "kindSyllabus"],
      ["textbook", "kindTextbook"],
      ["teacher_notes", "kindNotes"],
      ["slides", "kindSlides"],
      ["homework", "kindHomework"],
      ["exam", "kindExam"],
    ]) {
      kindPills.append(el("button", {
        type: "button",
        class: "sw-pill" + (state.uploadKind === k ? " active" : ""),
        text: T(labelKey),
        onclick: () => { state.uploadKind = k; renderWorkbench(); },
      }));
    }

    const splitCheckbox = el("input", {
      type: "checkbox",
      id: "sw-auto-split",
      checked: state.autoSplit,
      onchange: (e) => { state.autoSplit = Boolean(e.target.checked); },
    });
    const splitToggle = el("label", { class: "sw-split-toggle" }, splitCheckbox, el("span", { text: T("autoSplitLabel") }));

    const dropzone = el("div", {
      class: "sw-dropzone",
      id: "sw-dropzone",
      onclick: () => fileInput.click(),
      ondragover: (e) => { e.preventDefault(); dropzone.classList.add("dragging"); },
      ondragleave: () => dropzone.classList.remove("dragging"),
      ondrop: async (e) => {
        e.preventDefault();
        dropzone.classList.remove("dragging");
        const files = await collectDroppedFiles(e.dataTransfer);
        if (files.length) await uploadFilesBatch(files, uploadStatus);
      },
    },
      el("strong", { text: "📦 " + T("dropTitle") }),
      el("span", { text: T("dropHint") }),
    );

    // Optional recent batch import breakdown card
    let batchCard = null;
    if (state.lastBatchReport) {
      const rep = state.lastBatchReport;
      const summaryChips = el("div", { style: "display:flex;flex-wrap:wrap;gap:0.28rem;" });
      for (const [k, cnt] of Object.entries(rep.by_kind || {})) {
        summaryChips.append(el("span", { class: `sw-tag ${k}`, text: `${kindLabel(k)} ×${cnt}` }));
      }
      const ul = el("ul", { class: "sw-batch-items" });
      for (const item of (rep.imported || []).slice(0, 12)) {
        const splitTag = item.was_split ? "✂️ " : "";
        ul.append(el("li", {
          text: `${splitTag}${item.title} → [${kindLabel(item.kind)}] (${item.reason})`,
        }));
      }
      for (const sk of (rep.skipped || []).slice(0, 4)) {
        ul.append(el("li", { style: "color:var(--critical);", text: `跳过 ${sk.filename}: ${sk.reason}` }));
      }
      const headline = state.lang === "zh-CN"
        ? `${T("batchSummaryTitle")}：${rep.source_file_count} 个文件 → 整理入库 ${rep.created_count} 份`
        : `${T("batchSummaryTitle")}: ${rep.source_file_count} files → ${rep.created_count} organized items`;
      batchCard = el("div", { class: "sw-batch-report", id: "sw-batch-report" },
        el("div", { class: "sw-batch-report-head" },
          el("span", { text: headline }),
          el("button", {
            class: "sw-btn small ghost",
            type: "button",
            text: T("batchDismiss"),
            onclick: () => { state.lastBatchReport = null; renderWorkbench(); },
          }),
        ),
        summaryChips,
        ul,
      );
    }

    const pasteTitle = el("input", { class: "sw-input", type: "text", placeholder: T("pasteTitlePh") });
    const pasteBody = el("textarea", { class: "sw-textarea", rows: "4", placeholder: T("pasteBodyPh") });
    const pasteDetails = el("details", { style: "margin-top:0.55rem;" },
      el("summary", { style: "cursor:pointer;font-size:0.82rem;color:var(--accent);font-weight:600;", text: T("pasteToggle") }),
      el("div", { class: "sw-paste-box" },
        pasteTitle,
        pasteBody,
        el("button", {
          class: "sw-btn small primary",
          type: "button",
          text: T("pasteAdd"),
          onclick: async () => {
            const txt = pasteBody.value.trim();
            if (!txt) return;
            uploadStatus.className = "sw-status";
            uploadStatus.textContent = T("uploading");
            try {
              const kind = state.uploadKind === "auto" ? "teacher_notes" : state.uploadKind;
              const res = await api(`/api/study/courses/${state.activeId}/materials`, {
                body: { kind, title: pasteTitle.value.trim() || undefined, text: txt },
              });
              state.snapshot = res.snapshot;
              await refreshCourses(state.activeId, res.snapshot);
            } catch (err) {
              uploadStatus.className = "sw-status err";
              uploadStatus.textContent = err.message;
            }
          },
        }),
      ),
    );

    // Category filter bar for organized materials
    const kindCounts = {};
    for (const m of snap.materials) {
      kindCounts[m.kind] = (kindCounts[m.kind] || 0) + 1;
    }
    const filterBar = snap.materials.length ? el("div", { class: "sw-mat-filter", id: "sw-mat-filter" }) : null;
    if (filterBar) {
      filterBar.append(el("button", {
        type: "button",
        class: "sw-pill" + (state.materialFilter === "all" ? " active" : ""),
        text: `${T("matFilterAll")} (${snap.materials.length})`,
        onclick: () => { state.materialFilter = "all"; renderWorkbench(); },
      }));
      for (const k of ["syllabus", "textbook", "teacher_notes", "slides", "homework", "exam"]) {
        if (!kindCounts[k]) continue;
        filterBar.append(el("button", {
          type: "button",
          class: "sw-pill" + (state.materialFilter === k ? " active" : ""),
          text: `${kindLabel(k)} (${kindCounts[k]})`,
          onclick: () => { state.materialFilter = k; renderWorkbench(); },
        }));
      }
    }

    const matList = el("ul", { class: "sw-mat-list", id: "sw-mat-list" });
    const visibleMats = snap.materials.filter(m => state.materialFilter === "all" || m.kind === state.materialFilter);
    if (!visibleMats.length) {
      matList.append(el("li", { class: "sw-card-sub", style: "padding:0.4rem 0;", text: T("noMaterials") }));
    } else {
      for (const m of visibleMats) {
        const topicsRow = el("div", { class: "sw-topics" });
        for (const tp of (m.topics || []).slice(0, 3)) {
          topicsRow.append(el("span", { class: "sw-tag muted", text: tp }));
        }
        const kindSel = el("select", {
          class: "sw-inline-kind",
          "aria-label": "Material category",
          onchange: async (e) => {
            const nextKind = e.target.value;
            try {
              const res = await api(`/api/study/courses/${state.activeId}/materials/${m.material_id}`, {
                method: "PATCH",
                body: { kind: nextKind },
              });
              await refreshCourses(state.activeId, res.snapshot);
            } catch (err) {
              alert(err.message);
            }
          },
        });
        for (const k of ["syllabus", "textbook", "teacher_notes", "slides", "homework", "exam"]) {
          kindSel.append(el("option", { value: k, text: kindLabel(k), selected: m.kind === k }));
        }

        matList.append(el("li", { class: "sw-mat-item" },
          el("div", { class: "sw-mat-top" },
            el("div", {},
              el("div", { class: "sw-mat-title", text: m.title }),
              el("div", { class: "sw-mat-meta" },
                kindSel,
                el("span", { text: `${m.page_count}p · ${Math.max(1, Math.round((m.char_count || 0) / 100) / 10)}k` }),
              ),
            ),
            el("div", { style: "display:flex;gap:0.2rem;flex-shrink:0;" },
              el("button", { class: "sw-btn small ghost", type: "button", text: T("preview"), onclick: () => openMaterialPreview(m.material_id) }),
              el("button", {
                class: "sw-btn danger",
                type: "button",
                text: T("del"),
                onclick: async () => {
                  const res = await api(`/api/study/courses/${state.activeId}/materials/${m.material_id}`, { method: "DELETE" });
                  await refreshCourses(state.activeId, res.snapshot);
                },
              }),
            ),
          ),
          (m.topics && m.topics.length) ? topicsRow : null,
        ));
      }
    }

    const materialsCard = el("section", { class: "sw-card" },
      el("div", { class: "sw-card-head" },
        el("div", {},
          el("h2", { text: "📚 " + T("materialsTitle") }),
          el("p", { class: "sw-card-sub", text: T("materialsSub") }),
        ),
      ),
      el("div", { class: "sw-card-body" }, kindPills, splitToggle, fileInput, dropzone, uploadStatus, batchCard, pasteDetails, filterBar, matList),
    );

    // 2. Mistake Memory Pulse Card
    const summary = snap.summary;
    const mistakeList = el("ul", { class: "sw-mat-list" });
    const openRecs = snap.records.filter(r => r.status !== "mastered").slice(0, 4);
    if (!snap.records.length) {
      mistakeList.append(el("li", { class: "sw-card-sub", text: T("noMistakesShort") }));
    } else if (!openRecs.length) {
      mistakeList.append(el("li", { class: "sw-card-sub", text: "🎉 " + (state.lang === "zh-CN" ? "所有已记录错题均已标记掌握！" : "All logged mistakes are marked mastered!") }));
    } else {
      for (const r of openRecs) {
        mistakeList.append(el("li", {
          class: "sw-mat-item",
          style: "cursor:pointer;",
          onclick: () => startMistakeReview(r),
        },
          el("div", { class: "sw-mat-top" },
            el("span", { class: "sw-mat-title", text: `${r.title}${r.problem_ref ? " · " + r.problem_ref : ""}` }),
            el("span", { class: `sw-tag ${r.status}`, text: statusLabel(r.status) }),
          ),
          el("div", { class: "sw-mat-meta", text: `${r.topic} — ${r.mistake_summary.slice(0, 62)}${r.mistake_summary.length > 62 ? "…" : ""}` }),
        ));
      }
    }

    const mistakesCard = el("section", { class: "sw-card" },
      el("div", { class: "sw-card-head" },
        el("div", {},
          el("h2", { text: "🧠 " + T("mistakeBoxTitle") }),
          el("p", { class: "sw-card-sub", text: T("mistakeBoxSub") }),
        ),
        el("div", { style: "display:flex;gap:0.3rem;" },
          el("span", { class: "sw-tag open", text: `${T("openCount")} ${summary.mistakes_open}` }),
          el("span", { class: "sw-tag mastered", text: `${T("masteredCount")} ${summary.mistakes_mastered}` }),
        ),
      ),
      el("div", { class: "sw-card-body" },
        el("button", {
          class: "sw-btn small primary",
          type: "button",
          style: "width:100%;",
          text: T("addMistakeQuick"),
          onclick: () => { state.activeTab = "records"; renderWorkbench(); },
        }),
        mistakeList,
      ),
    );

    aside.append(materialsCard, mistakesCard);
    return aside;
  }

  async function uploadFilesBatch(files, statusEl) {
    if (!state.activeId || !files.length) return;
    const aggregate = {
      source_file_count: files.length,
      expanded_file_count: 0,
      created_count: 0,
      skipped_count: 0,
      by_kind: {},
      imported: [],
      skipped: [],
    };
    const autoClassify = state.uploadKind === "auto";
    const forcedKind = autoClassify ? undefined : state.uploadKind;
    let latestSnap = null;

    for (let i = 0; i < files.length; i++) {
      const file = files[i];
      statusEl.className = "sw-status";
      statusEl.textContent = state.lang === "zh-CN"
        ? `正在解析、自动拆分与分类 (${i + 1}/${files.length})：${file.name}…`
        : `Parsing, auto-splitting & classifying (${i + 1}/${files.length}): ${file.name}…`;
      if (file.size > 12 * 1024 * 1024) {
        aggregate.skipped.push({ filename: file.name, reason: "超过 12 MB 限制" });
        aggregate.skipped_count += 1;
        continue;
      }
      try {
        const buf = await file.arrayBuffer();
        const b64 = arrayBufferToBase64(buf);
        const res = await api(`/api/study/courses/${state.activeId}/materials/batch`, {
          body: {
            files: [{ filename: file.name, content_base64: b64 }],
            auto_classify: autoClassify,
            auto_split: state.autoSplit,
            forced_kind: forcedKind,
          },
        });
        aggregate.expanded_file_count += res.expanded_file_count || 0;
        aggregate.created_count += res.created_count || 0;
        aggregate.skipped_count += res.skipped_count || 0;
        for (const [k, v] of Object.entries(res.by_kind || {})) {
          aggregate.by_kind[k] = (aggregate.by_kind[k] || 0) + v;
        }
        aggregate.imported.push(...(res.imported || []));
        aggregate.skipped.push(...(res.skipped || []));
        latestSnap = res.snapshot;
      } catch (err) {
        aggregate.skipped.push({ filename: file.name, reason: err.message });
        aggregate.skipped_count += 1;
      }
    }

    state.lastBatchReport = aggregate;
    state.materialFilter = "all";
    if (latestSnap) {
      await refreshCourses(state.activeId, latestSnap);
    } else {
      renderWorkbench();
    }
    const st = document.getElementById("sw-upload-status");
    if (st) {
      st.className = aggregate.created_count > 0 ? "sw-status ok" : "sw-status err";
      st.textContent = aggregate.created_count > 0 ? T("uploadedOk") : (aggregate.skipped[0] ? aggregate.skipped[0].reason : "Import failed");
    }
  }

  function startMistakeReview(rec) {
    state.focusRecord = rec;
    state.activeTab = "chat";
    renderWorkbench();
    const input = document.getElementById("sw-chat-input");
    if (input) {
      input.value = state.lang === "zh-CN"
        ? `我之前在 ${rec.title}${rec.problem_ref ? " " + rec.problem_ref : ""} 的「${rec.topic}」上出错了（${rec.mistake_summary}），能用苏格拉底方式一步步帮我重新理清并出个小追问检验我吗？`
        : `I missed ${rec.title}${rec.problem_ref ? " " + rec.problem_ref : ""} on "${rec.topic}" (${rec.mistake_summary}). Can you guide me Socratically to fix this gap?`;
      input.focus();
    }
  }

  function prefillMistakeFromChat(turn) {
    state.activeTab = "records";
    state.prefillMistake = {
      topic: (turn.recalled_mistakes && turn.recalled_mistakes[0] && turn.recalled_mistakes[0].topic) || state.snapshot.course.title,
      mistake_summary: turn.key_takeaway || turn.content.slice(0, 180),
    };
    renderWorkbench();
  }

  function buildChatTab() {
    const snap = state.snapshot;
    const summary = snap.summary;
    const modelName = activeModelLabel();
    const container = el("div");

    const memStrip = el("div", { class: "sw-memory-strip" },
      el("span", { class: "sw-tag", text: `📚 ${summary.materials_count} ${T("memMaterials")}` }),
      el("span", { class: "sw-tag " + (summary.mistakes_open ? "open" : "mastered"), text: `🧠 ${summary.mistakes_open} ${T("memMistakes")}` }),
      el("span", { class: "sw-tag muted", text: `💭 ${summary.questions_count} ${T("memQuestions")}` }),
      el("span", {
        class: "sw-tag " + (modelName ? "mastered" : "muted"),
        style: "margin-left:auto;",
        text: modelName ? `${T("liveBadge")} · ${modelName}` : T("offlineBadge"),
      }),
    );
    container.append(memStrip);

    if (state.focusRecord) {
      const r = state.focusRecord;
      container.append(el("div", {
        style: "padding:0.5rem 1.05rem;background:var(--warning-soft);border-bottom:1px solid var(--rule);display:flex;align-items:center;justify-content:space-between;gap:0.5rem;font-size:0.82rem;",
      },
        el("span", { text: `🎯 ${T("focusBanner")}${r.title}${r.problem_ref ? " " + r.problem_ref : ""} · ${r.topic}` }),
        el("button", { class: "sw-btn small", type: "button", text: T("focusClear"), onclick: () => { state.focusRecord = null; renderWorkbench(); } }),
      ));
    }

    const log = el("div", { class: "sw-chat-log", id: "sw-chat-log" });
    if (!snap.chat_history.length) {
      log.append(el("div", { class: "sw-empty" },
        el("h3", { text: "💬 " + T("chatWelcomeTitle") }),
        el("p", { text: T("chatWelcomeBody") }),
      ));
    } else {
      for (const turn of snap.chat_history) {
        const isUser = turn.role === "user";
        const msg = el("div", { class: `sw-msg ${turn.role}` });
        const metaRight = isUser ? "" : `${turn.mode === "live" ? (turn.model || T("liveBadge")) : T("offlineBadge")}${turn.latency_ms ? ` · ${(turn.latency_ms / 1000).toFixed(1)}s` : ""}`;
        msg.append(el("div", { class: "sw-msg-head" },
          el("strong", { text: isUser ? (state.lang === "zh-CN" ? "我" : "You") : (state.lang === "zh-CN" ? "苏格拉底助教" : "Socratic Tutor") }),
          metaRight ? el("span", { text: metaRight }) : null,
        ));
        if (isUser) {
          msg.append(el("div", { text: turn.content }));
        } else {
          msg.append(renderMarkdown(turn.content));
          const refs = el("div", { class: "sw-msg-refs" });
          for (const src of (turn.cited_sources || [])) {
            refs.append(el("span", { class: "sw-tag", text: `📚 ${src.label}` }));
          }
          for (const mk of (turn.recalled_mistakes || [])) {
            refs.append(el("span", { class: "sw-tag open", text: `🧠 ${mk.label}` }));
          }
          refs.append(el("button", {
            class: "sw-btn small ghost",
            type: "button",
            style: "margin-left:auto;",
            text: T("logFromChat"),
            onclick: () => prefillMistakeFromChat(turn),
          }));
          msg.append(refs);
        }
        log.append(msg);
      }
    }
    container.append(log);

    const quickRow = el("div", { class: "sw-quick-prompts" });
    for (const qk of ["quick1", "quick2", "quick3"]) {
      quickRow.append(el("button", {
        class: "sw-chip-btn",
        type: "button",
        text: T(qk),
        onclick: () => {
          const box = document.getElementById("sw-chat-input");
          if (box) { box.value = T(qk); box.focus(); }
        },
      }));
    }
    container.append(quickRow);

    const statusLine = el("p", { class: "sw-status", id: "sw-chat-status", style: "padding:0 1.15rem;" });
    const textarea = el("textarea", {
      class: "sw-textarea",
      id: "sw-chat-input",
      placeholder: T("chatPlaceholder"),
      rows: "2",
      onkeydown: (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
          e.preventDefault();
          sendMessage(textarea, statusLine);
        }
      },
    });
    const sendBtn = el("button", {
      class: "sw-btn primary",
      type: "button",
      id: "sw-chat-send",
      disabled: state.busyChat,
      text: state.busyChat ? T("chatSending") : T("chatSend"),
      onclick: () => sendMessage(textarea, statusLine),
    });

    container.append(statusLine, el("div", { class: "sw-composer" }, textarea, sendBtn));

    setTimeout(() => {
      const box = document.getElementById("sw-chat-log");
      if (box) box.scrollTop = box.scrollHeight;
    }, 0);
    return container;
  }

  async function sendMessage(textarea, statusLine) {
    if (state.busyChat || !state.activeId) return;
    const msg = textarea.value.trim();
    if (!msg) return;
    state.busyChat = true;
    textarea.value = ""; // Auto-clear immediately on send
    renderWorkbench();
    const st = document.getElementById("sw-chat-status");
    if (st) { st.className = "sw-status"; st.textContent = T("chatSending"); }
    try {
      const res = await api(`/api/study/courses/${state.activeId}/chat`, {
        body: {
          message: msg,
          ui_language: state.lang,
          focus_record_id: state.focusRecord ? state.focusRecord.record_id : undefined,
        },
      });
      state.busyChat = false;
      state.focusRecord = null;
      await refreshCourses(state.activeId, res.snapshot);
      if (res.fallback_reason) {
        const st2 = document.getElementById("sw-chat-status");
        if (st2) { st2.className = "sw-status err"; st2.textContent = res.fallback_reason; }
      }
    } catch (err) {
      state.busyChat = false;
      renderWorkbench();
      const st2 = document.getElementById("sw-chat-status");
      if (st2) { st2.className = "sw-status err"; st2.textContent = err.message; }
    }
  }

  function buildRecordsTab() {
    const snap = state.snapshot;
    const body = el("div", { class: "sw-card-body" });
    const pre = state.prefillMistake || {};
    state.prefillMistake = null;

    const kindSel = el("select", { class: "sw-select", id: "sw-rec-kind" },
      el("option", { value: "homework", text: T("recKindHw") }),
      el("option", { value: "exam", text: T("recKindExam") }),
      el("option", { value: "quiz", text: T("recKindQuiz") }),
      el("option", { value: "lab", text: T("recKindLab") }),
    );
    const titleIn = el("input", { class: "sw-input", id: "sw-rec-title", placeholder: T("recTitle"), required: true });
    const probIn = el("input", { class: "sw-input", id: "sw-rec-prob", placeholder: T("recProblem") });
    const scoreIn = el("input", { class: "sw-input", id: "sw-rec-score", placeholder: T("recScore") });
    const topicIn = el("input", { class: "sw-input", id: "sw-rec-topic", placeholder: T("recTopic"), value: pre.topic || "", required: true });
    const causeIn = el("input", { class: "sw-input", id: "sw-rec-cause", placeholder: T("recCause") });
    const mistakeIn = el("textarea", { class: "sw-textarea", id: "sw-rec-mistake", rows: "2", placeholder: T("recMistake"), required: true });
    mistakeIn.value = pre.mistake_summary || "";
    const fixIn = el("textarea", { class: "sw-textarea", id: "sw-rec-fix", rows: "2", placeholder: T("recFix") });
    const formStatus = el("p", { class: "sw-status err span-2" });

    const form = el("form", {
      class: "sw-record-form",
      onsubmit: async (e) => {
        e.preventDefault();
        formStatus.textContent = "";
        try {
          const res = await api(`/api/study/courses/${state.activeId}/records`, {
            body: {
              kind: kindSel.value,
              title: titleIn.value.trim(),
              problem_ref: probIn.value.trim() || undefined,
              score_text: scoreIn.value.trim() || undefined,
              topic: topicIn.value.trim(),
              mistake_summary: mistakeIn.value.trim(),
              root_cause: causeIn.value.trim() || undefined,
              correction_note: fixIn.value.trim() || undefined,
              status: "open",
            },
          });
          await refreshCourses(state.activeId, res.snapshot);
        } catch (err) {
          formStatus.textContent = err.message;
        }
      },
    },
      el("div", { class: "span-2", style: "font-weight:700;font-size:0.92rem;" }, T("recFormTitle")),
      el("div", { class: "sw-field" }, el("label", { text: T("recKind") }), kindSel),
      el("div", { class: "sw-field" }, el("label", { text: T("recTitle") }), titleIn),
      el("div", { class: "sw-field" }, el("label", { text: T("recProblem") }), probIn),
      el("div", { class: "sw-field" }, el("label", { text: T("recScore") }), scoreIn),
      el("div", { class: "sw-field" }, el("label", { text: T("recTopic") }), topicIn),
      el("div", { class: "sw-field" }, el("label", { text: T("recCause") }), causeIn),
      el("div", { class: "sw-field span-2" }, el("label", { text: T("recMistake") }), mistakeIn),
      el("div", { class: "sw-field span-2" }, el("label", { text: T("recFix") }), fixIn),
      formStatus,
      el("div", { class: "span-2", style: "display:flex;justify-content:flex-end;" },
        el("button", { class: "sw-btn primary", type: "submit", id: "sw-rec-submit", text: T("recSubmit") }),
      ),
    );
    body.append(form);

    // Weak topics summary
    if (snap.weak_topics && snap.weak_topics.length) {
      const strip = el("div", { style: "display:flex;flex-wrap:wrap;align-items:center;gap:0.4rem;margin-bottom:0.8rem;" },
        el("span", { style: "font-size:0.82rem;font-weight:600;color:var(--ink-muted);", text: T("weakTopicsLabel") }),
      );
      for (const w of snap.weak_topics.slice(0, 6)) {
        strip.append(el("span", {
          class: "sw-tag " + (w.open > 0 ? "open" : "mastered"),
          text: `${w.topic} (${w.open}/${w.total})`,
        }));
      }
      body.append(strip);
    }

    // Filters
    const filterRow = el("div", { class: "sw-kind-pills", style: "margin-bottom:0.8rem;" });
    for (const [f, key] of [["all", "filterAll"], ["open", "filterOpen"], ["reviewing", "filterReviewing"], ["mastered", "filterMastered"]]) {
      filterRow.append(el("button", {
        type: "button",
        class: "sw-pill" + (state.recordFilter === f ? " active" : ""),
        text: T(key),
        onclick: () => { state.recordFilter = f; renderWorkbench(); },
      }));
    }
    body.append(filterRow);

    const list = el("div", { class: "sw-record-list" });
    const filtered = snap.records.filter(r => state.recordFilter === "all" || r.status === state.recordFilter);
    if (!filtered.length) {
      list.append(el("p", { class: "sw-card-sub", text: T("noMistakesShort") }));
    } else {
      for (const r of filtered) {
        list.append(el("article", { class: `sw-record-card status-${r.status}` },
          el("div", { class: "sw-record-top" },
            el("div", { style: "display:flex;flex-wrap:wrap;align-items:center;gap:0.4rem;" },
              el("span", { class: "sw-tag", text: recordKindLabel(r.kind) }),
              el("strong", { text: `${r.title}${r.problem_ref ? " · " + r.problem_ref : ""}` }),
              r.score_text ? el("span", { class: "sw-tag muted", text: r.score_text }) : null,
              el("span", { class: "sw-tag muted", text: r.topic }),
            ),
            el("span", { class: `sw-tag ${r.status}`, text: statusLabel(r.status) }),
          ),
          el("p", { style: "margin:0.35rem 0;font-size:0.9rem;", text: r.mistake_summary }),
          r.root_cause ? el("p", { class: "sw-card-sub", text: (state.lang === "zh-CN" ? "错因：" : "Root cause: ") + r.root_cause }) : null,
          r.correction_note ? el("p", { class: "sw-card-sub", style: "color:var(--ink);", text: (state.lang === "zh-CN" ? "订正思路：" : "Fix: ") + r.correction_note }) : null,
          el("div", { class: "sw-record-actions" },
            el("button", { class: "sw-btn small primary", type: "button", text: "💬 " + T("reviewWithTutor"), onclick: () => startMistakeReview(r) }),
            el("button", {
              class: "sw-btn small",
              type: "button",
              text: `${T("markNext")} → ${statusLabel(nextStatus(r.status))}`,
              onclick: async () => {
                const res = await api(`/api/study/courses/${state.activeId}/records/${r.record_id}`, {
                  method: "PATCH",
                  body: { status: nextStatus(r.status) },
                });
                await refreshCourses(state.activeId, res.snapshot);
              },
            }),
            el("button", {
              class: "sw-btn danger",
              type: "button",
              style: "margin-left:auto;",
              text: T("del"),
              onclick: async () => {
                const res = await api(`/api/study/courses/${state.activeId}/records/${r.record_id}`, { method: "DELETE" });
                await refreshCourses(state.activeId, res.snapshot);
              },
            }),
          ),
        ));
      }
    }
    body.append(list);
    return body;
  }

  function buildNotesTab() {
    const snap = state.snapshot;
    const body = el("div", { class: "sw-card-body" });
    const statusLine = el("p", { class: "sw-status", id: "sw-note-status" });
    const focusInput = el("input", { class: "sw-input", id: "sw-note-focus", placeholder: T("notesFocusPh") });

    const genBtn = el("button", {
      class: "sw-btn primary",
      type: "button",
      id: "sw-note-generate",
      disabled: state.busyNote,
      text: state.busyNote ? T("notesGenerating") : T("notesGen"),
      onclick: async () => {
        state.busyNote = true;
        renderWorkbench();
        try {
          const res = await api(`/api/study/courses/${state.activeId}/notes/generate`, {
            body: { focus: focusInput.value.trim() || undefined, ui_language: state.lang },
          });
          state.busyNote = false;
          state.activeNoteId = res.note.note_id;
          state.editingNote = false;
          await refreshCourses(state.activeId, res.snapshot);
        } catch (err) {
          state.busyNote = false;
          renderWorkbench();
          const st = document.getElementById("sw-note-status");
          if (st) { st.className = "sw-status err"; st.textContent = err.message; }
        }
      },
    });

    body.append(
      el("p", { class: "sw-card-sub", style: "margin-bottom:0.65rem;", text: T("notesHead") }),
      el("div", { class: "sw-note-toolbar" }, focusInput, genBtn),
      statusLine,
    );

    const notes = snap.notes || [];
    if (!notes.length) {
      body.append(el("div", { class: "sw-empty" },
        el("h3", { text: "✨ " + T("notesEmptyTitle") }),
        el("p", { text: T("notesEmptyBody") }),
      ));
      return body;
    }

    const picker = el("div", { class: "sw-note-picker" });
    for (const n of notes) {
      picker.append(el("button", {
        type: "button",
        class: "sw-pill" + (n.note_id === state.activeNoteId ? " active" : ""),
        text: n.title,
        onclick: () => { state.activeNoteId = n.note_id; state.editingNote = false; renderWorkbench(); },
      }));
    }
    body.append(picker);

    const current = notes.find(n => n.note_id === state.activeNoteId) || notes[0];
    const metaBar = el("div", { style: "display:flex;flex-wrap:wrap;align-items:center;gap:0.4rem;margin-bottom:0.7rem;" },
      el("span", { class: "sw-tag", text: `📚 ${current.sources_count} · 🧠 ${current.mistakes_count} · 💭 ${current.questions_count}` }),
      el("span", { class: "sw-tag muted", text: current.generated_by }),
      el("div", { style: "margin-left:auto;display:flex;flex-wrap:wrap;gap:0.35rem;" },
        el("button", {
          class: "sw-btn small",
          type: "button",
          text: state.editingNote ? T("notesPreview") : T("notesEdit"),
          onclick: () => { state.editingNote = !state.editingNote; renderWorkbench(); },
        }),
        el("button", {
          class: "sw-btn small",
          type: "button",
          text: T("notesCopy"),
          onclick: async () => {
            try {
              await navigator.clipboard.writeText(current.markdown);
              const st = document.getElementById("sw-note-status");
              if (st) { st.className = "sw-status ok"; st.textContent = T("notesCopied"); }
            } catch { /* ignore */ }
          },
        }),
        el("button", {
          class: "sw-btn small",
          type: "button",
          text: T("notesDownload"),
          onclick: () => {
            const blob = new Blob([current.markdown], { type: "text/markdown;charset=utf-8" });
            const url = URL.createObjectURL(blob);
            const a = el("a", { href: url, download: `${current.title.replace(/[^\w\u4e00-\u9fff-]+/g, "_")}.md` });
            a.click();
            URL.revokeObjectURL(url);
          },
        }),
        el("button", {
          class: "sw-btn danger",
          type: "button",
          text: T("del"),
          onclick: async () => {
            const res = await api(`/api/study/courses/${state.activeId}/notes/${current.note_id}`, { method: "DELETE" });
            await refreshCourses(state.activeId, res.snapshot);
          },
        }),
      ),
    );
    body.append(metaBar);

    if (state.editingNote) {
      const editor = el("textarea", { class: "sw-textarea", rows: "18", style: "font-family:var(--mono);font-size:0.84rem;" });
      editor.value = current.markdown;
      body.append(
        editor,
        el("div", { style: "display:flex;justify-content:flex-end;margin-top:0.6rem;" },
          el("button", {
            class: "sw-btn primary",
            type: "button",
            text: T("notesSave"),
            onclick: async () => {
              const res = await api(`/api/study/courses/${state.activeId}/notes/${current.note_id}`, {
                method: "PUT",
                body: { markdown: editor.value },
              });
              state.editingNote = false;
              await refreshCourses(state.activeId, res.snapshot);
              const st = document.getElementById("sw-note-status");
              if (st) { st.className = "sw-status ok"; st.textContent = T("notesSaved"); }
            },
          }),
        ),
      );
    } else {
      body.append(el("div", { class: "sw-note-view", id: "sw-note-preview" }, renderMarkdown(current.markdown)));
    }
    return body;
  }

  function buildMainWorkspace() {
    const snap = state.snapshot;
    const summary = snap.summary;
    const card = el("section", { class: "sw-card" });

    const tabs = el("div", { class: "sw-tabs", role: "tablist" });
    for (const [id, icon, labelKey, count] of [
      ["chat", "💬", "tabChat", summary.questions_count],
      ["records", "📝", "tabRecords", summary.mistakes_open],
      ["notes", "✨", "tabNotes", summary.notes_count],
    ]) {
      tabs.append(el("button", {
        type: "button",
        role: "tab",
        id: `sw-tab-${id}`,
        class: "sw-tab" + (state.activeTab === id ? " active" : ""),
        "aria-selected": state.activeTab === id ? "true" : "false",
        onclick: () => { state.activeTab = id; renderWorkbench(); },
      }, icon + " " + T(labelKey), el("span", { class: "sw-tab-count", text: String(count) })));
    }
    card.append(tabs);

    if (state.activeTab === "chat") card.append(buildChatTab());
    else if (state.activeTab === "records") card.append(buildRecordsTab());
    else card.append(buildNotesTab());

    return card;
  }

  function renderWorkbench() {
    if (state.viewMode !== "study") return;
    if (!state.snapshot) {
      workbenchMount.replaceChildren(el("div", { class: "sw-card" },
        el("div", { class: "sw-empty" },
          el("h3", { text: "🎓 " + T("emptyCourseTitle") }),
          el("p", { text: T("emptyCourseBody") }),
          el("div", { style: "display:flex;flex-wrap:wrap;justify-content:center;gap:0.65rem;" },
            el("button", { class: "sw-btn primary", type: "button", text: T("newCourse"), onclick: openNewCourseDialog }),
            el("button", { class: "sw-btn", type: "button", id: "sw-empty-sample-btn", text: T("sampleCourse"), onclick: handleSeedSample }),
          ),
        ),
      ));
      return;
    }
    workbenchMount.replaceChildren(el("div", { class: "sw-grid" }, buildSidebar(), buildMainWorkspace()));
  }

  function renderAll() {
    applyViewMode();
    renderModeBar();
    renderWorkbench();
  }

  // Sync with masthead EN / 中文 radio toggle and provider settings dialog.
  const uiLangToggle = document.getElementById("ui-language-toggle");
  if (uiLangToggle) {
    uiLangToggle.addEventListener("change", (event) => {
      if (event.target && event.target.name === "ui-language") {
        state.lang = event.target.value === "zh-CN" ? "zh-CN" : "en-US";
        renderAll();
      }
    });
  }
  const agentModal = document.getElementById("agent-modal");
  if (agentModal) {
    agentModal.addEventListener("close", () => renderWorkbench());
  }

  async function init() {
    applyViewMode();
    renderModeBar();
    try {
      const st = await api("/api/agent/status");
      if (st && st.configured && st.model) state.serverModel = st.model;
    } catch { /* ignore */ }
    try {
      await refreshCourses();
    } catch {
      renderAll();
    }
  }

  init();
})();
