/* SyllabusGuard · Smart Course Study Workbench
   Clean course materials vault (Syllabus / Textbook / Teacher Notes / PPT),
   homework & exam mistake memory, context-aware Socratic tutor, and smart study notes.
   Zero build, zero innerHTML with untrusted data, zero external network assets. */
"use strict";

(() => {
  if (typeof window === "undefined" || typeof document === "undefined") return;
  if (location.protocol === "file:") return;

  const PROVIDER_KEY = "syllabusguard.llm.session.v1";
  const MULTI_API_KEY = "syllabusguard.multi_api.v1";
  const SELECTED_MODEL_KEY = "syllabusguard.selected_model.v1";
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
      dropTitle: "拖入一大堆文件 / Word / 照片 / 文件夹 / ZIP（最大 250 MB）",
      dropHint: "支持 .pdf (1200页/扫描版书签按章拆) / .docx (Word/WPS) / .pptx / .md / .txt / .zip / 照片(.png/.jpg/.webp 自动转 LaTeX)",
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
      tabPreview: "课前预习",
      tabPlanner: "规划与章节",
      tabChat: "苏格拉底对话",
      tabQuiz: "模拟与真题",
      tabProfile: "个人学习档案",
      tabHandwriting: "手写转 LaTeX",
      tabRecords: "作业与考试错题",
      tabNotes: "智能学习笔记",
      tabEcosystem: "图谱与生态",
      apiHubBtn: "🔑 多 API 接口",
      modelOffline: "本地离线模式（不调 API）",
      memMaterials: "份资料已入上下文",
      memMistakes: "条待复盘错题自动关联",
      memQuestions: "条历史提问已记忆",
      liveBadge: "在线模型",
      offlineBadge: "本地模式",
      chatWelcomeTitle: "开始针对这门课的苏格拉底式学习",
      chatWelcomeBody: "直接问任何概念、PPT 某一页、作业思路或考试错题。助教会结合你上传的资料和过往错题，一步步引导你自己想通，而不是干巴巴背答案。",
      chatPlaceholder: "输入问题，或点左侧 📷 传题图 / 直接 Ctrl+V 粘贴截图（自动先转 LaTeX 再发给所选模型）…",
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
      dropTitle: "Drop files / Word / photos / folder / .zip (up to 250 MB)",
      dropHint: "Supports .pdf (1200p incl. bookmarked scans) / .docx / .pptx / .md / .txt / .zip / photos (.png/.jpg/.webp auto-OCR to LaTeX)",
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
      tabPreview: "Pre-Class Preview",
      tabPlanner: "Plan & Chapters",
      tabChat: "Socratic Tutor",
      tabQuiz: "Exams & Mock",
      tabProfile: "My Profile",
      tabHandwriting: "Handwriting→LaTeX",
      tabRecords: "HW & Exam Log",
      tabNotes: "Smart Study Notes",
      tabEcosystem: "Map & Tools",
      apiHubBtn: "🔑 API Providers",
      modelOffline: "Offline Local Mode",
      memMaterials: "materials indexed",
      memMistakes: "open mistakes remembered",
      memQuestions: "past questions tracked",
      liveBadge: "Live LLM",
      offlineBadge: "Local Mode",
      chatWelcomeTitle: "Ask anything about your course",
      chatWelcomeBody: "Ask about a textbook concept, a specific slide, a homework step, or an exam mistake. The tutor grounds hints in your uploaded files and remembers past mistakes without dumping answers.",
      chatPlaceholder: "Ask your tutor, or click 📷 / Ctrl+V paste a problem photo (auto-converted to LaTeX first)…",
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
    activeTab: "chat", // "chat" | "quiz" | "profile" | "handwriting" | "records" | "notes"
    uploadKind: "auto", // "auto" or specific MaterialKind
    autoSplit: true,
    materialFilter: "all",
    lastBatchReport: null,
    recordFilter: "all",
    focusRecord: null,
    activeNoteId: null,
    editingNote: false,
    activePreviewId: null,
    prevMatId: "",
    prevPageKind: "book",
    prevPages: "",
    prevOffset: "",
    prevTopic: "",
    prevAnswers: {},
    prevReasons: {},
    prevCheckedQs: {},
    prevCustomQ: "",
    prevActiveAnchorIdx: 0,
    prevEpsVal: 0.22,
    busyPreview: false,
    busyPreviewSubmit: false,
    lastPreviewResult: null,
    mindmapData: null,
    mindmapCourseId: null,
    busyMindmap: false,
    selectedMapNode: null,
    activePodcastId: null,
    podcastFocus: "",
    podcastStyle: "feynman_duo",
    busyPodcast: false,
    podPlaying: false,
    podSpeakIdx: -1,
    podRate: 1.15,
    pomoRunning: false,
    pomoRemainingSec: 25 * 60,
    pomoTotalMin: 25,
    pomoTimerId: null,
    busyPomoLog: false,
    plannerSubView: "semester", // "semester" | "chapter"
    activePlanId: null,
    sylTextDraft: "",
    sylUploadName: "",
    sylUploadB64: "",
    planWeeks: 16,
    planWeeklyHours: 6,
    planGoal: "",
    busyPlan: false,
    activeChapterReviewId: null,
    chapMatId: "",
    chapTitleDraft: "",
    busyChapterReview: false,
    feynmanDraft: "",
    busyFeynman: false,
    pastExamText: "",
    pastExamFileName: "",
    pastExamFileB64: "",
    pastExamCount: 6,
    pastExamDuration: 90,
    pastExamDiff: "exam_exact",
    busyPastExam: false,
    lastSimExamMeta: null,
    activeQuizId: null,
    quizAnswers: {},
    lastQuizFeedback: null,
    editingProfileDoc: false,
    hwResult: null,
    hwFile: null,
    hwFileB64: null,
    hwMaterialId: "",
    hwInspect: null,
    hwPages: "all",
    hwAutoSplit: true,
    hwSegmentPages: 10,
    hwProgressText: "",
    hwActiveSegmentIdx: -1,
    hwMode: "local", // "local" | "hybrid" | "cloud"
    hwPriVendor: "",
    hwPriModel: "",
    hwSecVendor: "",
    hwSecModel: "",
    hwCompiledPdf: null,
    hwCompiledPdfUrl: null,
    hwAutoCompile: true,
    hwViewMode: "rendered", // "rendered" | "pdf" | "source"
    busyCompile: false,
    busyQuiz: false,
    busyHw: false,
    edition: null, // { id: "cn"|"global", brand_name, brand_short, brand_mark, tagline, hide_legacy_policy_ui, sample_presets }
    providers: [],
    localLatex: null,
    customVault: {}, // provider_id -> { base_url, model, api_key }
    selectedModelKey: "", // "provider_id::model" or "offline"
    maxUploadMb: 250,
    serverModel: null,
    busyChat: false,
    busyPhotoOcr: false,
    busyPhotoMistake: false,
    strictGrounded: false,
    coachStyle: "socratic", // "socratic" | "examiner"
    chatPhotos: [], // [{ id, filename, size, dataUrl, base64 }]
    chatPhotoOcrMode: "auto", // "auto" | "local" | "cloud"
    chatDraft: "",
    chatLatexPreview: null,
    busyNote: false,
    busySprint: false,
    busyNotePdf: false,
    notePdfExport: null, // { noteId, ok, compiler, latency_ms, pdf_bytes_len, url, log_excerpt }
    busyUpload: false,
  };

  try {
    const storedVault = JSON.parse(sessionStorage.getItem(MULTI_API_KEY) || "{}");
    if (storedVault && typeof storedVault === "object") state.customVault = storedVault;
    const storedModel = sessionStorage.getItem(SELECTED_MODEL_KEY);
    if (storedModel) state.selectedModelKey = storedModel;
  } catch { /* ignore */ }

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

  function getModelChoices() {
    const choices = [];
    const seen = new Set();
    for (const p of state.providers) {
      const vault = state.customVault[p.id];
      const hasVault = Boolean(vault && (vault.api_key || p.local) && (vault.base_url || p.base_url));
      if (!p.server_configured && !hasVault) continue;
      const models = new Set(p.models || []);
      if (vault && vault.model) models.add(vault.model);
      for (const m of models) {
        const key = `${p.id}::${m}`;
        if (seen.has(key)) continue;
        seen.add(key);
        choices.push({
          key, provider_id: p.id, model: m,
          label: `${p.label} · ${m}`,
          supports_vision: Boolean(p.supports_vision),
          source: hasVault ? "vault" : "server",
          base_url: (vault && vault.base_url) || p.base_url,
          api_key: (vault && vault.api_key) || "",
        });
      }
    }
    const custom = state.customVault.custom;
    if (custom && custom.base_url && custom.model) {
      const key = `custom::${custom.model}`;
      choices.push({
        key, provider_id: "custom", model: custom.model,
        label: `Custom · ${custom.model}`,
        supports_vision: true, source: "vault",
        base_url: custom.base_url, api_key: custom.api_key || "",
      });
    }
    return choices;
  }

  function currentModelChoice() {
    if (state.selectedModelKey === "offline") return null;
    const choices = getModelChoices();
    if (state.selectedModelKey) {
      const hit = choices.find(c => c.key === state.selectedModelKey);
      if (hit) return hit;
    }
    return choices[0] || null;
  }

  function llmHeadersForChoice(choice) {
    if (state.selectedModelKey === "offline") return { "X-LLM-Mode": "offline" };
    if (choice && choice.source === "vault") {
      return {
        "X-LLM-Base-URL": choice.base_url,
        "X-LLM-Model": choice.model,
        "X-LLM-API-Key": choice.api_key || "",
      };
    }
    if (choice && choice.source === "server") return {};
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

  function llmHeaders() {
    return llmHeadersForChoice(currentModelChoice());
  }

  function selectedModelFields() {
    if (state.selectedModelKey === "offline") return { provider_id: "offline" };
    const choice = currentModelChoice();
    if (!choice) return {};
    if (choice.source === "server") return { provider_id: choice.provider_id, model: choice.model };
    return { model: choice.model };
  }

  function activeModelLabel() {
    if (state.selectedModelKey === "offline") return null;
    const choice = currentModelChoice();
    if (choice) return choice.model;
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
      .replace(/\\mathbb\{R\}/g, "ℝ").replace(/\\mathbb\{N\}/g, "ℕ").replace(/\\mathbb\{Z\}/g, "ℤ").replace(/\\mathbb\{Q\}/g, "ℚ")
      .replace(/\\frac\{([^}]*)\}\{([^}]*)\}/g, "($1)/($2)")
      .replace(/\\nabla\^2/g, "∇²").replace(/\\nabla/g, "∇")
      .replace(/\\partial\^2/g, "∂²").replace(/\\partial/g, "∂")
      .replace(/\\langle/g, "⟨").replace(/\\rangle/g, "⟩")
      .replace(/\\succeq/g, "⪰").replace(/\\preceq/g, "⪯")
      .replace(/\\leq\b/g, "≤").replace(/\\geq\b/g, "≥").replace(/\\le\b/g, "≤").replace(/\\ge\b/g, "≥")
      .replace(/\\neq\b/g, "≠").replace(/\\approx\b/g, "≈").replace(/\\propto\b/g, "∝")
      .replace(/\\mapsto\b/g, "↦").replace(/\\iff\b/g, "⇔").replace(/\\implies\b/g, "⇒").replace(/\\to\b/g, "→")
      .replace(/\\forall\b/g, "∀").replace(/\\exists\b/g, "∃").replace(/\\in\b/g, "∈").replace(/\\subseteq\b/g, "⊆")
      .replace(/\\varepsilon\b/g, "ε").replace(/\\epsilon\b/g, "ε")
      .replace(/\\theta\b/g, "θ").replace(/\\lambda\b/g, "λ").replace(/\\alpha\b/g, "α")
      .replace(/\\beta\b/g, "β").replace(/\\sigma\b/g, "σ").replace(/\\mu\b/g, "μ")
      .replace(/\\pi\b/g, "π").replace(/\\Sigma\b/g, "Σ").replace(/\\sum\b/g, "Σ")
      .replace(/\\mid\b/g, " | ").replace(/\\cdot\b/g, "·").replace(/\\times\b/g, "×")
      .replace(/\\infty\b/g, "∞").replace(/\\\|/g, "‖").replace(/\\left|\\right/g, "")
      .replace(/\^2\b/g, "²").replace(/\s+/g, " ").trim();
  }

  function cleanTexForKatex(expr) {
    let s = String(expr || "").trim();
    // Strip LaTeX labels/tags that KaTeX doesn't use or can reject
    s = s.replace(/\\label\{[^}]*\}/g, "").replace(/\\(?:nonumber|notag)\b/g, "");
    // Normalize eqnarray to aligned for KaTeX compatibility
    s = s.replace(/\\begin\{eqnarray\*?\}/g, "\\begin{aligned}").replace(/\\end\{eqnarray\*?\}/g, "\\end{aligned}");
    // Unwrap equation environment since KaTeX displayMode already centers it
    const eqWrap = s.match(/^\\begin\{equation\*?\}([\s\S]*)\\end\{equation\*?\}$/);
    if (eqWrap) s = eqWrap[1].trim();
    // Convert top-level align/gather to aligned/gathered so KaTeX renders smoothly in all contexts
    s = s.replace(/\\begin\{align\*?\}/g, "\\begin{aligned}").replace(/\\end\{align\*?\}/g, "\\end{aligned}");
    s = s.replace(/\\begin\{gather\*?\}/g, "\\begin{gathered}").replace(/\\end\{gather\*?\}/g, "\\end{gathered}");
    s = s.replace(/\\begin\{flalign\*?\}/g, "\\begin{aligned}").replace(/\\end\{flalign\*?\}/g, "\\end{aligned}");
    s = s.replace(/\\begin\{multline\*?\}/g, "\\begin{gathered}").replace(/\\end\{multline\*?\}/g, "\\end{gathered}");
    return s.trim();
  }

  function renderMathNode(tex, displayMode = false) {
    const cleaned = cleanTexForKatex(tex);
    const holder = el(displayMode ? "div" : "span", { class: displayMode ? "sw-math-block" : "sw-math-inline" });
    if (typeof window !== "undefined" && window.katex && typeof window.katex.render === "function") {
      try {
        window.katex.render(cleaned, holder, {
          displayMode: Boolean(displayMode),
          throwOnError: false,
          strict: "ignore",
          trust: false,
          macros: {
            "\\R": "\\mathbb{R}",
            "\\N": "\\mathbb{N}",
            "\\Z": "\\mathbb{Z}",
            "\\Q": "\\mathbb{Q}",
            "\\C": "\\mathbb{C}",
          },
        });
        return holder;
      } catch { /* fall through to prettifier */ }
    }
    holder.append(el("code", { text: prettifyLatex(cleaned) }));
    return holder;
  }

  const _BARE_TEX_CMD_RE = /(?:[A-Za-z](?:_(?:\{[^{}]+\}|[A-Za-z0-9]+)|\^(?:\{[^{}]+\}|[A-Za-z0-9+-]+))?\s*(?:[=<>+\-*/]\s*)?)?\\(?:sup|inf|lim|limsup|liminf|sum|prod|int|iint|iiint|oint|frac|dfrac|tfrac|sqrt|alpha|beta|gamma|delta|varepsilon|epsilon|zeta|eta|theta|kappa|lambda|mu|nu|xi|pi|rho|sigma|tau|phi|varphi|chi|psi|omega|Gamma|Delta|Theta|Lambda|Xi|Pi|Sigma|Phi|Psi|Omega|forall|exists|in|notin|subseteq|subset|supseteq|supset|cup|cap|setminus|emptyset|leq|geq|le|ge|leqslant|geqslant|neq|ne|approx|equiv|sim|cong|propto|to|rightarrow|leftarrow|Rightarrow|Leftarrow|iff|implies|mapsto|cdot|cdots|ldots|dots|times|div|pm|mp|infty|nabla|partial|mathbb|mathcal|mathbf|mathrm|operatorname|underbrace|overbrace|overline|underline|bar|hat|tilde|vec|langle|rangle|left|right)(?![A-Za-z])(?:(?:\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}|\\[A-Za-z]+|[A-Za-z0-9_^{}()\[\]=<>+\-*/.,|!']|\s+(?=(?:\\[A-Za-z]+|[=<>+\-*/|]|[A-Za-z0-9_^{}(]+(?:\s*(?:\\[A-Za-z]+|[=<>+\-*/^_(])|$))))*)/g;

  const _BARE_SCRIPT_MATH_RE = /(?<![A-Za-z0-9_./\\$])([A-Za-z](?:_(?:\{[^{}]+\}|[A-Za-z0-9]+)|\^(?:\{[^{}]+\}|[A-Za-z0-9+-]+))(?:\s*(?:<=|>=|!=|[=<>+\-*/])\s*[A-Za-z0-9]+(?:_(?:\{[^{}]+\}|[A-Za-z0-9]+)|\^(?:\{[^{}]+\}|[A-Za-z0-9+-]+))?)*)(?![A-Za-z0-9_.$])/g;

  function appendPlainWithAutoMath(frag, plainText) {
    if (!plainText) return;
    // Step 1: Detect undelimited LaTeX command expressions (e.g., \sup(A+B) = \alpha + \beta, a \in (0,1))
    const segments = [];
    let last = 0;
    _BARE_TEX_CMD_RE.lastIndex = 0;
    let m;
    while ((m = _BARE_TEX_CMD_RE.exec(plainText)) !== null) {
      let expr = m[0];
      let endIdx = _BARE_TEX_CMD_RE.lastIndex;
      const trail = expr.match(/[\s.,;:!?]+$/);
      if (trail) {
        expr = expr.slice(0, -trail[0].length);
        endIdx -= trail[0].length;
      }
      if (m.index > last) segments.push({ type: "text", val: plainText.slice(last, m.index) });
      segments.push({ type: "math", val: expr.trim() });
      last = endIdx;
    }
    if (last < plainText.length) segments.push({ type: "text", val: plainText.slice(last) });

    // Step 2: Inside remaining plain text, upgrade bare subscript/superscript math like a^x, x_1 < r_1 < r_2 < x_2
    for (const seg of segments) {
      if (seg.type === "math") {
        frag.append(renderMathNode(seg.val, false));
        continue;
      }
      const txt = seg.val;
      let p = 0;
      _BARE_SCRIPT_MATH_RE.lastIndex = 0;
      let sm;
      while ((sm = _BARE_SCRIPT_MATH_RE.exec(txt)) !== null) {
        if (sm.index > p) frag.append(document.createTextNode(txt.slice(p, sm.index)));
        frag.append(renderMathNode(sm[1], false));
        p = _BARE_SCRIPT_MATH_RE.lastIndex;
      }
      if (p < txt.length) frag.append(document.createTextNode(txt.slice(p)));
    }
  }

  function renderInline(text) {
    const frag = document.createDocumentFragment();
    const src = String(text || "");
    const pattern = /(`[^`\n]+`|\$\$[\s\S]+?\$\$|\\\[[\s\S]+?\\\]|\\\([\s\S]+?\\\)|\$(?!\s)(?:\\\$|[^$\n])+?(?<!\s)\$|\*\*[^*\n]+\*\*|\*(?!\s)[^*\n]+(?<!\s)\*)/g;
    let last = 0;
    let m;
    while ((m = pattern.exec(src)) !== null) {
      if (m.index > last) appendPlainWithAutoMath(frag, src.slice(last, m.index));
      const tok = m[0];
      if (tok.startsWith("`")) {
        frag.append(el("code", { text: tok.slice(1, -1) }));
      } else if (tok.startsWith("$$")) {
        frag.append(renderMathNode(tok.slice(2, -2), true));
      } else if (tok.startsWith("\\[")) {
        frag.append(renderMathNode(tok.slice(2, -2), true));
      } else if (tok.startsWith("\\(")) {
        frag.append(renderMathNode(tok.slice(2, -2), false));
      } else if (tok.startsWith("$")) {
        frag.append(renderMathNode(tok.slice(1, -1), false));
      } else if (tok.startsWith("**")) {
        frag.append(el("strong", {}, renderInline(tok.slice(2, -2))));
      } else if (tok.startsWith("*")) {
        frag.append(el("em", {}, renderInline(tok.slice(1, -1))));
      }
      last = pattern.lastIndex;
    }
    if (last < src.length) appendPlainWithAutoMath(frag, src.slice(last));
    return frag;
  }

  function renderMarkdown(md) {
    const wrap = el("div", { class: "sw-md" });
    let src = String(md || "").replace(/\r\n/g, "\n");
    const blocks = [];
    const stash = (node) => {
      const idx = blocks.length;
      blocks.push(node);
      return `\n@@SW_BLOCK_${idx}@@\n`;
    };

    // 0. Render DeepSeek-R1 / reasoning model <think>...</think> blocks as collapsible KaTeX accordions!
    src = src.replace(/<think>([\s\S]*?)<\/think>/gi, (_, inner) => {
      const thought = inner.trim();
      if (!thought) return "";
      const box = el("details", { class: "sw-think-box" },
        el("summary", { text: state.lang === "zh-CN" ? "🧠 模型深度思考过程（点击展开推理链）" : "🧠 Model Reasoning Process (click to expand)" }),
        renderMarkdown(thought),
      );
      return stash(box);
    });

    // 1. Stash fenced code blocks first (never parse math inside code fences)
    src = src.replace(/```([a-zA-Z0-9_-]*)\n([\s\S]*?)```/g, (_, lang, code) => {
      return stash(el("pre", { class: "sw-code-block", "data-lang": lang || "", text: code.replace(/\n$/, "") }));
    });

    // 2. Stash multi-line display math blocks ($$...$$, \[...\], \begin{align*}...\end{align*}, etc.)
    src = src.replace(/\$\$([\s\S]+?)\$\$/g, (_, tex) => stash(renderMathNode(tex, true)));
    src = src.replace(/\\\[([\s\S]+?)\\\]/g, (_, tex) => stash(renderMathNode(tex, true)));
    src = src.replace(/\\begin\{(align\*?|equation\*?|gather\*?|multline\*?|flalign\*?|eqnarray\*?)\}([\s\S]*?)\\end\{\1\}/g,
      (full) => stash(renderMathNode(full, true)));

    const lines = src.split("\n");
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
      const bMatch = trimmed.match(/^@@SW_BLOCK_(\d+)@@$/);
      if (bMatch) {
        flushLists();
        const node = blocks[Number(bMatch[1])];
        if (node) wrap.append(node);
        continue;
      }
      if (/^[-*_]{3,}$/.test(trimmed)) {
        flushLists();
        wrap.append(el("hr", { style: "border:0;border-top:1px solid var(--rule);margin:0.65rem 0;" }));
      } else if (trimmed.startsWith("### ")) {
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

  function renderLatexDocument(texSource) {
    const paper = el("div", { class: "sw-tex-paper", id: "sw-hw-rendered-doc" });
    let raw = String(texSource || "").replace(/\r\n/g, "\n").trim();
    const fence = raw.match(/^```(?:latex|tex)?\n([\s\S]*?)\n?```$/i);
    if (fence) raw = fence[1].trim();

    // Extract \title{...} from preamble or document
    const titleMatch = raw.match(/\\title\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}/);
    const bodyMatch = raw.match(/\\begin\{document\}([\s\S]*?)\\end\{document\}/);
    let body = bodyMatch ? bodyMatch[1] : raw;

    // Remove comment-only lines and trailing unescaped % comments
    body = body.split("\n").map((ln) => {
      if (/^\s*%/.test(ln)) return "";
      return ln.replace(/(?<!\\)%.*$/, "");
    }).join("\n");

    if (titleMatch && titleMatch[1].trim()) {
      paper.append(el("div", { class: "sw-tex-title" }, renderInline(titleMatch[1].trim())));
    }

    // Remove layout-only LaTeX directives
    body = body
      .replace(/\\(?:maketitle|tableofcontents|newpage|clearpage|pagebreak|noindent|smallskip|medskip|bigskip|centering)\b/g, "")
      .replace(/\\(?:vspace|hspace)\*?\{[^}]*\}/g, "")
      .replace(/\\label\{[^}]*\}/g, "");

    const tokens = [];
    const putTok = (node) => {
      const id = tokens.length;
      tokens.push(node);
      return `@@TEX_TOK_${id}@@`;
    };

    // 1. Protect display math environments & \[...\] / $$...$$ BEFORE touching prose LaTeX macros
    body = body.replace(/\\begin\{(align\*?|equation\*?|gather\*?|multline\*?|flalign\*?|eqnarray\*?)\}([\s\S]*?)\\end\{\1\}/g,
      (full) => `\n${putTok(renderMathNode(full, true))}\n`);
    body = body.replace(/\$\$([\s\S]+?)\$\$/g, (_, tex) => `\n${putTok(renderMathNode(tex, true))}\n`);
    body = body.replace(/\\\[([\s\S]+?)\\\]/g, (_, tex) => `\n${putTok(renderMathNode(tex, true))}\n`);

    // 2. Protect inline math ($...$ and \(...\)) so prose macro replacement never alters math
    const inlineMath = [];
    const putInline = (tex) => {
      const idx = inlineMath.length;
      inlineMath.push(tex);
      return `@@IMATH_${idx}@@`;
    };
    body = body.replace(/\\\(([\s\S]+?)\\\)/g, (_, tex) => putInline(tex));
    body = body.replace(/(?<!\\)\$(?!\$)((?:\\\$|[^$\n])+?)(?<!\\)\$/g, (_, tex) => putInline(tex));

    function renderTexProse(str) {
      const frag = document.createDocumentFragment();
      // Convert common LaTeX prose formatting commands outside math
      let s = String(str || "")
        .replace(/\\textbf\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}/g, "**$1**")
        .replace(/\\(?:textit|emph)\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}/g, "*$1*")
        .replace(/\\(?:underline|texttt|text)\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}/g, "$1")
        .replace(/\\quad\b|\\qquad\b/g, "  ")
        .replace(/\\,/g, " ")
        .replace(/~/g, " ")
        .replace(/\\%/g, "%")
        .replace(/\\&/g, "&")
        .replace(/\\_/g, "_")
        .replace(/\\#/g, "#")
        .replace(/\\\{/g, "{")
        .replace(/\\\}/g, "}");

      // Split on inline math placeholders and explicit line breaks \\
      const parts = s.split(/(@@IMATH_\d+@@|\\\\)/g);
      for (const part of parts) {
        if (!part) continue;
        if (part === "\\\\") {
          frag.append(el("br"));
        } else {
          const im = part.match(/^@@IMATH_(\d+)@@$/);
          if (im) {
            frag.append(renderMathNode(inlineMath[Number(im[1])], false));
          } else {
            frag.append(renderInline(part));
          }
        }
      }
      return frag;
    }

    const envLabels = {
      theorem: "定理", lemma: "引理", definition: "定义",
      proposition: "命题", corollary: "推论", remark: "注", example: "例", proof: "证明",
    };
    const envCounters = {};

    function appendTexBlocks(parent, chunk) {
      // Handle theorem/proof/list environments as block nodes
      const envRe = /\\begin\{(theorem|lemma|definition|proposition|corollary|remark|example|proof|itemize|enumerate)\}(?:\[([^\]]*)\])?([\s\S]*?)\\end\{\1\}/g;
      let cursor = 0;
      let em;
      while ((em = envRe.exec(chunk)) !== null) {
        if (em.index > cursor) appendPlainTexChunk(parent, chunk.slice(cursor, em.index));
        const envName = em[1];
        const optTitle = (em[2] || "").trim();
        const inner = em[3].trim();
        if (envName === "itemize" || envName === "enumerate") {
          const listEl = el(envName === "itemize" ? "ul" : "ol");
          const items = inner.split(/\\item(?:\[[^\]]*\])?\s*/).map(x => x.trim()).filter(Boolean);
          for (const it of items) {
            const li = el("li");
            appendPlainTexChunk(li, it, true);
            listEl.append(li);
          }
          parent.append(listEl);
        } else {
          const box = el("div", { class: `sw-tex-env env-${envName}` });
          let heading = envLabels[envName] || envName;
          if (envName !== "proof") {
            envCounters[envName] = (envCounters[envName] || 0) + 1;
            heading += ` ${envCounters[envName]}`;
          }
          if (optTitle) heading += `（${optTitle}）`;
          box.append(el("div", { class: "sw-tex-env-head" }, renderTexProse(heading)));
          appendPlainTexChunk(box, inner);
          if (envName === "proof") box.append(el("div", { class: "sw-tex-qed", text: "□" }));
          parent.append(box);
        }
        cursor = envRe.lastIndex;
      }
      if (cursor < chunk.length) appendPlainTexChunk(parent, chunk.slice(cursor));
    }

    function appendPlainTexChunk(parent, textChunk, inlineOnly = false) {
      // Split headings and display-math tokens onto their own blocks
      const normalized = String(textChunk || "")
        .replace(/\\(?:part|section|subsection|subsubsection|paragraph)\*?\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}/g,
          (full, title) => {
            const tag = full.startsWith("\\subsub") || full.startsWith("\\para") ? "H4"
              : (full.startsWith("\\subsec") ? "H3" : "H2");
            return `\n\n@@TEX_HEAD_${tag}@@${title.trim()}@@END_HEAD@@\n\n`;
          });
      const paras = normalized.split(/\n{2,}/);
      for (const rawPara of paras) {
        const para = rawPara.trim();
        if (!para) continue;
        // Split out any block tokens inside the paragraph
        const pieces = para.split(/(@@TEX_TOK_\d+@@|@@TEX_HEAD_H[234]@@[\s\S]*?@@END_HEAD@@)/g);
        for (const piece of pieces) {
          const p = piece.trim();
          if (!p) continue;
          const tm = p.match(/^@@TEX_TOK_(\d+)@@$/);
          if (tm) {
            const node = tokens[Number(tm[1])];
            if (node) parent.append(node);
            continue;
          }
          const hm = p.match(/^@@TEX_HEAD_(H[234])@@([\s\S]*?)@@END_HEAD@@$/);
          if (hm) {
            parent.append(el(hm[1].toLowerCase(), {}, renderTexProse(hm[2])));
            continue;
          }
          const cleaned = p.replace(/\n+/g, " ");
          if (inlineOnly) parent.append(renderTexProse(cleaned));
          else parent.append(el("p", {}, renderTexProse(cleaned)));
        }
      }
    }

    appendTexBlocks(paper, body);
    return paper;
  }

  function setCompiledPdfResult(cres) {
    if (state.hwCompiledPdfUrl) {
      try { URL.revokeObjectURL(state.hwCompiledPdfUrl); } catch { /* ignore */ }
      state.hwCompiledPdfUrl = null;
    }
    state.hwCompiledPdf = cres || null;
    if (cres && cres.ok && cres.pdf_base64) {
      try {
        const bin = atob(cres.pdf_base64);
        const arr = new Uint8Array(bin.length);
        for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
        const blob = new Blob([arr], { type: "application/pdf" });
        state.hwCompiledPdfUrl = URL.createObjectURL(blob);
      } catch { /* ignore */ }
    }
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

  const brandTitleEl = document.querySelector(".brand h1");
  const brandMarkEl = document.querySelector(".brand-mark");

  function applyEditionBranding() {
    const ed = state.edition;
    if (!ed) return;
    if (ed.id === "cn") {
      state.lang = "zh-CN";
      state.viewMode = "study";
      document.title = ed.brand_name;
      if (brandMarkEl) brandMarkEl.textContent = ed.brand_mark || "学";
      if (brandTitleEl) {
        brandTitleEl.replaceChildren(
          document.createTextNode("学脉 · SyllabusGuard"),
          el("span", { class: "sw-edition-badge", id: "sw-edition-badge", text: "🇨🇳 国内专门版" }),
        );
      }
      if (taglineEl) taglineEl.textContent = ed.tagline;
      const zhRadio = document.querySelector('input[name="ui-language"][value="zh-CN"]');
      if (zhRadio) zhRadio.checked = true;
    } else if (brandTitleEl && !document.getElementById("sw-edition-badge")) {
      brandTitleEl.append(el("span", { class: "sw-edition-badge", id: "sw-edition-badge", text: "🌐 Global" }));
    }
  }

  function applyViewMode() {
    const isCn = Boolean(state.edition && state.edition.hide_legacy_policy_ui);
    if (isCn) state.viewMode = "study";
    const studyOn = state.viewMode === "study";
    workbenchMount.hidden = !studyOn;
    if (legacyLayout) legacyLayout.hidden = studyOn;
    if (legacySupportBar) legacySupportBar.hidden = studyOn || isCn;
    if (legacyFooter) legacyFooter.hidden = studyOn;
    if (taglineEl) {
      taglineEl.textContent = studyOn ? ((isCn && state.edition.tagline) || T("tagline")) : originalTagline;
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
        const mm = String(Math.floor(state.pomoRemainingSec / 60)).padStart(2, "0");
        const ss = String(state.pomoRemainingSec % 60).padStart(2, "0");
        leftControls.append(el("span", { class: "sw-pomo-pill" + (state.pomoRunning ? " running" : ""), id: "sw-pomo-pill" },
          el("span", { id: "sw-pomo-clock", text: `🍅 ${mm}:${ss}` }),
          el("button", {
            class: "sw-btn small ghost", type: "button", id: "sw-pomo-toggle",
            text: state.pomoRunning ? "暂停" : "专注",
            onclick: togglePomodoroTimer,
          }),
          el("button", {
            class: "sw-btn small ghost", type: "button", id: "sw-pomo-checkin",
            disabled: state.busyPomoLog,
            title: "记录一次专注打卡并点亮学习热力图",
            text: "✓ 打卡",
            onclick: () => logPomodoroCheckin(state.pomoTotalMin),
          }),
        ));
      }
    }

    const rightControls = el("div", { class: "sw-course-controls" });
    if (studyOn) {
      const choices = getModelChoices();
      const activeChoice = currentModelChoice();
      const allVendors = [
        ...state.providers,
        { id: "custom", label: "Custom 自定义接口", models: [], default_model: "", server_configured: false, local: false },
      ];
      const activeVendorId = state.selectedModelKey === "offline"
        ? "offline"
        : (activeChoice ? activeChoice.provider_id : (allVendors.find(v => v.server_configured)?.id || "offline"));

      // Step 1: Vendor Selector (先选厂商)
      const vendorSel = el("select", {
        class: "sw-model-select",
        id: "sw-vendor-select",
        style: "max-width:175px;",
        "aria-label": "Step 1: Select AI Provider",
        onchange: (e) => {
          const vid = e.target.value;
          if (vid === "offline") {
            state.selectedModelKey = "offline";
            try { sessionStorage.setItem(SELECTED_MODEL_KEY, "offline"); } catch { /* ignore */ }
            renderAll();
            return;
          }
          const vendorChoices = choices.filter(c => c.provider_id === vid);
          if (vendorChoices.length) {
            state.selectedModelKey = vendorChoices[0].key;
            try { sessionStorage.setItem(SELECTED_MODEL_KEY, state.selectedModelKey); } catch { /* ignore */ }
            renderAll();
          } else {
            // Vendor not configured yet -> open 2-step API config wizard directly on this vendor!
            openApiHubDialog(vid);
          }
        },
      });
      for (const v of allVendors) {
        const ready = choices.some(c => c.provider_id === v.id);
        const regionTag = (state.edition && state.edition.id === "cn" && v.region === "cn") ? " [国内直连]" : "";
        vendorSel.append(el("option", {
          value: v.id,
          text: `${ready ? "✓ " : "○ "}${v.label}${regionTag}`,
          selected: activeVendorId === v.id,
        }));
      }
      vendorSel.append(el("option", {
        value: "offline",
        text: T("modelOffline"),
        selected: activeVendorId === "offline",
      }));

      // Step 2: Model Selector for the chosen vendor (再选该厂商模型)
      const vendorModels = choices.filter(c => c.provider_id === activeVendorId);
      const modelSel = el("select", {
        class: "sw-model-select",
        id: "sw-model-select",
        style: "max-width:195px;",
        "aria-label": "Step 2: Select Model",
        disabled: activeVendorId === "offline" || !vendorModels.length,
        onchange: (e) => {
          if (e.target.value === "__configure__") {
            openApiHubDialog(activeVendorId);
            return;
          }
          state.selectedModelKey = e.target.value;
          try { sessionStorage.setItem(SELECTED_MODEL_KEY, state.selectedModelKey); } catch { /* ignore */ }
          renderAll();
        },
      });
      if (activeVendorId === "offline" || !vendorModels.length) {
        modelSel.append(el("option", { value: "offline", text: activeVendorId === "offline" ? "离线" : "请先配置 Key" }));
      } else {
        for (const c of vendorModels) {
          modelSel.append(el("option", {
            value: c.key,
            text: c.model,
            selected: activeChoice && activeChoice.key === c.key,
          }));
        }
        modelSel.append(el("option", { value: "__configure__", text: "+ 自定义该厂商模型…" }));
      }

      rightControls.append(
        vendorSel,
        modelSel,
        el("button", { class: "sw-btn small", type: "button", id: "sw-api-hub-btn", text: T("apiHubBtn"), onclick: () => openApiHubDialog(activeVendorId === "offline" ? undefined : activeVendorId) }),
      );
    }

    if (!(state.edition && state.edition.hide_legacy_policy_ui)) {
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
      rightControls.append(toggleBtn);
    }

    modebarMount.replaceChildren(leftControls, rightControls);
  }

  let apiHubDialog = null;
  function openApiHubDialog(initialVendorId) {
    if (apiHubDialog) apiHubDialog.remove();
    const catalog = [
      ...state.providers,
      {
        id: "custom", label: "Custom OpenAI-Compatible API",
        base_url: "", default_model: "", models: [],
        supports_vision: true, local: false, server_configured: false,
      },
    ];
    let pickedId = (initialVendorId && catalog.some(p => p.id === initialVendorId))
      ? initialVendorId
      : (currentModelChoice()?.provider_id || (catalog[0] && catalog[0].id) || "gemini");

    const statusLine = el("p", { class: "sw-status", id: "sw-hub-status" });
    const pillRow = el("div", { class: "sw-kind-pills", style: "margin:0.5rem 0 0.75rem;" });
    const vendorSel = el("select", { class: "sw-select", id: "sw-hub-vendor" });
    const modelSel = el("select", { class: "sw-select", id: "sw-hub-model" });
    const customModelIn = el("input", { class: "sw-input", id: "sw-hub-custom-model", placeholder: "输入任意自定义模型名（如 gpt-4.1 / deepseek-reasoner）" });
    const urlIn = el("input", { class: "sw-input", id: "sw-hub-url", type: "url", placeholder: "https://api.example.com/v1" });
    const keyIn = el("input", { class: "sw-input", id: "sw-hub-key", type: "password", autocomplete: "off" });
    const vendorBadge = el("span", { class: "sw-tag" });

    function loadVendor(vid) {
      pickedId = vid;
      const p = catalog.find(x => x.id === vid) || catalog[0];
      const saved = state.customVault[p.id] || {};
      vendorSel.value = p.id;
      for (const btn of pillRow.querySelectorAll("button")) {
        btn.classList.toggle("active", btn.dataset.vid === p.id);
      }

      // Populate Step 2 models strictly for this vendor
      const presetModels = Array.from(new Set([...(p.models || []), ...(saved.model ? [saved.model] : [])]));
      modelSel.replaceChildren();
      for (const m of presetModels) {
        modelSel.append(el("option", { value: m, text: m }));
      }
      modelSel.append(el("option", { value: "__custom__", text: "✏️ 手动输入其他模型名…" }));
      const preferredModel = saved.model || p.default_model || presetModels[0] || "__custom__";
      if (presetModels.includes(preferredModel)) {
        modelSel.value = preferredModel;
        customModelIn.hidden = true;
        customModelIn.value = "";
      } else {
        modelSel.value = "__custom__";
        customModelIn.hidden = false;
        customModelIn.value = saved.model || "";
      }

      urlIn.value = saved.base_url || p.base_url || "";
      keyIn.value = saved.api_key || "";
      keyIn.placeholder = p.server_configured
        ? "服务端已配置默认 Key（留空直接使用，或填入个人 Key 覆盖）"
        : (p.local ? "Ollama 本机免 API Key" : `填入 ${p.label} API Key（仅存当前标签页内存）`);
      vendorBadge.className = p.server_configured ? "sw-tag mastered" : (saved.api_key ? "sw-tag" : "sw-tag muted");
      vendorBadge.textContent = p.server_configured
        ? `✓ 服务端已就绪 · ${p.supports_vision ? "支持识图" : "纯文本"}`
        : (saved.api_key ? "✓ 已配置个人 Key" : (p.local ? "本机运行" : "需填 API Key"));
      statusLine.textContent = "";
    }

    for (const p of catalog) {
      const ready = p.server_configured || Boolean(state.customVault[p.id] && state.customVault[p.id].api_key);
      vendorSel.append(el("option", { value: p.id, text: `${ready ? "✓ " : "○ "}${p.label}` }));
      const pill = el("button", {
        type: "button",
        class: "sw-pill",
        text: `${ready ? "✓ " : ""}${p.label}`,
        onclick: () => loadVendor(p.id),
      });
      pill.dataset.vid = p.id;
      pillRow.append(pill);
    }
    vendorSel.addEventListener("change", () => loadVendor(vendorSel.value));
    modelSel.addEventListener("change", () => {
      customModelIn.hidden = modelSel.value !== "__custom__";
      if (!customModelIn.hidden) customModelIn.focus();
    });

    function resolvedHubModel() {
      return modelSel.value === "__custom__" ? customModelIn.value.trim() : modelSel.value;
    }

    const testBtn = el("button", {
      class: "sw-btn", type: "button", id: "sw-hub-test", text: "测试连通",
      onclick: async () => {
        const p = catalog.find(x => x.id === pickedId);
        const url = urlIn.value.trim();
        const model = resolvedHubModel();
        const key = keyIn.value.trim();
        statusLine.className = "sw-status";
        statusLine.textContent = `正在测试 ${p.label} · ${model}…`;
        try {
          if (!key && p.server_configured) {
            statusLine.className = "sw-status ok";
            statusLine.textContent = `✅ ${p.label} 服务端密钥已就绪，可直接切换到模型 ${model} 使用！`;
            return;
          }
          const r = await fetch("/api/agent/test-connection", {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              "X-LLM-Base-URL": url, "X-LLM-Model": model, "X-LLM-API-Key": key,
            },
            body: JSON.stringify({ base_url: url, model, api_key: key }),
          });
          const d = await r.json().catch(() => ({}));
          if (!r.ok) throw new Error(d.detail || `HTTP ${r.status}`);
          statusLine.className = "sw-status ok";
          statusLine.textContent = `✅ ${p.label} (${d.model || model}) 连通成功 · ${d.latency_ms || 0} ms`;
        } catch (err) {
          statusLine.className = "sw-status err";
          statusLine.textContent = `❌ ${err.message}`;
        }
      },
    });

    const saveBtn = el("button", {
      class: "sw-btn primary", type: "button", id: "sw-hub-save", text: "保存并切换到该模型",
      onclick: () => {
        const p = catalog.find(x => x.id === pickedId);
        const url = urlIn.value.trim();
        const model = resolvedHubModel();
        const key = keyIn.value.trim();
        if (!model) {
          statusLine.className = "sw-status err";
          statusLine.textContent = "请先选择或输入模型名称。";
          return;
        }
        if (key || p.local || p.id === "custom" || (model && !(p.models || []).includes(model))) {
          state.customVault[p.id] = { base_url: url || p.base_url, model, api_key: key };
          try { sessionStorage.setItem(MULTI_API_KEY, JSON.stringify(state.customVault)); } catch { /* ignore */ }
        }
        if (p.server_configured || key || p.local) {
          state.selectedModelKey = `${p.id}::${model}`;
          try { sessionStorage.setItem(SELECTED_MODEL_KEY, state.selectedModelKey); } catch { /* ignore */ }
        }
        apiHubDialog.close();
        renderAll();
      },
    });

    apiHubDialog = el("dialog", { class: "modal", style: "max-width:720px;width:94vw;" },
      el("div", { class: "modal-head" },
        el("h2", { text: "🔑 配置模型与 API 接口（先选厂商 → 再选模型）" }),
        el("button", { class: "sw-btn small", type: "button", text: "✕", onclick: () => apiHubDialog.close() }),
      ),
      el("p", { class: "sw-card-sub", text: "第 1 步选择厂商，第 2 步选择该厂商的模型并填入 API Key（仅存当前标签页 sessionStorage，不写磁盘）。" }),
      pillRow,
      el("div", { class: "sw-dialog-form" },
        el("div", { style: "display:grid;grid-template-columns:1fr 1fr;gap:0.65rem;" },
          el("div", { class: "sw-field" }, el("label", { text: "第 1 步 · 选择厂商" }), vendorSel),
          el("div", { class: "sw-field" }, el("label", { text: "第 2 步 · 选择该厂商模型" }), modelSel),
        ),
        customModelIn,
        el("div", { style: "display:flex;align-items:center;justify-content:space-between;" },
          el("label", { style: "font-size:0.78rem;font-weight:600;color:var(--ink-muted);", text: "接口地址 (Base URL) 与 API Key" }),
          vendorBadge,
        ),
        urlIn,
        keyIn,
        statusLine,
        el("div", { style: "display:flex;justify-content:flex-end;gap:0.5rem;" },
          testBtn,
          el("button", { class: "sw-btn", type: "button", text: T("modalCancel"), onclick: () => apiHubDialog.close() }),
          saveBtn,
        ),
      ),
    );
    document.body.append(apiHubDialog);
    loadVendor(pickedId);
    apiHubDialog.showModal();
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
      let mat = data.material;
      let content = mat.content_text || "";
      // Check if this saved material embeds a full LaTeX document (e.g., LaTeX 校对版)
      let texFence = content.match(/```(?:latex|tex)\n([\s\S]*?)```/i);
      let hasFullTex = Boolean(texFence || content.includes("\\begin{document}"));
      let extractedTex = texFence ? texFence[1].trim() : (content.includes("\\begin{document}") ? content : "");
      let viewMode = "rendered"; // "rendered" | "raw"
      const bodySlot = el("div", { style: "max-height:58vh;overflow:auto;margin-top:0.5rem;" });
      const compileSlot = el("div");

      function renderModalBody() {
        texFence = content.match(/```(?:latex|tex)\n([\s\S]*?)```/i);
        hasFullTex = Boolean(texFence || content.includes("\\begin{document}"));
        extractedTex = texFence ? texFence[1].trim() : (content.includes("\\begin{document}") ? content : "");
        bodySlot.replaceChildren();
        if (viewMode === "raw") {
          bodySlot.append(el("pre", {
            style: "white-space:pre-wrap;font-size:0.84rem;background:var(--surface-sunken);padding:0.85rem;border-radius:8px;border:1px solid var(--rule);margin:0;",
            text: content,
          }));
        } else if (hasFullTex) {
          const summaryPart = texFence ? content.slice(0, texFence.index).trim() : "";
          if (summaryPart) {
            bodySlot.append(el("div", { class: "sw-note-view", style: "min-height:auto;padding:0.75rem 1rem;margin-bottom:0.6rem;" }, renderMarkdown(summaryPart)));
          }
          bodySlot.append(renderLatexDocument(extractedTex));
        } else {
          bodySlot.append(el("div", { class: "sw-note-view", style: "min-height:auto;padding:0.85rem 1rem;" }, renderMarkdown(content)));
        }
      }

      const btnRendered = el("button", {
        class: "sw-pill active", type: "button", text: "📖 排版渲染视图",
        onclick: () => {
          viewMode = "rendered";
          btnRendered.classList.add("active"); btnRaw.classList.remove("active");
          renderModalBody();
        },
      });
      const btnRaw = el("button", {
        class: "sw-pill", type: "button", text: "📄 原文源码",
        onclick: () => {
          viewMode = "raw";
          btnRaw.classList.add("active"); btnRendered.classList.remove("active");
          renderModalBody();
        },
      });
      const toolRow = el("div", { style: "display:flex;flex-wrap:wrap;align-items:center;gap:0.4rem;margin-top:0.45rem;" }, btnRendered, btnRaw);
      if (hasFullTex && state.localLatex && state.localLatex.tex_compiler_available) {
        const compBtn = el("button", {
          class: "sw-btn small primary", type: "button", style: "margin-left:auto;", text: "🔨 本地编译预览 PDF",
          onclick: async () => {
            compBtn.disabled = true;
            compBtn.textContent = "本地编译中…";
            try {
              const cres = await api(`/api/study/courses/${state.activeId}/handwriting/compile-pdf`, { body: { latex: extractedTex } });
              compBtn.disabled = false;
              compBtn.textContent = "🔨 重新编译 PDF";
              if (cres.ok && cres.pdf_base64) {
                const bin = atob(cres.pdf_base64);
                const arr = new Uint8Array(bin.length);
                for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
                const url = URL.createObjectURL(new Blob([arr], { type: "application/pdf" }));
                compileSlot.replaceChildren(
                  el("div", { class: "sw-feedback-banner", style: "margin-top:0.5rem;display:flex;align-items:center;justify-content:space-between;gap:0.5rem;" },
                    el("strong", { text: `✅ 本地 ${cres.compiler} 编译成功！（${(cres.pdf_bytes_len / 1024).toFixed(1)} KB · ${(cres.latency_ms / 1000).toFixed(1)}s）` }),
                    el("a", { class: "sw-btn small primary", href: url, download: `${(mat.title || "notes").replace(/[^\w\u4e00-\u9fff-]+/g, "_")}.pdf`, text: "📥 下载 PDF" }),
                  ),
                  el("div", { class: "sw-pdf-wrap" }, el("iframe", { class: "sw-pdf-frame", src: url, style: "height:440px;", title: "Compiled PDF Preview" })),
                );
              } else {
                compileSlot.replaceChildren(el("p", { class: "sw-status err", text: `编译失败：${cres.log_excerpt || "请检查源码"}` }));
              }
            } catch (err) {
              compBtn.disabled = false;
              compBtn.textContent = "🔨 本地编译预览 PDF";
              compileSlot.replaceChildren(el("p", { class: "sw-status err", text: err.message }));
            }
          },
        });
        toolRow.append(compBtn);
      }

      // Scanned textbook chapter on-demand page OCR & permanent SQLite index hydration bar!
      let ocrBar = null;
      if (mat.has_source_pdf && /\.pdf$/i.test(mat.filename || "")) {
        const pStart = mat.page_start || 1;
        const pEnd = mat.page_end || pStart;
        const defaultSpan = pStart === pEnd ? String(pStart) : `${pStart}-${Math.min(pEnd, pStart + 2)}`;
        const pIn = el("input", {
          class: "sw-input", id: "sw-mat-ocr-pages", style: "width:110px;padding:0.28rem 0.5rem;font-size:0.8rem;",
          value: defaultSpan, placeholder: `如 ${defaultSpan}`,
        });
        const modeSel = el("select", { class: "sw-select", id: "sw-mat-ocr-mode", style: "width:auto;padding:0.28rem 0.5rem;font-size:0.8rem;" },
          el("option", { value: "auto", text: "⚡ 自动(视觉+本地OCR)" }),
          el("option", { value: "local", text: "🖥️ 本地 CPU OCR" }),
        );
        const ocrBtn = el("button", {
          class: "sw-btn small primary", type: "button", id: "sw-mat-ocr-run", text: "🔍 提取本节原文与公式并入库",
          onclick: async () => {
            ocrBtn.disabled = true;
            ocrBtn.textContent = "正在提取页码原文并转 LaTeX…";
            compileSlot.replaceChildren(el("p", { class: "sw-status", text: "正在按页提取扫描教材原文并转为 KaTeX 索引…" }));
            try {
              const ores = await api(`/api/study/courses/${state.activeId}/materials/${materialId}/ocr-pages`, {
                body: { pages: pIn.value.trim(), ocr_mode: modeSel.value, ui_language: state.lang },
              });
              ocrBtn.disabled = false;
              ocrBtn.textContent = "🔍 继续提取其他页";
              mat = ores.material;
              content = mat.content_text || "";
              renderModalBody();
              compileSlot.replaceChildren(el("div", { class: "sw-feedback-banner", style: "margin-top:0.45rem;" },
                el("strong", { text: `✅ 已提取 p.${(ores.pages_extracted || []).join(",")} 原文与公式（${ores.engine} · ${(ores.latency_ms / 1000).toFixed(1)}s），已永久写入本章索引，对话与出题现在可直接引用！` }),
              ));
              if (ores.snapshot) await refreshCourses(state.activeId, ores.snapshot);
            } catch (err) {
              ocrBtn.disabled = false;
              ocrBtn.textContent = "🔍 提取本节原文与公式并入库";
              compileSlot.replaceChildren(el("p", { class: "sw-status err", text: err.message }));
            }
          },
        });
        ocrBar = el("div", {
          style: "display:flex;flex-wrap:wrap;align-items:center;gap:0.4rem;margin-top:0.5rem;padding:0.5rem 0.7rem;border-radius:8px;background:var(--surface-sunken);border:1px solid var(--rule);font-size:0.8rem;",
        },
          el("strong", { text: `📖 扫描教材即点即读（本章 p.${pStart}-${pEnd}）：` }),
          pIn, modeSel, ocrBtn,
        );
      }

      renderModalBody();
      const dlg = el("dialog", { class: "modal", style: "max-width:min(920px,94vw);" },
        el("div", { class: "modal-head" },
          el("h2", { text: `${mat.title} (${kindLabel(mat.kind)})` }),
          el("button", { class: "sw-btn small", type: "button", text: "✕", onclick: () => { dlg.close(); dlg.remove(); } }),
        ),
        toolRow,
        ocrBar,
        compileSlot,
        bodySlot,
      );
      document.body.append(dlg);
      dlg.showModal();
    } catch (err) {
      alert(err.message);
    }
  }

  async function handleSeedSample(presetId) {
    try {
      const q = new URLSearchParams({ ui_language: state.lang });
      if (typeof presetId === "string" && presetId) q.set("preset", presetId);
      const snap = await api(`/api/study/courses/sample?${q.toString()}`, { method: "POST" });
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
    state.activeQuizId = null;
    state.activePreviewId = null;
    state.prevMatId = "";
    state.prevPages = "";
    state.prevOffset = "";
    state.prevTopic = "";
    state.prevAnswers = {};
    state.prevReasons = {};
    state.prevCheckedQs = {};
    state.prevCustomQ = "";
    state.lastPreviewResult = null;
    state.mindmapData = null;
    state.mindmapCourseId = null;
    state.selectedMapNode = null;
    state.activePodcastId = null;
    state.podcastFocus = "";
    state.activePlanId = null;
    state.activeChapterReviewId = null;
    state.chapMatId = "";
    state.chapTitleDraft = "";
    state.feynmanDraft = "";
    state.lastSimExamMeta = null;
    stopPodcastSpeech();
    state.quizAnswers = {};
    state.lastQuizFeedback = null;
    state.hwResult = null;
    state.hwFile = null;
    state.hwFileB64 = null;
    state.hwMaterialId = "";
    state.hwInspect = null;
    setCompiledPdfResult(null);
    state.chatPhotos = [];
    state.chatDraft = "";
    state.chatLatexPreview = null;
    state.editingProfileDoc = false;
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
      accept: ".pdf,.pptx,.docx,.md,.markdown,.txt,.zip,.png,.jpg,.jpeg,.webp,.bmp",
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
              m.has_source_pdf ? el("button", {
                class: "sw-btn small ghost", type: "button", title: "直接转 LaTeX（免重传）", text: "✍️",
                onclick: () => {
                  state.hwMaterialId = m.material_id;
                  state.hwFile = null; state.hwFileB64 = null; state.hwInspect = null; state.hwCompiledPdf = null;
                  state.hwPages = (m.page_start && m.page_end) ? `${m.page_start}-${m.page_end}` : "all";
                  state.activeTab = "handwriting";
                  renderWorkbench();
                },
              }) : null,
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
      if (file.size > state.maxUploadMb * 1024 * 1024) {
        aggregate.skipped.push({ filename: file.name, reason: `超过 ${state.maxUploadMb} MB 限制` });
        aggregate.skipped_count += 1;
        continue;
      }
      try {
        const resp = await fetch(`/api/study/courses/${state.activeId}/materials/upload-raw`, {
          method: "POST",
          headers: {
            "Content-Type": "application/octet-stream",
            "X-Filename": encodeURIComponent(file.name),
            "X-Auto-Classify": String(autoClassify),
            "X-Auto-Split": String(state.autoSplit),
            ...(forcedKind ? { "X-Forced-Kind": forcedKind } : {}),
          },
          body: file,
        });
        const res = await resp.json().catch(() => ({}));
        if (!resp.ok) throw new Error(res.detail || `HTTP ${resp.status}`);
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

  async function addChatPhotos(files) {
    const picked = Array.from(files || []).filter(f => (f.type && f.type.startsWith("image/")) || /\.(png|jpe?g|webp|bmp)$/i.test(f.name || ""));
    if (!picked.length) return;
    const room = Math.max(0, 3 - state.chatPhotos.length);
    if (!room) {
      const st = document.getElementById("sw-chat-status");
      if (st) { st.className = "sw-status err"; st.textContent = "单次提问最多附带 3 张照片。"; }
      return;
    }
    for (const f of picked.slice(0, room)) {
      if (f.size > 20 * 1024 * 1024) continue;
      const buf = await f.arrayBuffer();
      const b64 = arrayBufferToBase64(buf);
      const mime = f.type || (/\.png$/i.test(f.name) ? "image/png" : (/\.webp$/i.test(f.name) ? "image/webp" : "image/jpeg"));
      state.chatPhotos.push({
        id: `${Date.now()}_${Math.random().toString(36).slice(2, 7)}`,
        filename: f.name || `screenshot_${state.chatPhotos.length + 1}.png`,
        size: f.size,
        dataUrl: `data:${mime};base64,${b64}`,
        base64: b64,
      });
    }
    state.chatLatexPreview = null;
    renderWorkbench();
    const st = document.getElementById("sw-chat-status");
    if (st) {
      st.className = "sw-status ok";
      st.textContent = state.lang === "zh-CN"
        ? `📷 已附带 ${state.chatPhotos.length} 张题图：点击「发送」会自动先转标准 LaTeX 再交由所选模型解答，也可先点「✨ 先转 LaTeX 预览/修改」。`
        : `📷 Attached ${state.chatPhotos.length} photo(s): Send will auto-convert to LaTeX first so any model can read it accurately.`;
    }
  }

  async function previewChatPhotosToLatex() {
    if (!state.chatPhotos.length || state.busyPhotoOcr || state.busyChat || !state.activeId) return;
    state.busyPhotoOcr = true;
    renderWorkbench();
    const st = document.getElementById("sw-chat-status");
    if (st) { st.className = "sw-status"; st.textContent = "📷 正在将照片转为标准 LaTeX，请稍候…"; }
    try {
      const res = await api(`/api/study/courses/${state.activeId}/photo/to-latex`, {
        body: {
          photos: state.chatPhotos.map(p => ({ filename: p.filename, content_base64: p.base64 })),
          ocr_mode: state.chatPhotoOcrMode,
          ui_language: state.lang,
        },
      });
      state.busyPhotoOcr = false;
      state.chatLatexPreview = res;
      const prefix = state.chatDraft.trim();
      const block = `> 📷 照片转 LaTeX（${(res.filenames || []).join("、")} · ${res.engine}）\n\n${res.latex_markdown}`;
      state.chatDraft = prefix ? `${prefix}\n\n${block}` : `请结合下面照片转成的 LaTeX 题目/步骤，一步步引导我：\n\n${block}`;
      state.chatPhotos = [];
      renderWorkbench();
      const box = document.getElementById("sw-chat-input");
      if (box) { box.value = state.chatDraft; box.focus(); }
      const st2 = document.getElementById("sw-chat-status");
      if (st2) {
        st2.className = "sw-status ok";
        st2.textContent = `✅ 照片已转为 LaTeX（${res.engine} · ${(res.latency_ms / 1000).toFixed(1)}s），已填入输入框，检查无误后可直接发给任意模型！`;
      }
    } catch (err) {
      state.busyPhotoOcr = false;
      renderWorkbench();
      const st2 = document.getElementById("sw-chat-status");
      if (st2) { st2.className = "sw-status err"; st2.textContent = err.message; }
    }
  }

  function openCitationPopover(src) {
    const dlg = el("dialog", { class: "modal", style: "max-width:min(680px,92vw);" },
      el("div", { class: "modal-head" },
        el("h2", { text: `📚 原文溯源核查 · ${src.label || src.title || "课程资料"}` }),
        el("button", { class: "sw-btn small", type: "button", text: "✕", onclick: () => { dlg.close(); dlg.remove(); } }),
      ),
      el("p", { class: "sw-card-sub", style: "margin:0.35rem 0 0.6rem;", text: "以下为 AI 回答时实际检索到的上传资料原文片段（用于核实定义、公式与页码，防止模型幻觉）：" }),
      el("div", { class: "sw-note-view", style: "min-height:auto;max-height:48vh;overflow:auto;padding:0.85rem 1rem;" },
        renderMarkdown(src.excerpt || "（未缓存摘录片段，请点击下方查看整份资料原文）"),
      ),
      el("div", { style: "display:flex;justify-content:flex-end;gap:0.5rem;margin-top:0.75rem;" },
        src.material_id ? el("button", {
          class: "sw-btn primary", type: "button", text: "📖 查看整份资料原文",
          onclick: () => { dlg.close(); dlg.remove(); openMaterialPreview(src.material_id); },
        }) : null,
        el("button", { class: "sw-btn", type: "button", text: "关闭", onclick: () => { dlg.close(); dlg.remove(); } }),
      ),
    );
    document.body.append(dlg);
    dlg.showModal();
  }

  async function downloadAnkiDeck(source = "all") {
    if (!state.activeId) return;
    try {
      const res = await api(`/api/study/courses/${state.activeId}/export/anki?source=${encodeURIComponent(source)}`);
      if (!res.card_count) {
        alert("当前课程还没有可导出的错题、Mock 小测或笔记要点，先记录一条错题或生成笔记/小测即可导出 Anki 闪卡！");
        return;
      }
      // UTF-8 BOM guarantees Chinese characters open cleanly in Anki Desktop & Excel/WPS!
      const blob = new Blob(["\uFEFF" + res.tsv_content], { type: "text/tab-separated-values;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = el("a", { href: url, download: res.filename || "anki_cards.tsv" });
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);

      const dlg = el("dialog", { class: "modal", style: "max-width:min(720px,92vw);" },
        el("div", { class: "modal-head" },
          el("h2", { text: `🃏 已导出 ${res.card_count} 张 Anki 原生公式闪卡` }),
          el("button", { class: "sw-btn small", type: "button", text: "✕", onclick: () => { dlg.close(); dlg.remove(); } }),
        ),
        el("p", { class: "sw-card-sub", style: "margin:0.35rem 0 0.65rem;", text: `文件 ${res.filename} 已开始下载！所有公式已自动转为 Anki 原生 MathJax（\\(...\\) / \\[...\\]），打开 Anki → 文件 → 导入 选择该 TSV 即可零乱码直接背诵。` }),
        el("div", { style: "max-height:46vh;overflow:auto;display:grid;gap:0.5rem;" },
          ...(res.preview_cards || []).slice(0, 6).map((c, idx) => el("div", {
            style: "padding:0.6rem 0.8rem;border-radius:8px;border:1px solid var(--rule);background:var(--surface-sunken);font-size:0.84rem;",
          },
            el("div", { style: "display:flex;justify-content:space-between;gap:0.4rem;margin-bottom:0.25rem;" },
              el("strong", { text: `卡片 #${idx + 1} · ${c.kind}` }),
              el("span", { class: "sw-tag muted", text: c.tags }),
            ),
            el("div", {}, el("strong", { text: "正面：" }), renderInline(c.front)),
            el("div", { style: "margin-top:0.25rem;color:var(--ink-muted);" }, el("strong", { text: "背面：" }), renderInline(c.back)),
          )),
        ),
      );
      document.body.append(dlg);
      dlg.showModal();
    } catch (err) {
      alert(err.message);
    }
  }

  function buildChatTab() {
    const snap = state.snapshot;
    const summary = snap.summary;
    const modelName = activeModelLabel();
    const container = el("div", {
      ondragover: (e) => {
        if (e.dataTransfer && Array.from(e.dataTransfer.types || []).includes("Files")) {
          e.preventDefault();
          container.classList.add("sw-chat-drop-active");
        }
      },
      ondragleave: () => container.classList.remove("sw-chat-drop-active"),
      ondrop: async (e) => {
        container.classList.remove("sw-chat-drop-active");
        const files = e.dataTransfer && e.dataTransfer.files;
        if (files && files.length) {
          const imgs = Array.from(files).filter(f => (f.type && f.type.startsWith("image/")) || /\.(png|jpe?g|webp|bmp)$/i.test(f.name || ""));
          if (imgs.length) {
            e.preventDefault();
            await addChatPhotos(imgs);
          }
        }
      },
    });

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

    // Research-backed anti-hallucination toggle & Socratic vs Strict-Examiner mode switcher!
    const stylePills = el("div", { style: "display:flex;flex-wrap:wrap;gap:0.3rem;align-items:center;" },
      el("button", {
        type: "button", id: "sw-style-socratic",
        class: "sw-pill" + (state.coachStyle === "socratic" ? " active" : ""),
        text: "💡 苏格拉底引导",
        onclick: () => { state.coachStyle = "socratic"; renderWorkbench(); },
      }),
      el("button", {
        type: "button", id: "sw-style-examiner",
        class: "sw-pill" + (state.coachStyle === "examiner" ? " active" : ""),
        text: "🎯 严厉考官踩点抽考",
        title: "无废话、按期末/考研阅卷踩分点严查前提与专有名词",
        onclick: () => { state.coachStyle = "examiner"; renderWorkbench(); },
      }),
    );
    const strictCb = el("input", {
      type: "checkbox", id: "sw-strict-grounded", checked: state.strictGrounded,
      onchange: (e) => { state.strictGrounded = Boolean(e.target.checked); },
    });
    container.append(el("div", { class: "sw-chat-controls", id: "sw-chat-modebar" },
      stylePills,
      el("label", { class: "sw-split-toggle", style: "margin:0;", title: "开启后严格仅基于已上传资料回答，资料未提及部分强制标红提醒，防止模型幻觉" },
        strictCb,
        el("span", { text: "🔒 严守上传资料（防幻觉 · 点击下方引用可溯源原文）" }),
      ),
    ));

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
          msg.append(renderMarkdown(turn.content));
        } else {
          msg.append(renderMarkdown(turn.content));
          const refs = el("div", { class: "sw-msg-refs" });
          for (const src of (turn.cited_sources || [])) {
            refs.append(el("button", {
              type: "button",
              class: "sw-tag sw-cite-btn",
              title: "点击核查上传资料原文摘录（防幻觉溯源）",
              text: `📚 ${src.label}`,
              onclick: () => openCitationPopover(src),
            }));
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
          state.chatDraft = T(qk);
          const box = document.getElementById("sw-chat-input");
          if (box) { box.value = T(qk); box.focus(); }
        },
      }));
    }
    container.append(quickRow);

    const statusLine = el("p", { class: "sw-status", id: "sw-chat-status", style: "padding:0 1.15rem;" });
    container.append(statusLine);

    // Live Photo Tray (shows attached thumbnails + "先转 LaTeX 再问" mode & preview button)
    if (state.chatPhotos.length) {
      const thumbs = el("div", { class: "sw-photo-thumbs" });
      for (const ph of state.chatPhotos) {
        thumbs.append(el("div", { class: "sw-photo-chip" },
          el("img", { class: "sw-photo-thumb", src: ph.dataUrl, alt: ph.filename }),
          el("span", { text: `${ph.filename.slice(0, 22)} (${(ph.size / 1024).toFixed(0)} KB)` }),
          el("button", {
            type: "button", class: "sw-btn danger", text: "✕",
            onclick: () => {
              state.chatPhotos = state.chatPhotos.filter(x => x.id !== ph.id);
              renderWorkbench();
            },
          }),
        ));
      }
      const ocrModeSel = el("select", {
        class: "sw-select", id: "sw-chat-ocr-mode", style: "width:auto;padding:0.28rem 0.5rem;font-size:0.78rem;",
        onchange: (e) => { state.chatPhotoOcrMode = e.target.value; },
      },
        el("option", { value: "auto", text: "⚡ 自动转 LaTeX（视觉+本地OCR）", selected: state.chatPhotoOcrMode === "auto" }),
        el("option", { value: "local", text: "🖥️ 仅本地 CPU OCR 转 LaTeX（零API/离线）", selected: state.chatPhotoOcrMode === "local" }),
        el("option", { value: "cloud", text: "☁️ 仅云端视觉高精度转 LaTeX", selected: state.chatPhotoOcrMode === "cloud" }),
      );
      const previewBtn = el("button", {
        type: "button", class: "sw-btn small", id: "sw-chat-photo-to-latex",
        disabled: state.busyPhotoOcr || state.busyChat,
        text: state.busyPhotoOcr ? "正在转 LaTeX…" : "✨ 先转 LaTeX 预览/修改",
        onclick: previewChatPhotosToLatex,
      });
      container.append(el("div", { class: "sw-photo-tray", id: "sw-chat-photo-tray" },
        thumbs,
        el("div", { class: "sw-photo-bar" },
          el("span", { text: "🔁 自动「先转标准 LaTeX → 再交给所选模型」（DeepSeek 等不支持识图模型也能精准读题）" }),
          ocrModeSel,
          previewBtn,
        ),
      ));
    }

    // Live KaTeX Preview card when user clicked "✨ 先转 LaTeX 预览/修改"
    if (state.chatLatexPreview) {
      const lp = state.chatLatexPreview;
      container.append(el("div", { class: "sw-chat-latex-preview", id: "sw-chat-latex-preview" },
        el("div", { style: "display:flex;align-items:center;justify-content:space-between;gap:0.4rem;margin-bottom:0.35rem;" },
          el("strong", { style: "font-size:0.82rem;color:var(--accent);", text: `📷 照片已转 LaTeX 预览（${lp.engine} · ${(lp.latency_ms / 1000).toFixed(1)}s）— 下方输入框可自由修改后发送` }),
          el("button", {
            type: "button", class: "sw-btn small ghost", text: "收起预览",
            onclick: () => { state.chatLatexPreview = null; renderWorkbench(); },
          }),
        ),
        renderMarkdown(lp.latex_markdown),
      ));
    }

    const photoInput = el("input", {
      type: "file",
      id: "sw-chat-photo-input",
      accept: "image/*",
      multiple: true,
      style: "display:none",
      onchange: async (e) => {
        if (e.target.files && e.target.files.length) {
          await addChatPhotos(e.target.files);
          photoInput.value = "";
        }
      },
    });
    const photoBtn = el("button", {
      class: "sw-btn",
      type: "button",
      id: "sw-chat-photo-btn",
      title: "拍照或上传题目/板书/手写草稿照片（也支持直接拖入或 Ctrl+V 粘贴截图），自动先转 LaTeX 再提问",
      disabled: state.busyChat || state.busyPhotoOcr,
      text: state.chatPhotos.length ? `📷 题图 (${state.chatPhotos.length})` : "📷 传题图",
      onclick: () => photoInput.click(),
    });

    const textarea = el("textarea", {
      class: "sw-textarea",
      id: "sw-chat-input",
      placeholder: T("chatPlaceholder"),
      rows: "2",
      oninput: (e) => { state.chatDraft = e.target.value; },
      onpaste: async (e) => {
        const items = e.clipboardData && e.clipboardData.items ? Array.from(e.clipboardData.items) : [];
        const imgFiles = items.filter(it => it.type && it.type.startsWith("image/")).map(it => it.getAsFile()).filter(Boolean);
        if (imgFiles.length) {
          e.preventDefault();
          await addChatPhotos(imgFiles);
        }
      },
      onkeydown: (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
          e.preventDefault();
          sendMessage(textarea, statusLine);
        }
      },
    });
    textarea.value = state.chatDraft || "";

    const hasPhotos = state.chatPhotos.length > 0;
    const sendBtn = el("button", {
      class: "sw-btn primary",
      type: "button",
      id: "sw-chat-send",
      disabled: state.busyChat || state.busyPhotoOcr,
      text: state.busyChat
        ? (hasPhotos ? "📷 转 LaTeX 并思考中…" : T("chatSending"))
        : (hasPhotos ? "📷 转 LaTeX 并发送" : T("chatSend")),
      onclick: () => sendMessage(textarea, statusLine),
    });

    container.append(photoInput, el("div", { class: "sw-composer" }, photoBtn, textarea, sendBtn));

    setTimeout(() => {
      const box = document.getElementById("sw-chat-log");
      if (box) box.scrollTop = box.scrollHeight;
    }, 0);
    return container;
  }

  async function sendMessage(textarea, statusLine) {
    if (state.busyChat || state.busyPhotoOcr || !state.activeId) return;
    const msg = textarea.value.trim();
    const attachedPhotos = state.chatPhotos.slice();
    if (!msg && !attachedPhotos.length) return;
    state.busyChat = true;
    state.chatDraft = "";
    state.chatLatexPreview = null;
    textarea.value = "";
    renderWorkbench();
    const st = document.getElementById("sw-chat-status");
    if (st) {
      st.className = "sw-status";
      st.textContent = attachedPhotos.length
        ? "📷 第 1 步：正在将照片转为标准 LaTeX → 第 2 步：发送给当前模型苏格拉底解答…"
        : T("chatSending");
    }
    try {
      const payload = {
        message: msg,
        ui_language: state.lang,
        focus_record_id: state.focusRecord ? state.focusRecord.record_id : undefined,
        strict_grounded: Boolean(state.strictGrounded),
        coach_style: state.coachStyle || "socratic",
        ...selectedModelFields(),
      };
      if (attachedPhotos.length) {
        payload.photos = attachedPhotos.map(p => ({ filename: p.filename, content_base64: p.base64 }));
        payload.photo_ocr_mode = state.chatPhotoOcrMode;
      }
      const res = await api(`/api/study/courses/${state.activeId}/chat`, { body: payload });
      state.busyChat = false;
      state.chatPhotos = [];
      state.focusRecord = null;
      await refreshCourses(state.activeId, res.snapshot);
      if (res.fallback_reason) {
        const st2 = document.getElementById("sw-chat-status");
        if (st2) { st2.className = "sw-status err"; st2.textContent = res.fallback_reason; }
      } else if (res.photo_transcription) {
        const pt = res.photo_transcription;
        const st2 = document.getElementById("sw-chat-status");
        if (st2) {
          st2.className = "sw-status ok";
          st2.textContent = `✅ 照片已先转标准 LaTeX（${pt.engine} · ${(pt.latency_ms / 1000).toFixed(1)}s），并已交给当前模型解答！`;
        }
      }
    } catch (err) {
      state.busyChat = false;
      state.chatDraft = msg;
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
    const dueRecs = (snap.records || []).filter(r => r.is_due);
    const openRecs = (snap.records || []).filter(r => r.status !== "mastered");
    const recExportSlot = el("div");

    if (openRecs.length) {
      const drillBtn = el("button", {
        class: "sw-btn small primary", type: "button", id: "sw-rec-drill-quiz",
        text: "🎯 针对错题生成变式小测",
        onclick: async () => {
          state.activeTab = "quiz";
          state.busyQuiz = true;
          state.lastQuizFeedback = null;
          renderWorkbench();
          try {
            const res = await api(`/api/study/courses/${state.activeId}/quizzes/generate`, {
              body: { count: Math.min(5, Math.max(3, openRecs.length)), difficulty: "medium", mistakes_only: true, ui_language: state.lang, ...selectedModelFields() },
            });
            state.busyQuiz = false;
            state.activeQuizId = res.quiz.quiz_id;
            state.quizAnswers = {};
            await refreshCourses(state.activeId, res.snapshot);
          } catch (err) {
            state.busyQuiz = false;
            renderWorkbench();
            const st = document.getElementById("sw-quiz-status");
            if (st) { st.className = "sw-status err"; st.textContent = err.message; }
          }
        },
      });
      const exportMistakePdfBtn = (state.localLatex && state.localLatex.tex_compiler_available) ? el("button", {
        class: "sw-btn small", type: "button", id: "sw-rec-export-pdf", text: "🖨️ 导出错题本 A4 PDF",
        onclick: async () => {
          exportMistakePdfBtn.disabled = true;
          exportMistakePdfBtn.textContent = "编译 A4 错题本中…";
          try {
            const mdLines = [`# ${snap.course.title} · 个人错题复盘本`, `> 未攻克/复盘中 ${openRecs.length} 条（今日艾宾浩斯到期 ${dueRecs.length} 条）`, ""];
            for (let i = 0; i < openRecs.length; i++) {
              const r = openRecs[i];
              mdLines.push(`## ${i + 1}. ${r.title}${r.problem_ref ? " " + r.problem_ref : ""} · ${r.topic}`);
              mdLines.push(`- **艾宾浩斯状态**：${r.ebbinghaus_stage || r.status}`);
              mdLines.push(`- **错题详情**：${r.mistake_summary}`);
              if (r.root_cause) mdLines.push(`- **错因分析**：${r.root_cause}`);
              if (r.correction_note) mdLines.push(`- **订正与避坑**：${r.correction_note}`);
              mdLines.push("");
            }
            const cres = await api(`/api/study/courses/${state.activeId}/export/pdf`, {
              body: { title: `${snap.course.title} 个人错题复盘本`, markdown: mdLines.join("\n") },
            });
            exportMistakePdfBtn.disabled = false;
            exportMistakePdfBtn.textContent = "🖨️ 导出错题本 A4 PDF";
            if (cres.ok && cres.pdf_base64) {
              const bin = atob(cres.pdf_base64);
              const arr = new Uint8Array(bin.length);
              for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
              const url = URL.createObjectURL(new Blob([arr], { type: "application/pdf" }));
              recExportSlot.replaceChildren(
                el("div", { class: "sw-feedback-banner", style: "display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:0.5rem;" },
                  el("strong", { text: `✅ A4 错题本 PDF 编译成功！（${cres.compiler} · ${(cres.pdf_bytes_len / 1024).toFixed(1)} KB · ${(cres.latency_ms / 1000).toFixed(1)}s）` }),
                  el("div", { style: "display:flex;gap:0.35rem;" },
                    el("a", { class: "sw-btn small", href: url, target: "_blank", rel: "noopener", text: "↗ 预览 PDF" }),
                    el("a", { class: "sw-btn small primary", href: url, download: `${snap.course.title}_错题本A4.pdf`, text: "📥 下载 A4 PDF" }),
                  ),
                ),
              );
            } else {
              recExportSlot.replaceChildren(el("p", { class: "sw-status err", text: cres.log_excerpt || "编译失败" }));
            }
          } catch (err) {
            exportMistakePdfBtn.disabled = false;
            exportMistakePdfBtn.textContent = "🖨️ 导出错题本 A4 PDF";
            recExportSlot.replaceChildren(el("p", { class: "sw-status err", text: err.message }));
          }
        },
      }) : null;
      const ankiMistakeBtn = el("button", {
        class: "sw-btn small", type: "button", id: "sw-rec-export-anki", text: "🃏 导出 Anki 闪卡",
        onclick: () => downloadAnkiDeck("mistakes"),
      });
      body.append(
        el("div", { class: "sw-due-banner", id: "sw-ebbinghaus-banner" },
          el("span", {},
            el("strong", { text: `🔔 艾宾浩斯记忆曲线：今日到期复盘 ${dueRecs.length} 题` }),
            `（共 ${openRecs.length} 题未完全攻克，建议 1/3/7/14 天规律过关）`,
          ),
          el("div", { style: "display:flex;flex-wrap:wrap;gap:0.35rem;" }, drillBtn, ankiMistakeBtn, exportMistakePdfBtn),
        ),
        recExportSlot,
      );
    }

    // One-click Photo -> Clean Mistake Capture (去手写杂迹 + 还原干净 LaTeX 原题 + 自动拆解错因与订正!)
    const photoMistakeStatus = el("p", { class: "sw-status", id: "sw-photo-mistake-status" });
    const photoMistakeInput = el("input", {
      type: "file", id: "sw-rec-photo-input", accept: "image/*", style: "display:none",
      onchange: async (e) => {
        const file = e.target.files && e.target.files[0];
        if (!file || state.busyPhotoMistake) return;
        photoMistakeInput.value = "";
        state.busyPhotoMistake = true;
        renderWorkbench();
        const st = document.getElementById("sw-photo-mistake-status");
        if (st) { st.className = "sw-status"; st.textContent = "📷 正在识别错题照片 → 去手写杂迹还原干净 LaTeX 原题 → 自动归类错因并入库…"; }
        try {
          const buf = await file.arrayBuffer();
          const b64 = arrayBufferToBase64(buf);
          const res = await api(`/api/study/courses/${state.activeId}/records/from-photo`, {
            body: {
              photo: { filename: file.name, content_base64: b64 },
              ocr_mode: "auto",
              kind: "homework",
              auto_save: true,
              ui_language: state.lang,
              ...selectedModelFields(),
            },
          });
          state.busyPhotoMistake = false;
          await refreshCourses(state.activeId, res.snapshot);
          const st2 = document.getElementById("sw-photo-mistake-status");
          if (st2) {
            st2.className = "sw-status ok";
            st2.textContent = `✅ 拍错题入库成功！（引擎：${res.photo_transcription.engine} · ${(res.latency_ms / 1000).toFixed(1)}s）已自动还原干净原题 LaTeX、定位知识点「${res.draft.topic}」并排入艾宾浩斯复盘计划！`;
          }
        } catch (err) {
          state.busyPhotoMistake = false;
          renderWorkbench();
          const st2 = document.getElementById("sw-photo-mistake-status");
          if (st2) { st2.className = "sw-status err"; st2.textContent = err.message; }
        }
      },
    });
    body.append(
      photoMistakeInput,
      el("div", { class: "sw-photo-mistake-bar", id: "sw-rec-photo-box" },
        el("div", {},
          el("strong", { text: "📷 拍错题一键入库（拒绝手抄 10 分钟！）" }),
          el("div", { style: "font-size:0.78rem;color:var(--ink-muted);margin-top:0.15rem;", text: "上传作业本/雨课堂/学习通错题照片 → 自动去红笔与乱涂杂迹、还原干净 LaTeX 原题并归类错因与订正思路。" }),
        ),
        el("button", {
          class: "sw-btn primary small", type: "button", id: "sw-rec-photo-btn",
          disabled: state.busyPhotoMistake,
          text: state.busyPhotoMistake ? "正在识别并自动录错题…" : "📷 上传错题照片一键录错题",
          onclick: () => photoMistakeInput.click(),
        }),
      ),
      photoMistakeStatus,
    );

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
            el("div", { style: "display:flex;flex-wrap:wrap;gap:0.3rem;align-items:center;" },
              r.ebbinghaus_stage ? el("span", { class: "sw-tag " + (r.is_due ? "open" : "muted"), text: (r.is_due ? "🔔 " : "") + r.ebbinghaus_stage }) : null,
              el("span", { class: `sw-tag ${r.status}`, text: statusLabel(r.status) }),
            ),
          ),
          el("p", { style: "margin:0.35rem 0;font-size:0.9rem;" }, renderInline(r.mistake_summary || "")),
          r.root_cause ? el("p", { class: "sw-card-sub" }, (state.lang === "zh-CN" ? "错因：" : "Root cause: "), renderInline(r.root_cause)) : null,
          r.correction_note ? el("p", { class: "sw-card-sub", style: "color:var(--ink);" }, (state.lang === "zh-CN" ? "订正思路：" : "Fix: "), renderInline(r.correction_note)) : null,
          el("div", { class: "sw-record-actions" },
            el("button", { class: "sw-btn small primary", type: "button", text: "💬 " + T("reviewWithTutor"), onclick: () => startMistakeReview(r) }),
            r.status !== "mastered" ? el("button", {
              class: "sw-btn small", type: "button", text: "✅ 已记住（推入下轮间隔）",
              onclick: async () => {
                const res = await api(`/api/study/courses/${state.activeId}/records/${r.record_id}/review`, { body: { remembered: true } });
                await refreshCourses(state.activeId, res.snapshot);
              },
            }) : null,
            r.status !== "open" ? el("button", {
              class: "sw-btn small ghost", type: "button", text: "🔁 忘掉了（重置今日）",
              onclick: async () => {
                const res = await api(`/api/study/courses/${state.activeId}/records/${r.record_id}/review`, { body: { remembered: false } });
                await refreshCourses(state.activeId, res.snapshot);
              },
            }) : null,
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

    // Exam Countdown Sprint Plan & A4 Cheat Sheet Panel (期末突击冲刺 + 考前 A4 速背卡)
    const examNameIn = el("input", { class: "sw-input", id: "sw-sprint-exam", style: "flex:1;min-width:140px;", value: "期末考试", placeholder: "考试名称（如：期中/期末/考研408）" });
    const daysIn = el("input", { class: "sw-input", id: "sw-sprint-days", type: "number", min: "1", max: "60", value: "7", style: "width:76px;" });
    const hoursIn = el("input", { class: "sw-input", id: "sw-sprint-hours", type: "number", min: "1", max: "14", value: "3", style: "width:76px;" });
    const sprintBtn = el("button", {
      class: "sw-btn primary", type: "button", id: "sw-sprint-gen",
      disabled: state.busySprint || state.busyNote,
      text: state.busySprint ? "正在生成冲刺排期与速背卡…" : "🔥 一键生成期末冲刺 & 考前速背卡",
      onclick: async () => {
        state.busySprint = true;
        renderWorkbench();
        try {
          const res = await api(`/api/study/courses/${state.activeId}/sprint-plan`, {
            body: {
              exam_name: examNameIn.value.trim() || "期末考试",
              days_left: Number(daysIn.value) || 7,
              daily_hours: Number(hoursIn.value) || 3,
              ui_language: state.lang,
              ...selectedModelFields(),
            },
          });
          state.busySprint = false;
          state.activeNoteId = res.note.note_id;
          state.editingNote = false;
          state.notePdfExport = null;
          await refreshCourses(state.activeId, res.snapshot);
          const st = document.getElementById("sw-note-status");
          if (st) { st.className = "sw-status ok"; st.textContent = "✅ 已生成专属期末冲刺排期与考前 A4 速背卡，点击下方「🖨️ 编译可打印 A4 PDF」即可一键出打印版！"; }
        } catch (err) {
          state.busySprint = false;
          renderWorkbench();
          const st = document.getElementById("sw-note-status");
          if (st) { st.className = "sw-status err"; st.textContent = err.message; }
        }
      },
    });
    body.append(el("div", { class: "sw-sprint-box", id: "sw-sprint-panel" },
      el("div", { style: "font-weight:700;font-size:0.9rem;" }, "🔥 期末/考研倒计时冲刺与 A4 速背卡（整合全部教材章节 + 老师重点 + 艾宾浩斯错题）"),
      el("div", { class: "sw-note-toolbar", style: "margin:0;" },
        examNameIn,
        el("span", { style: "font-size:0.8rem;color:var(--ink-muted);", text: "倒计时(天):" }), daysIn,
        el("span", { style: "font-size:0.8rem;color:var(--ink-muted);", text: "每天(小时):" }), hoursIn,
        sprintBtn,
      ),
    ));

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
            body: { focus: focusInput.value.trim() || undefined, ui_language: state.lang, ...selectedModelFields() },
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
          class: "sw-btn small",
          type: "button",
          id: "sw-note-export-anki",
          text: "🃏 导出 Anki 闪卡",
          onclick: () => downloadAnkiDeck("all"),
        }),
        el("button", {
          class: "sw-btn small",
          type: "button",
          id: "sw-note-open-overleaf",
          text: "🟢 在 Overleaf 打开",
          onclick: () => openInOverleaf(current.title, current.markdown),
        }),
        (state.localLatex && state.localLatex.tex_compiler_available) ? el("button", {
          class: "sw-btn small primary",
          type: "button",
          id: "sw-note-export-pdf",
          disabled: state.busyNotePdf,
          text: state.busyNotePdf ? "编译 A4 PDF 中…" : "🖨️ 编译可打印 A4 PDF",
          onclick: async () => {
            state.busyNotePdf = true;
            renderWorkbench();
            try {
              const cres = await api(`/api/study/courses/${state.activeId}/export/pdf`, {
                body: { title: current.title, markdown: current.markdown },
              });
              state.busyNotePdf = false;
              let url = null;
              if (cres.ok && cres.pdf_base64) {
                const bin = atob(cres.pdf_base64);
                const arr = new Uint8Array(bin.length);
                for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
                url = URL.createObjectURL(new Blob([arr], { type: "application/pdf" }));
              }
              state.notePdfExport = { noteId: current.note_id, ...cres, url };
              renderWorkbench();
            } catch (err) {
              state.busyNotePdf = false;
              renderWorkbench();
              const st = document.getElementById("sw-note-status");
              if (st) { st.className = "sw-status err"; st.textContent = err.message; }
            }
          },
        }) : null,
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

    if (state.notePdfExport && state.notePdfExport.noteId === current.note_id) {
      const np = state.notePdfExport;
      body.append(
        el("div", {
          id: "sw-note-pdf-result",
          class: np.ok ? "sw-feedback-banner" : "sw-batch-report",
          style: "display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:0.5rem;",
        },
          el("strong", {
            text: np.ok
              ? `✅ 可打印 A4 中文+公式 PDF 编译完成！（${np.compiler} · ${(np.pdf_bytes_len / 1024).toFixed(1)} KB · ${(np.latency_ms / 1000).toFixed(1)}s）`
              : `⚠️ PDF 编译提示：${np.log_excerpt || "请检查公式格式"}`,
          }),
          np.ok && np.url ? el("div", { style: "display:flex;gap:0.35rem;" },
            el("a", { class: "sw-btn small", href: np.url, target: "_blank", rel: "noopener", text: "↗ 新窗口预览" }),
            el("a", { class: "sw-btn small primary", id: "sw-note-download-pdf", href: np.url, download: `${current.title.replace(/[^\w\u4e00-\u9fff-]+/g, "_")}_A4.pdf`, text: "📥 下载 A4 PDF" }),
            el("button", { class: "sw-btn small ghost", type: "button", text: "收起", onclick: () => { state.notePdfExport = null; renderWorkbench(); } }),
          ) : null,
        ),
        np.ok && np.url ? el("div", { class: "sw-pdf-wrap" },
          el("iframe", { class: "sw-pdf-frame", id: "sw-note-pdf-frame", src: np.url, style: "height:480px;", title: "Printable A4 Study Sheet PDF" }),
        ) : null,
      );
    }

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

  // =========================================================================
  // Tab: Mock Quiz + Closed-Loop Feedback
  // =========================================================================

  function buildQuizTab() {
    const snap = state.snapshot;
    const quizzes = snap.quizzes || [];
    const body = el("div", { class: "sw-card-body" });
    const statusLine = el("p", { class: "sw-status", id: "sw-quiz-status" });

    const focusIn = el("input", {
      class: "sw-input", id: "sw-quiz-focus",
      placeholder: state.lang === "zh-CN" ? "可选出题范围（如：强凸与次梯度 / 留空自动针对个人薄弱点出题）" : "Optional focus (blank targets your weak points)",
    });
    const countSel = el("select", { class: "sw-select", id: "sw-quiz-count", style: "width:auto;" },
      el("option", { value: "3", text: "3 题" }),
      el("option", { value: "5", text: "5 题", selected: true }),
      el("option", { value: "8", text: "8 题" }),
    );
    const diffSel = el("select", { class: "sw-select", id: "sw-quiz-diff", style: "width:auto;" },
      el("option", { value: "easy", text: "基础" }),
      el("option", { value: "medium", text: "适中", selected: true }),
      el("option", { value: "hard", text: "挑战" }),
    );
    const runQuizGen = async (mistakesOnly) => {
      state.busyQuiz = true;
      state.lastQuizFeedback = null;
      renderWorkbench();
      try {
        const res = await api(`/api/study/courses/${state.activeId}/quizzes/generate`, {
          body: {
            count: Number(countSel.value) || 5,
            focus: focusIn.value.trim() || undefined,
            difficulty: diffSel.value,
            mistakes_only: Boolean(mistakesOnly),
            ui_language: state.lang,
            ...selectedModelFields(),
          },
        });
        state.busyQuiz = false;
        state.activeQuizId = res.quiz.quiz_id;
        state.quizAnswers = {};
        await refreshCourses(state.activeId, res.snapshot);
      } catch (err) {
        state.busyQuiz = false;
        renderWorkbench();
        const st = document.getElementById("sw-quiz-status");
        if (st) { st.className = "sw-status err"; st.textContent = err.message; }
      }
    };
    const genBtn = el("button", {
      class: "sw-btn primary", type: "button", id: "sw-quiz-gen",
      disabled: state.busyQuiz,
      text: state.busyQuiz ? "正在出题…" : "✨ 生成 Mock 小测",
      onclick: () => runQuizGen(false),
    });
    const drillMistakesBtn = el("button", {
      class: "sw-btn", type: "button", id: "sw-quiz-mistakes-gen",
      disabled: state.busyQuiz,
      text: "🎯 专攻错题出变式卷",
      onclick: () => runQuizGen(true),
    });
    const quizAnkiBtn = el("button", {
      class: "sw-btn", type: "button", id: "sw-quiz-export-anki",
      text: "🃏 导出 Anki",
      onclick: () => downloadAnkiDeck("quizzes"),
    });

    // Past-Exam Style Analysis -> 1:1 Simulated Exam Generator!
    const pastExamsInVault = (snap.materials || []).filter(m => m.kind === "exam");
    const pastFileIn = el("input", {
      type: "file", id: "sw-past-exam-file", accept: ".pdf,.docx,.md,.txt,.png,.jpg,.jpeg,.webp", style: "display:none",
      onchange: async (e) => {
        const f = e.target.files && e.target.files[0];
        if (!f) return;
        state.pastExamFileName = f.name;
        state.pastExamFileB64 = await fileToBase64(f);
        renderWorkbench();
      },
    });
    const pastTextIn = el("textarea", {
      class: "sw-textarea", id: "sw-past-exam-text", rows: "3",
      placeholder: "粘贴以前考试/历年真题的题目或提纲（或点上方上传往年试卷 PDF/Word/照片，留空则自动使用资料库里已上传的考试/章节）…",
      oninput: (e) => { state.pastExamText = e.target.value; },
    });
    pastTextIn.value = state.pastExamText;
    const pastCountSel = el("select", { class: "sw-select", id: "sw-past-exam-count", style: "width:auto;", onchange: (e) => { state.pastExamCount = Number(e.target.value) || 6; } },
      ...[4, 6, 8].map(n => el("option", { value: String(n), text: `模拟 ${n} 题`, selected: state.pastExamCount === n })),
    );
    const pastDiffSel = el("select", { class: "sw-select", id: "sw-past-exam-diff", style: "width:auto;", onchange: (e) => { state.pastExamDiff = e.target.value; } },
      el("option", { value: "exam_exact", text: "1:1 仿原真题难度", selected: state.pastExamDiff === "exam_exact" }),
      el("option", { value: "harder", text: "拔高冲刺 (+15%)", selected: state.pastExamDiff === "harder" }),
      el("option", { value: "foundation", text: "基础夯实版", selected: state.pastExamDiff === "foundation" }),
    );
    const pastGenBtn = el("button", {
      class: "sw-btn primary", type: "button", id: "sw-past-exam-gen",
      disabled: state.busyPastExam,
      text: state.busyPastExam ? "正在剖析历年真题并命制仿真卷…" : "🎯 分析往年真题 & 生成 1:1 仿真模拟卷",
      onclick: async () => {
        state.busyPastExam = true;
        state.lastQuizFeedback = null;
        renderWorkbench();
        try {
          const res = await api(`/api/study/courses/${state.activeId}/exams/simulate`, {
            body: {
              past_exam_text: state.pastExamText.trim(),
              uploaded_filename: state.pastExamFileName || undefined,
              uploaded_base64: state.pastExamFileB64 || undefined,
              question_count: state.pastExamCount,
              duration_min: state.pastExamDuration,
              difficulty: state.pastExamDiff,
              ui_language: state.lang,
              ...selectedModelFields(),
            },
          });
          state.busyPastExam = false;
          state.lastSimExamMeta = res;
          state.activeQuizId = res.quiz.quiz_id;
          state.quizAnswers = {};
          state.pastExamFileName = "";
          state.pastExamFileB64 = "";
          await refreshCourses(state.activeId, res.snapshot);
        } catch (err) {
          state.busyPastExam = false;
          renderWorkbench();
          const st = document.getElementById("sw-quiz-status");
          if (st) { st.className = "sw-status err"; st.textContent = err.message; }
        }
      },
    });
    const pastExamBox = el("div", { class: "sw-sprint-box", id: "sw-past-exam-box" },
      el("div", { style: "display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:0.4rem;" },
        el("strong", { style: "font-size:0.9rem;", text: "📄 输入往年考试 / 历年真题 → 自动剖析命题风格 & 命制 1:1 仿真模拟卷" }),
        el("div", { style: "display:flex;gap:0.35rem;align-items:center;" },
          pastExamsInVault.length ? el("span", { class: "sw-tag", text: `资料库已有 ${pastExamsInVault.length} 份真题` }) : null,
          pastFileIn,
          el("button", { class: "sw-btn small", type: "button", text: state.pastExamFileName ? `📎 ${state.pastExamFileName}` : "📤 上传往年试卷 (PDF/Word/图)", onclick: () => pastFileIn.click() }),
        ),
      ),
      pastTextIn,
      el("div", { class: "sw-note-toolbar", style: "margin:0;" }, pastCountSel, pastDiffSel, pastGenBtn),
    );

    body.append(
      pastExamBox,
      el("p", { class: "sw-card-sub", style: "margin-bottom:0.5rem;", text: "或按章节/个人薄弱点快速出常规 Mock 小测；交卷批改后，错题会自动记入错题档案并更新个人学习档案！" }),
      el("div", { class: "sw-note-toolbar" }, focusIn, countSel, diffSel, genBtn, drillMistakesBtn, quizAnkiBtn),
      statusLine,
    );

    // Show Past-Exam Blueprint Analysis + Printable Question/Answer A4 PDF buttons when generated!
    if (state.lastSimExamMeta && state.lastSimExamMeta.blueprint) {
      const sm = state.lastSimExamMeta;
      const bp = sm.blueprint;
      const bpPdfSlot = el("div");
      const exportExamPdf = async (title, md, suffix) => {
        const cres = await api(`/api/study/courses/${state.activeId}/export/pdf`, { body: { title, markdown: md } });
        if (cres.ok && cres.pdf_base64) {
          const bin = atob(cres.pdf_base64);
          const arr = new Uint8Array(bin.length);
          for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
          const url = URL.createObjectURL(new Blob([arr], { type: "application/pdf" }));
          bpPdfSlot.replaceChildren(el("div", { class: "sw-feedback-banner", style: "margin-top:0.5rem;display:flex;justify-content:space-between;align-items:center;" },
            el("strong", { text: `✅ ${suffix} A4 PDF 已编译（${cres.compiler} · ${(cres.pdf_bytes_len / 1024).toFixed(1)} KB）` }),
            el("a", { class: "sw-btn small primary", href: url, download: `${title.replace(/[^\w\u4e00-\u9fff-]+/g, "_")}_${suffix}.pdf`, text: `📥 下载${suffix} PDF` }),
          ));
        }
      };
      body.append(el("div", { class: "sw-blueprint-box", id: "sw-exam-blueprint-card" },
        el("div", { style: "display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:0.4rem;margin-bottom:0.4rem;" },
          el("strong", { text: `📊 历年真题命题风格剖析（限时 ${sm.duration_min} 分钟 · ${sm.generated_by}）` }),
          el("div", { style: "display:flex;flex-wrap:wrap;gap:0.3rem;" },
            (state.localLatex && state.localLatex.tex_compiler_available) ? el("button", { class: "sw-btn small", type: "button", id: "sw-sim-pdf-q", text: "🖨️ 试题卷 A4 PDF", onclick: () => exportExamPdf(sm.quiz.title, sm.question_paper_markdown, "试题卷") }) : null,
            (state.localLatex && state.localLatex.tex_compiler_available) ? el("button", { class: "sw-btn small", type: "button", id: "sw-sim-pdf-a", text: "🖨️ 解析卷 A4 PDF", onclick: () => exportExamPdf(sm.quiz.title, sm.answer_key_markdown, "答案解析卷") }) : null,
            el("button", { class: "sw-btn small", type: "button", text: "🟢 Overleaf 打开", onclick: () => openInOverleaf(sm.quiz.title, sm.question_paper_markdown + "\n\n" + sm.answer_key_markdown) }),
          ),
        ),
        el("div", { style: "margin-bottom:0.4rem;" }, renderInline(bp.exam_style_summary || "")),
        el("div", { style: "display:flex;flex-wrap:wrap;gap:0.3rem;margin-bottom:0.35rem;" },
          ...(bp.sections || []).map(s => el("span", { class: "sw-tag", text: `${s.section} · ${s.points_hint}` })),
          ...(bp.high_freq_topics || []).slice(0, 5).map(t => el("span", { class: "sw-tag open", text: `🔥 ${t}` })),
        ),
        bp.common_traps && bp.common_traps.length ? el("div", { style: "font-size:0.8rem;color:var(--ink-muted);" },
          el("strong", { text: "⚠️ 历年阅卷高频坑：" }), bp.common_traps.slice(0, 3).join(" ｜ "),
        ) : null,
        bpPdfSlot,
      ));
    }

    if (state.lastQuizFeedback) {
      const fb = state.lastQuizFeedback;
      body.append(el("div", { class: "sw-feedback-banner", id: "sw-quiz-feedback-banner" },
        el("strong", { text: `🔁 闭环反馈已生效！得分 ${fb.score_earned}/${fb.score_total} (${fb.percent}%)` }),
        el("div", {
          style: "margin-top:0.25rem;",
          text: `• 自动写入 ${fb.logged_mistakes_count} 条新错题到「作业与考试错题」 · 已存档 Mock 复盘为课程资料（后续对话/笔记可检索） · 个人学习档案已实时更新！`,
        }),
      ));
    }

    if (!quizzes.length) {
      body.append(el("div", { class: "sw-empty" },
        el("h3", { text: "🧪 生成你的第一份 Mock 小测" }),
        el("p", { text: "系统会结合你上传的教材/讲义/作业和当前薄弱点生成选择题 + 推导简答题，交卷后自动闭环反馈到你的学习记忆。" }),
      ));
      return body;
    }

    if (!quizzes.some(q => q.quiz_id === state.activeQuizId)) {
      state.activeQuizId = quizzes[0].quiz_id;
    }
    const picker = el("div", { class: "sw-note-picker" });
    for (const qz of quizzes) {
      const tag = qz.status === "graded" ? ` (${qz.score_earned}/${qz.score_total})` : " (待作答)";
      picker.append(el("button", {
        type: "button",
        class: "sw-pill" + (qz.quiz_id === state.activeQuizId ? " active" : ""),
        text: qz.title + tag,
        onclick: () => { state.activeQuizId = qz.quiz_id; state.quizAnswers = {}; renderWorkbench(); },
      }));
    }
    body.append(picker);

    const activeQuiz = quizzes.find(q => q.quiz_id === state.activeQuizId) || quizzes[0];
    const gradedMap = {};
    if (activeQuiz.grading && activeQuiz.grading.items) {
      for (const it of activeQuiz.grading.items) gradedMap[it.id] = it;
    }

    const headRow = el("div", { style: "display:flex;align-items:center;justify-content:space-between;gap:0.5rem;margin-bottom:0.75rem;" },
      el("div", { style: "display:flex;flex-wrap:wrap;align-items:center;gap:0.4rem;" },
        el("strong", { text: activeQuiz.title }),
        el("span", { class: "sw-tag muted", text: activeQuiz.generated_by }),
        activeQuiz.status === "graded"
          ? el("span", { class: "sw-tag mastered", text: `已批改 · ${activeQuiz.score_earned}/${activeQuiz.score_total}` })
          : el("span", { class: "sw-tag open", text: "作答中" }),
      ),
      el("button", {
        class: "sw-btn danger", type: "button", text: T("del"),
        onclick: async () => {
          const res = await api(`/api/study/courses/${state.activeId}/quizzes/${activeQuiz.quiz_id}`, { method: "DELETE" });
          state.activeQuizId = null;
          await refreshCourses(state.activeId, res.snapshot);
        },
      }),
    );
    body.append(headRow);

    for (let idx = 0; idx < activeQuiz.questions.length; idx++) {
      const q = activeQuiz.questions[idx];
      const g = gradedMap[q.id];
      const cls = "sw-quiz-q" + (g ? (g.correct ? " correct" : " wrong") : "");
      const qCard = el("div", { class: cls },
        el("div", { style: "display:flex;align-items:center;justify-content:space-between;gap:0.4rem;margin-bottom:0.35rem;" },
          el("div", { style: "display:flex;flex-wrap:wrap;gap:0.35rem;align-items:center;" },
            el("strong", { text: `Q${idx + 1} (${q.points}分)` }),
            el("span", { class: "sw-tag", text: q.topic }),
            q.source_ref ? el("span", { class: "sw-tag muted", text: `📚 ${q.source_ref}` }) : null,
          ),
          g ? el("span", { class: "sw-tag " + (g.correct ? "mastered" : "open"), text: g.correct ? `✓ ${g.earned}/${g.points}` : `✕ ${g.earned}/${g.points}` }) : null,
        ),
        renderMarkdown(q.prompt),
      );

      if (q.type === "mcq" && q.options && q.options.length) {
        const optsWrap = el("div", { class: "sw-quiz-opts" });
        const curVal = activeQuiz.status === "graded" ? (activeQuiz.answers[q.id] || "") : (state.quizAnswers[q.id] || "");
        for (const opt of q.options) {
          const letterMatch = opt.match(/^\s*([A-E])/i);
          const val = letterMatch ? letterMatch[1].toUpperCase() : opt;
          const radio = el("input", {
            type: "radio",
            name: `quiz_${activeQuiz.quiz_id}_${q.id}`,
            value: val,
            checked: curVal.toUpperCase() === val,
            disabled: activeQuiz.status === "graded",
            onchange: () => { state.quizAnswers[q.id] = val; },
          });
          optsWrap.append(el("label", { class: "sw-quiz-opt" }, radio, el("span", {}, renderInline(opt))));
        }
        qCard.append(optsWrap);
      } else {
        const ta = el("textarea", {
          class: "sw-textarea",
          id: `sw-quiz-ans-${q.id}`,
          rows: "3",
          placeholder: "写出你的推导思路、核心前提或判断结论…",
          disabled: activeQuiz.status === "graded",
          oninput: (e) => { state.quizAnswers[q.id] = e.target.value; },
        });
        ta.value = activeQuiz.status === "graded" ? (activeQuiz.answers[q.id] || "") : (state.quizAnswers[q.id] || "");
        qCard.append(el("div", { style: "margin-top:0.5rem;" }, ta));
      }

      if (g) {
        qCard.append(el("div", {
          style: "margin-top:0.55rem;padding-top:0.5rem;border-top:1px dashed var(--rule);font-size:0.84rem;",
        },
          el("div", {}, el("strong", { text: "批改反馈：" }), renderMarkdown(g.feedback || "")),
          el("div", { style: "color:var(--ink-muted);margin-top:0.2rem;" }, el("strong", { text: "参考答案：" }), renderMarkdown(g.expected_answer || "")),
        ));
      }
      body.append(qCard);
    }

    if (activeQuiz.status !== "graded") {
      const feedbackCb = el("input", { type: "checkbox", id: "sw-quiz-save-fb", checked: true });
      const submitBtn = el("button", {
        class: "sw-btn primary", type: "button", id: "sw-quiz-submit",
        disabled: state.busyQuiz,
        text: state.busyQuiz ? "正在批改并同步学习档案…" : "✅ 交卷批改并反馈到学习档案",
        onclick: async () => {
          state.busyQuiz = true;
          renderWorkbench();
          try {
            const res = await api(`/api/study/courses/${state.activeId}/quizzes/${activeQuiz.quiz_id}/submit`, {
              body: {
                answers: state.quizAnswers,
                save_feedback_material: Boolean(feedbackCb.checked),
                ui_language: state.lang,
                ...selectedModelFields(),
              },
            });
            state.busyQuiz = false;
            state.lastQuizFeedback = {
              score_earned: res.quiz.score_earned,
              score_total: res.quiz.score_total,
              percent: res.quiz.grading.percent,
              logged_mistakes_count: res.logged_mistakes_count,
            };
            await refreshCourses(state.activeId, res.snapshot);
          } catch (err) {
            state.busyQuiz = false;
            renderWorkbench();
            const st = document.getElementById("sw-quiz-status");
            if (st) { st.className = "sw-status err"; st.textContent = err.message; }
          }
        },
      });
      body.append(
        el("div", { style: "display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:0.6rem;margin-top:0.8rem;" },
          el("label", { class: "sw-split-toggle", style: "margin:0;" }, feedbackCb, el("span", { text: "同步存档为课程复习资料 & 自动更新错题与个人薄弱点" })),
          submitBtn,
        ),
      );
    }
    return body;
  }

  // =========================================================================
  // Tab: Real-Time Auto-Updating & User-Editable Personal Learning Profile
  // =========================================================================

  function buildProfileTab() {
    const snap = state.snapshot;
    const profile = snap.profile || { weak_points: [], mastered_points: [], personal_doc: "", agent_summary: "" };
    const body = el("div", { class: "sw-card-body" });
    const statusLine = el("p", { class: "sw-status", id: "sw-profile-status" });

    // Real-time agent summary bar
    body.append(
      el("div", {
        style: "padding:0.75rem 0.95rem;border-radius:8px;background:var(--accent-soft);border:1px solid var(--rule-strong);margin-bottom:0.9rem;font-size:0.85rem;",
      },
        el("div", { style: "font-weight:700;margin-bottom:0.25rem;", text: "⚡ 实时个人学习画像（每次上传资料 / 记错题 / 对话 / 做完 Mock 小测自动更新）" }),
        el("div", {}, renderInline(profile.agent_summary || "")),
      ),
      statusLine,
    );

    // Quick add user weak point
    const wpTopic = el("input", { class: "sw-input", id: "sw-wp-topic", placeholder: "输入我自己觉得薄弱的知识点（如：Slater 强对偶条件）" });
    const wpSev = el("select", { class: "sw-select", id: "sw-wp-sev", style: "width:auto;" },
      el("option", { value: "high", text: "高优先" }),
      el("option", { value: "medium", text: "中优先", selected: true }),
      el("option", { value: "low", text: "低优先" }),
    );
    const wpNote = el("input", { class: "sw-input", id: "sw-wp-note", placeholder: "备注（如：做题时总是忘验证相对内点条件）" });
    const addWpBtn = el("button", {
      class: "sw-btn primary", type: "button", id: "sw-wp-add", text: "+ 添加薄弱点",
      onclick: async () => {
        const topic = wpTopic.value.trim();
        if (!topic) return;
        const nextList = [
          { topic, severity: wpSev.value, source: "user", note: wpNote.value.trim(), status: "open", open_count: 1, exam_hits: 0, user_locked: true },
          ...(profile.weak_points || []),
        ];
        try {
          const res = await api(`/api/study/courses/${state.activeId}/profile`, {
            method: "PUT",
            body: { weak_points: nextList },
          });
          await refreshCourses(state.activeId, res.snapshot);
          const st = document.getElementById("sw-profile-status");
          if (st) { st.className = "sw-status ok"; st.textContent = "✅ 已加入个人薄弱点，后续苏格拉底对话和 Mock 小测将自动重点关注它！"; }
        } catch (err) {
          statusLine.className = "sw-status err";
          statusLine.textContent = err.message;
        }
      },
    });

    body.append(
      el("h3", { style: "margin:0.2rem 0 0.5rem;font-size:0.95rem;", text: "🎯 薄弱知识点（Agent 自动识别 + 我自己维护）" }),
      el("div", { class: "sw-note-toolbar" }, wpTopic, wpSev, wpNote, addWpBtn),
    );

    const wpList = el("div", { style: "display:grid;gap:0.55rem;margin-bottom:1rem;" });
    const weakPts = profile.weak_points || [];
    if (!weakPts.length) {
      wpList.append(el("p", { class: "sw-card-sub", text: "当前暂无未攻克薄弱点。你可以手动添加，或在做完 Mock 小测/记录错题后自动浮现。" }));
    } else {
      for (let i = 0; i < weakPts.length; i++) {
        const w = weakPts[i];
        const noteInput = el("input", { class: "sw-input", style: "font-size:0.82rem;padding:0.32rem 0.5rem;", value: w.note || "", placeholder: "添加个人备注或避坑口诀…" });
        wpList.append(el("div", { class: `sw-wp-card sev-${w.severity || "medium"}` },
          el("div", { style: "display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:0.4rem;" },
            el("div", { style: "display:flex;flex-wrap:wrap;align-items:center;gap:0.35rem;" },
              el("strong", { text: w.topic }),
              el("span", { class: "sw-tag " + (w.source === "user" ? "" : "open"), text: w.source === "user" ? "✏️ 我自己添加" : "🤖 Agent 识别" }),
              el("span", { class: "sw-tag muted", text: w.severity === "high" ? "高优先" : (w.severity === "low" ? "低优先" : "中优先") }),
            ),
            el("div", { style: "display:flex;gap:0.3rem;" },
              el("button", {
                class: "sw-btn small", type: "button", text: "保存备注",
                onclick: async () => {
                  const updated = weakPts.map((item, idx) => idx === i ? { ...item, note: noteInput.value.trim(), user_locked: true } : item);
                  const res = await api(`/api/study/courses/${state.activeId}/profile`, { method: "PUT", body: { weak_points: updated } });
                  await refreshCourses(state.activeId, res.snapshot);
                },
              }),
              el("button", {
                class: "sw-btn small ghost", type: "button", text: "标为已掌握",
                onclick: async () => {
                  const remaining = weakPts.filter((_, idx) => idx !== i);
                  const mastered = Array.from(new Set([...(profile.mastered_points || []), w.topic]));
                  const res = await api(`/api/study/courses/${state.activeId}/profile`, {
                    method: "PUT",
                    body: { weak_points: remaining, mastered_points: mastered },
                  });
                  await refreshCourses(state.activeId, res.snapshot);
                },
              }),
              el("button", {
                class: "sw-btn danger", type: "button", text: T("del"),
                onclick: async () => {
                  const remaining = weakPts.filter((_, idx) => idx !== i);
                  const res = await api(`/api/study/courses/${state.activeId}/profile`, { method: "PUT", body: { weak_points: remaining } });
                  await refreshCourses(state.activeId, res.snapshot);
                },
              }),
            ),
          ),
          noteInput,
        ));
      }
    }
    body.append(wpList);

    if (profile.mastered_points && profile.mastered_points.length) {
      const mWrap = el("div", { style: "display:flex;flex-wrap:wrap;align-items:center;gap:0.35rem;margin-bottom:1rem;" },
        el("span", { style: "font-size:0.82rem;font-weight:600;color:var(--ink-muted);", text: "🟢 已掌握知识点：" }),
      );
      for (const mp of profile.mastered_points) mWrap.append(el("span", { class: "sw-tag mastered", text: mp }));
      body.append(mWrap);
    }

    // Personal Markdown Document (free editable!)
    const docHead = el("div", { style: "display:flex;align-items:center;justify-content:space-between;gap:0.5rem;margin:0.8rem 0 0.5rem;" },
      el("h3", { style: "margin:0;font-size:0.95rem;", text: "📄 我的个人学习文档（随时自由编辑，AI 对话 / Mock / 笔记实时读取）" }),
      el("button", {
        class: "sw-btn small", type: "button", id: "sw-profile-toggle-edit",
        text: state.editingProfileDoc ? "预览效果" : "✏️ 编辑个人文档",
        onclick: () => { state.editingProfileDoc = !state.editingProfileDoc; renderWorkbench(); },
      }),
    );
    body.append(docHead);

    if (state.editingProfileDoc) {
      const ta = el("textarea", { class: "sw-textarea", id: "sw-profile-doc-editor", rows: "12", style: "font-family:var(--mono);font-size:0.84rem;" });
      ta.value = profile.personal_doc || "";
      body.append(
        ta,
        el("div", { style: "display:flex;justify-content:flex-end;margin-top:0.55rem;" },
          el("button", {
            class: "sw-btn primary", type: "button", id: "sw-profile-doc-save", text: "💾 保存个人文档",
            onclick: async () => {
              const res = await api(`/api/study/courses/${state.activeId}/profile`, {
                method: "PUT",
                body: { personal_doc: ta.value },
              });
              state.editingProfileDoc = false;
              await refreshCourses(state.activeId, res.snapshot);
              const st = document.getElementById("sw-profile-status");
              if (st) { st.className = "sw-status ok"; st.textContent = "✅ 个人学习文档已保存并同步到 Agent 上下文！"; }
            },
          }),
        ),
      );
    } else {
      body.append(el("div", { class: "sw-note-view", id: "sw-profile-doc-preview" }, renderMarkdown(profile.personal_doc || "")));
    }

    return body;
  }

  // =========================================================================
  // Tab: Local / Hybrid / Cloud Multi-Party Handwritten Notes -> LaTeX
  // =========================================================================

  function buildHandwritingTab() {
    const body = el("div", { class: "sw-card-body" });
    const statusLine = el("p", { class: "sw-status", id: "sw-hw-status" });
    const caps = state.localLatex || {};
    const visionChoices = getModelChoices().filter(c => c.supports_vision);
    const visionVendorIds = Array.from(new Set(visionChoices.map(c => c.provider_id)));

    // Local capabilities strip
    const capStrip = el("div", {
      style: "display:flex;flex-wrap:wrap;align-items:center;gap:0.35rem;margin-bottom:0.7rem;padding:0.55rem 0.75rem;border-radius:8px;background:var(--surface-sunken);border:1px solid var(--rule);font-size:0.78rem;",
    },
      el("strong", { style: "color:var(--ink);", text: "🖥️ 本机就绪引擎：" }),
      el("span", { class: "sw-tag " + (caps.rapidocr ? "mastered" : "muted"), text: (caps.rapidocr ? "✓ " : "○ ") + "RapidOCR (CPU)" }),
      el("span", { class: "sw-tag " + (caps.windows_ocr ? "mastered" : "muted"), text: (caps.windows_ocr ? "✓ " : "○ ") + "Windows 原生 OCR" }),
      el("span", { class: "sw-tag mastered", text: "✓ PyMuPDF 数学符号解析" }),
      el("span", { class: "sw-tag " + (caps.tex_compiler_available ? "mastered" : "muted"), text: caps.tex_compiler_available ? `✓ 本地 ${caps.tex_compiler} 编译器` : "○ 本地 TeX 未安装" }),
      caps.ollama_running ? el("span", { class: "sw-tag mastered", text: `✓ Ollama (${(caps.ollama_vision_models || []).length} 视觉模型)` }) : null,
    );
    body.append(capStrip);

    const cachedPdfMats = (state.snapshot && state.snapshot.materials || []).filter(m => m.has_source_pdf);
    const activeMat = cachedPdfMats.find(m => m.material_id === state.hwMaterialId) || null;

    async function buildSourcePayload() {
      if (activeMat) {
        return { material_id: activeMat.material_id };
      }
      if (!state.hwFile) return null;
      if (!state.hwFileB64) {
        const buf = await state.hwFile.arrayBuffer();
        state.hwFileB64 = arrayBufferToBase64(buf);
      }
      return { filename: state.hwFile.name, content_base64: state.hwFileB64 };
    }

    async function inspectHwFile() {
      if ((!activeMat && !state.hwFile) || !state.activeId) return;
      try {
        const src = await buildSourcePayload();
        if (!src) return;
        const plan = await api(`/api/study/courses/${state.activeId}/handwriting/inspect`, {
          body: {
            ...src,
            pages: state.hwPages || "all",
            mode: state.hwMode,
            segment_pages: state.hwSegmentPages,
          },
        });
        state.hwInspect = plan;
        renderWorkbench();
      } catch { /* ignore preview errors */ }
    }

    // Auto-inspect immediately when jumping from sidebar ✍️ button
    if (activeMat && !state.hwInspect && !state.busyHw && state.activeTab === "handwriting") {
      setTimeout(() => {
        if (state.activeTab === "handwriting" && !state.hwInspect && !state.busyHw) inspectHwFile();
      }, 0);
    }

    async function compileLatexNow(latexText, { switchToPdf = false } = {}) {
      if (!latexText || !caps.tex_compiler_available || state.busyCompile) return;
      state.busyCompile = true;
      renderWorkbench();
      try {
        const cres = await api(`/api/study/courses/${state.activeId}/handwriting/compile-pdf`, {
          body: { latex: latexText },
        });
        state.busyCompile = false;
        setCompiledPdfResult(cres);
        if (switchToPdf && cres && cres.ok) state.hwViewMode = "pdf";
        renderWorkbench();
      } catch (err) {
        state.busyCompile = false;
        renderWorkbench();
        const st = document.getElementById("sw-hw-status");
        if (st) { st.className = "sw-status err"; st.textContent = err.message; }
      }
    }

    function stitchLatexClient(title, segs) {
      const cleanBodies = segs.map((s) => {
        const src = String(s.latex || "").trim();
        const m = src.match(/\\begin\{document\}([\s\S]*?)\\end\{document\}/);
        const inner = (m ? m[1] : src).replace(/\\maketitle\s*/g, "").trim();
        return `% ===== ${s.label} =====\n\\part*{${s.label}}\n${inner}`;
      });
      const combined = cleanBodies.join("\n\n");
      const noComments = combined.split("\n").map(ln => ln.replace(/(?<!\\)%.*$/, "")).join("\n");
      const needsXe = (noComments.match(/[\u4e00-\u9fff]/g) || []).length >= 4;
      return [
        "\\documentclass[11pt]{article}",
        "\\usepackage{amsmath, amssymb, amsthm}",
        "\\usepackage[margin=1in]{geometry}",
        ...(needsXe ? ["\\usepackage{xeCJK}", "\\setCJKmainfont{SimSun}"] : []),
        "\\newtheorem{theorem}{Theorem}",
        "\\newtheorem{lemma}{Lemma}",
        "\\newtheorem{definition}{Definition}",
        `\\title{${title.replace(/[_&#%]/g, " ")}}`,
        "\\date{}",
        "\\begin{document}",
        "\\maketitle",
        "",
        combined,
        "",
        "\\end{document}",
      ].join("\n");
    }

    // 3 conversion mode pills: Local (100% offline CPU) / Hybrid (Local + Cloud) / Cloud Multi-Model
    const modePills = el("div", { class: "sw-kind-pills", id: "sw-hw-mode-pills", style: "margin-bottom:0.7rem;" });
    for (const [m, label] of [
      ["local", "🖥️ 100% 本地离线转 LaTeX（最多 200 页 · 零 API）"],
      ["hybrid", "⚡ 混合三方比对（本地 OCR + 云端视觉 · 最多 120 页）"],
      ["cloud", "☁️ 云端双模型交叉比对（最多 120 页）"],
    ]) {
      modePills.append(el("button", {
        type: "button",
        id: `sw-hw-mode-${m}`,
        class: "sw-pill" + (state.hwMode === m ? " active" : ""),
        text: label,
        onclick: () => { state.hwMode = m; renderWorkbench(); inspectHwFile(); },
      }));
    }
    body.append(modePills);

    // Material Picker: directly convert ANY already-uploaded PDF in the library without re-uploading 50-250 MB!
    let matPickerRow = null;
    if (cachedPdfMats.length) {
      const matSel = el("select", {
        class: "sw-select", id: "sw-hw-material-select", style: "flex:1;",
        onchange: (e) => {
          const mid = e.target.value;
          state.hwMaterialId = mid;
          if (mid) {
            state.hwFile = null; state.hwFileB64 = null;
            const picked = cachedPdfMats.find(x => x.material_id === mid);
            if (picked && picked.page_start && picked.page_end) {
              state.hwPages = `${picked.page_start}-${picked.page_end}`;
            } else {
              state.hwPages = "all";
            }
          }
          state.hwInspect = null; setCompiledPdfResult(null); state.hwActiveSegmentIdx = -1;
          renderWorkbench();
          if (mid) inspectHwFile();
        },
      }, el("option", { value: "", text: "— 或从下方直接拖入新的 PDF / 手写照片 —" }));
      for (const m of cachedPdfMats) {
        const span = (m.page_start && m.page_end) ? ` (p.${m.page_start}-${m.page_end})` : ` (${m.page_count}p)`;
        matSel.append(el("option", {
          value: m.material_id,
          text: `📚 ${m.title}${span}`,
          selected: m.material_id === state.hwMaterialId,
        }));
      }
      matPickerRow = el("div", { class: "sw-note-toolbar", style: "margin-bottom:0.55rem;" },
        el("span", { style: "font-size:0.82rem;font-weight:600;color:var(--accent);", text: "免重传大文件 · 直接选已上传 PDF:" }),
        matSel,
      );
    }

    const fileIn = el("input", {
      type: "file", id: "sw-hw-file",
      accept: ".pdf,.png,.jpg,.jpeg,.webp",
      style: "display:none",
      onchange: (e) => {
        const f = e.target.files && e.target.files[0];
        if (f) {
          state.hwFile = f; state.hwFileB64 = null; state.hwMaterialId = ""; state.hwInspect = null;
          setCompiledPdfResult(null); state.hwActiveSegmentIdx = -1;
          renderWorkbench();
          inspectHwFile();
        }
      },
    });
    const dropBox = el("div", {
      class: "sw-dropzone",
      id: "sw-hw-dropzone",
      onclick: () => fileIn.click(),
      ondragover: (e) => { e.preventDefault(); dropBox.classList.add("dragging"); },
      ondragleave: () => dropBox.classList.remove("dragging"),
      ondrop: (e) => {
        e.preventDefault();
        dropBox.classList.remove("dragging");
        const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
        if (f) {
          state.hwFile = f; state.hwFileB64 = null; state.hwMaterialId = ""; state.hwInspect = null;
          setCompiledPdfResult(null); state.hwActiveSegmentIdx = -1;
          renderWorkbench();
          inspectHwFile();
        }
      },
    },
      el("strong", {
        text: activeMat
          ? `✅ 已直连资料库 PDF：${activeMat.title}（免重传）`
          : (state.hwFile ? `✅ 已选择：${state.hwFile.name} (${(state.hwFile.size / 1024 / 1024).toFixed(2)} MB)` : "✍️ 拖入老师手写笔记 / 大型教材 PDF 或黑板照片 (.pdf / .png / .jpg / .webp，最大 250 MB)"),
      }),
      el("span", {
        text: state.hwMode === "local"
          ? "纯本机 CPU 运行（最多 200 页）：大型 PDF 自动先按页段拆分，再逐段本地 OCR 转 LaTeX 并合并总稿"
          : "云端/混合多方比对（最多 120 页）：大型 PDF 自动先拆分为多段逐段识图防截断，同时自动对照已上传扫描教材书签页校对符号",
      }),
    );

    const pagesIn = el("input", {
      class: "sw-input", id: "sw-hw-pages", style: "width:130px;",
      value: state.hwPages || "all", placeholder: "如 1-30 或 all",
      oninput: (e) => { state.hwPages = e.target.value; },
      onchange: () => inspectHwFile(),
    });
    const pageQuickChips = el("div", { style: "display:inline-flex;flex-wrap:wrap;gap:0.25rem;" },
      ...[["1-10", "1-10页"], ["1-30", "1-30页"], ["1-60", "1-60页"], ["all", "全部(all)"]].map(([val, lbl]) => el("button", {
        type: "button", class: "sw-pill" + ((state.hwPages || "all") === val ? " active" : ""), text: lbl,
        onclick: () => { state.hwPages = val; pagesIn.value = val; inspectHwFile(); },
      })),
    );

    const autoSplitCb = el("input", {
      type: "checkbox", id: "sw-hw-autosplit", checked: state.hwAutoSplit,
      onchange: (e) => { state.hwAutoSplit = Boolean(e.target.checked); renderWorkbench(); },
    });
    const segSizeSel = el("select", {
      class: "sw-select", id: "sw-hw-segsize", style: "width:auto;",
      disabled: !state.hwAutoSplit,
      onchange: (e) => { state.hwSegmentPages = Number(e.target.value) || 10; inspectHwFile(); },
    },
      el("option", { value: "6", text: "每段 6 页", selected: state.hwSegmentPages === 6 }),
      el("option", { value: "10", text: "每段 10 页", selected: state.hwSegmentPages === 10 }),
      el("option", { value: "15", text: "每段 15 页", selected: state.hwSegmentPages === 15 }),
      el("option", { value: "20", text: "每段 20 页", selected: state.hwSegmentPages === 20 }),
    );

    let splitPlanBanner = null;
    if (state.hwInspect && state.hwInspect.is_pdf) {
      const p = state.hwInspect;
      const segPreview = p.segments.slice(0, 6).map(s => s.label).join(" · ") + (p.segments.length > 6 ? ` … 共 ${p.segments.length} 段` : "");
      splitPlanBanner = el("div", {
        id: "sw-hw-split-plan",
        class: "sw-batch-report",
        style: "margin-top:0.55rem;",
      },
        el("strong", {
          text: p.will_split && state.hwAutoSplit
            ? `✂️ 大型 PDF 拆分计划：原文件共 ${p.total_pages} 页（本次处理 ${p.selected_pages.length} 页）→ 将先拆分为 ${p.segments.length} 段逐段转 LaTeX 再合并`
            : `📄 已检测 PDF：共 ${p.total_pages} 页（本次处理 ${p.selected_pages.length} 页）`,
        }),
        p.will_split && state.hwAutoSplit ? el("div", { style: "margin-top:0.25rem;color:var(--ink-muted);", text: segPreview }) : null,
      );
    }

    // Cascading Vendor -> Model pickers for Cloud / Hybrid modes
    let cloudPickerRow = null;
    if (state.hwMode !== "local") {
      const activeChoice = currentModelChoice();
      if (!state.hwPriVendor || !visionVendorIds.includes(state.hwPriVendor)) {
        state.hwPriVendor = (activeChoice && visionVendorIds.includes(activeChoice.provider_id))
          ? activeChoice.provider_id : (visionVendorIds[0] || "");
      }
      const priModels = visionChoices.filter(c => c.provider_id === state.hwPriVendor);
      if (!priModels.some(c => c.model === state.hwPriModel)) {
        state.hwPriModel = priModels[0] ? priModels[0].model : "";
      }

      if (state.hwSecVendor && !visionVendorIds.includes(state.hwSecVendor)) {
        state.hwSecVendor = "";
      }
      if (!state.hwSecVendor && visionVendorIds.length >= 2) {
        const other = visionVendorIds.find(v => v !== state.hwPriVendor);
        if (other) state.hwSecVendor = other;
      }
      const secModels = visionChoices.filter(c => c.provider_id === state.hwSecVendor);
      if (!secModels.some(c => c.model === state.hwSecModel)) {
        state.hwSecModel = secModels[0] ? secModels[0].model : "";
      }

      const vendorLabel = (vid) => (state.providers.find(p => p.id === vid)?.label || vid);
      const priVenSel = el("select", {
        class: "sw-select", id: "sw-hw-pri-vendor", style: "width:auto;",
        onchange: (e) => { state.hwPriVendor = e.target.value; state.hwPriModel = ""; renderWorkbench(); },
      });
      const priModSel = el("select", {
        class: "sw-select", id: "sw-hw-pri-model", style: "width:auto;",
        onchange: (e) => { state.hwPriModel = e.target.value; },
      });
      for (const vid of visionVendorIds) {
        priVenSel.append(el("option", { value: vid, text: `主厂商：${vendorLabel(vid)}`, selected: vid === state.hwPriVendor }));
      }
      for (const c of priModels) {
        priModSel.append(el("option", { value: c.model, text: c.model, selected: c.model === state.hwPriModel }));
      }

      const secVenSel = el("select", {
        class: "sw-select", id: "sw-hw-sec-vendor", style: "width:auto;",
        onchange: (e) => { state.hwSecVendor = e.target.value; state.hwSecModel = ""; renderWorkbench(); },
      }, el("option", { value: "", text: "对比厂商：自动/不启用" }));
      const secModSel = el("select", {
        class: "sw-select", id: "sw-hw-sec-model", style: "width:auto;",
        disabled: !state.hwSecVendor,
        onchange: (e) => { state.hwSecModel = e.target.value; },
      });
      for (const vid of visionVendorIds) {
        secVenSel.append(el("option", { value: vid, text: `对比厂商：${vendorLabel(vid)}`, selected: vid === state.hwSecVendor }));
      }
      if (state.hwSecVendor) {
        for (const c of secModels) {
          secModSel.append(el("option", { value: c.model, text: c.model, selected: c.model === state.hwSecModel }));
        }
      } else {
        secModSel.append(el("option", { value: "", text: "自动选择" }));
      }

      cloudPickerRow = el("div", { class: "sw-note-toolbar", style: "margin-top:0.55rem;" },
        priVenSel, priModSel, secVenSel, secModSel,
      );
    }

    const saveCb = el("input", { type: "checkbox", id: "sw-hw-save-mat", checked: true });
    const autoCompileCb = el("input", {
      type: "checkbox", id: "sw-hw-autocompile", checked: state.hwAutoCompile,
      onchange: (e) => { state.hwAutoCompile = Boolean(e.target.checked); },
    });
    const runBtn = el("button", {
      class: "sw-btn primary", type: "button", id: "sw-hw-run",
      disabled: state.busyHw || (!state.hwFile && !activeMat),
      text: state.busyHw
        ? (state.hwProgressText || (state.hwMode === "local" ? "正在本机 CPU 识图并生成 LaTeX…" : "正在多方识图比对并生成 LaTeX…"))
        : (state.hwMode === "local" ? "🖥️ 100% 本地离线转 LaTeX" : "✨ 多方交叉比对并转为 LaTeX"),
      onclick: async () => {
        if ((!state.hwFile && !activeMat) || state.busyHw) return;
        if (!activeMat && state.hwFile && state.hwFile.size > state.maxUploadMb * 1024 * 1024) {
          statusLine.className = "sw-status err";
          statusLine.textContent = `文件超过 ${state.maxUploadMb} MB 限制`;
          return;
        }
        state.busyHw = true;
        setCompiledPdfResult(null);
        state.hwActiveSegmentIdx = -1;
        state.hwViewMode = "rendered";
        state.hwProgressText = "正在检测页数并制定拆分计划…";
        renderWorkbench();
        try {
          const srcPayload = await buildSourcePayload();
          const displayName = activeMat ? activeMat.title : state.hwFile.name;
          const priChoice = visionChoices.find(c => c.provider_id === state.hwPriVendor && c.model === state.hwPriModel) || currentModelChoice();
          const secChoice = visionChoices.find(c => c.provider_id === state.hwSecVendor && c.model === state.hwSecModel) || null;
          const headers = state.hwMode === "local" ? { "X-LLM-Mode": "offline" } : (priChoice ? llmHeadersForChoice(priChoice) : llmHeaders());
          const modelFields = {
            ...(state.hwMode !== "local" && priChoice && priChoice.source === "server" ? { provider_id: priChoice.provider_id, model: priChoice.model } : (state.hwMode !== "local" && priChoice ? { model: priChoice.model } : {})),
            ...(state.hwMode !== "local" && secChoice && secChoice.source === "server" ? { secondary_provider_id: secChoice.provider_id, secondary_model: secChoice.model } : {}),
          };

          const plan = await api(`/api/study/courses/${state.activeId}/handwriting/inspect`, {
            body: {
              ...srcPayload,
              pages: (pagesIn.value || state.hwPages || "all").trim(),
              mode: state.hwMode,
              segment_pages: state.hwSegmentPages,
            },
          });
          state.hwInspect = plan;

          let finalTexForCompile = "";
          if (state.hwAutoSplit && plan.will_split && plan.segments.length > 1) {
            const startedAll = performance.now();
            const segResults = [];
            const allNotes = [`大型 PDF（共 ${plan.total_pages} 页，本次处理 ${plan.selected_pages.length} 页）已先自动拆分为 ${plan.segments.length} 段（每段最多 ${state.hwSegmentPages} 页）逐段转 LaTeX 再合并总稿。`];
            const allRefs = [];
            const allSummaries = [];
            let lastSnap = null;
            const stemTitle = displayName.replace(/\.[^.]+$/, "").replace(/_/g, " ");

            for (let i = 0; i < plan.segments.length; i++) {
              const seg = plan.segments[i];
              state.hwProgressText = `✂️ 正在逐段转 LaTeX (${i + 1}/${plan.segments.length} · ${seg.label})…`;
              renderWorkbench();
              const partRes = await api(`/api/study/courses/${state.activeId}/handwriting/to-latex`, {
                headers,
                body: {
                  ...srcPayload,
                  pages: seg.pages_spec,
                  mode: state.hwMode,
                  auto_split_large: false,
                  segment_pages: state.hwSegmentPages,
                  title: `${stemTitle} · ${seg.label}`,
                  save_to_materials: Boolean(saveCb.checked),
                  ui_language: state.lang,
                  ...modelFields,
                },
              });
              lastSnap = partRes.snapshot;
              segResults.push({
                index: seg.index, label: seg.label, pages_spec: seg.pages_spec,
                pages_processed: partRes.pages_processed, reconciled_by: partRes.reconciled_by,
                latency_ms: partRes.latency_ms, latex: partRes.latex,
                saved_material_id: partRes.saved_material_id,
              });
              for (const n of (partRes.comparison_notes || []).slice(0, 3)) allNotes.push(`[${seg.label}] ${n}`);
              for (const rf of (partRes.course_references || [])) if (!allRefs.includes(rf)) allRefs.push(rf);
              if (partRes.readable_summary) allSummaries.push(`## ${seg.label}\n${partRes.readable_summary}`);
            }

            finalTexForCompile = stitchLatexClient(stemTitle, segResults);
            state.busyHw = false;
            state.hwProgressText = "";
            state.hwResult = {
              mode: state.hwMode,
              filename: displayName,
              pages_processed: plan.selected_pages,
              was_split: true,
              segment_count: segResults.length,
              segments: segResults,
              course_references: allRefs.slice(0, 6),
              reconciled_by: `先拆分 ${segResults.length} 段逐段转 LaTeX · ${segResults[0].reconciled_by}`,
              comparison_notes: allNotes.slice(0, 20),
              readable_summary: allSummaries.join("\n\n").slice(0, 8000),
              latex: finalTexForCompile,
              latency_ms: Math.round(performance.now() - startedAll),
              saved_material_id: segResults.find(s => s.saved_material_id)?.saved_material_id || null,
            };
            if (lastSnap) await refreshCourses(state.activeId, lastSnap);
            else renderWorkbench();
          } else {
            const res = await api(`/api/study/courses/${state.activeId}/handwriting/to-latex`, {
              headers,
              body: {
                ...srcPayload,
                pages: (pagesIn.value || state.hwPages || "all").trim(),
                mode: state.hwMode,
                auto_split_large: false,
                segment_pages: state.hwSegmentPages,
                save_to_materials: Boolean(saveCb.checked),
                ui_language: state.lang,
                ...modelFields,
              },
            });
            finalTexForCompile = res.latex || "";
            state.busyHw = false;
            state.hwProgressText = "";
            state.hwResult = res;
            await refreshCourses(state.activeId, res.snapshot);
          }

          // Automatically compile into a real local XeLaTeX/pdfLaTeX PDF right after conversion!
          if (state.hwAutoCompile && caps.tex_compiler_available && finalTexForCompile.trim()) {
            await compileLatexNow(finalTexForCompile, { switchToPdf: false });
          }
        } catch (err) {
          state.busyHw = false;
          state.hwProgressText = "";
          renderWorkbench();
          const st = document.getElementById("sw-hw-status");
          if (st) { st.className = "sw-status err"; st.textContent = err.message; }
        }
      },
    });

    if (matPickerRow) body.append(matPickerRow);
    body.append(
      fileIn, dropBox,
      el("div", { class: "sw-note-toolbar", style: "margin-top:0.65rem;" },
        el("span", { style: "font-size:0.82rem;color:var(--ink-muted);", text: state.hwMode === "local" ? "页码范围(本地最多200页):" : "页码范围(云端最多120页):" }),
        pagesIn, pageQuickChips,
      ),
      el("div", { class: "sw-note-toolbar", style: "margin-top:0.4rem;" },
        el("label", { class: "sw-split-toggle", style: "margin:0;" }, autoSplitCb, el("span", { text: "大型 PDF 先拆分再逐段转 LaTeX" })),
        segSizeSel,
        el("label", { class: "sw-split-toggle", style: "margin:0;" }, saveCb, el("span", { text: "自动存入课程资料库" })),
        caps.tex_compiler_available
          ? el("label", { class: "sw-split-toggle", style: "margin:0;" }, autoCompileCb, el("span", { text: "转写完自动本地编译 PDF" }))
          : null,
        runBtn,
      ),
    );
    if (splitPlanBanner) body.append(splitPlanBanner);
    if (cloudPickerRow) body.append(cloudPickerRow);
    body.append(statusLine);

    if (state.hwResult) {
      const r = state.hwResult;
      const partyBar = el("div", { style: "display:flex;flex-wrap:wrap;gap:0.35rem;margin:0.65rem 0;" },
        el("span", { class: "sw-tag mastered", text: `✓ ${r.reconciled_by}` }),
        el("span", { class: "sw-tag muted", text: `处理页码：p.${(r.pages_processed || []).join(",")} · ${(r.latency_ms / 1000).toFixed(1)}s` }),
      );
      for (const ref of (r.course_references || []).slice(0, 3)) {
        partyBar.append(el("span", { class: "sw-tag", text: `📚 对照：${ref}` }));
      }
      if (r.saved_material_id) {
        partyBar.append(el("span", { class: "sw-tag mastered", text: "📥 已自动存入课程资料库" }));
      }

      const outWrap = el("div", { id: "sw-hw-output", style: "margin-top:0.7rem;" }, partyBar);
      if (r.comparison_notes && r.comparison_notes.length) {
        const diffUl = el("ul", { class: "sw-diff-list" });
        for (const note of r.comparison_notes) diffUl.append(el("li", {}, renderInline(note)));
        outWrap.append(
          el("h3", { style: "margin:0.5rem 0 0.25rem;font-size:0.92rem;", text: "🔍 多方交叉比对与公式修正清单" }),
          diffUl,
        );
      }
      if (r.readable_summary) {
        outWrap.append(
          el("h3", { style: "margin:0.6rem 0 0.3rem;font-size:0.92rem;", text: "📖 识别核心定理与公式摘要" }),
          el("div", { class: "sw-note-view", style: "min-height:auto;padding:0.8rem 1rem;" }, renderMarkdown(r.readable_summary)),
        );
      }

      const segments = Array.isArray(r.segments) ? r.segments : [];
      const activeSeg = (state.hwActiveSegmentIdx >= 0 && segments[state.hwActiveSegmentIdx]) ? segments[state.hwActiveSegmentIdx] : null;
      const displayedLatex = activeSeg ? (activeSeg.latex || "") : (r.latex || "");
      const displayedStem = activeSeg
        ? `${(r.filename || "notes").replace(/\.[^.]+$/, "")}_part${activeSeg.index}`
        : `${(r.filename || "notes").replace(/\.[^.]+$/, "")}`;

      if (segments.length > 1) {
        const segPicker = el("div", { class: "sw-note-picker", id: "sw-hw-segment-picker", style: "margin-top:0.65rem;" },
          el("button", {
            type: "button",
            class: "sw-pill" + (state.hwActiveSegmentIdx === -1 ? " active" : ""),
            text: `📄 全部合并总稿 (${(r.pages_processed || []).length} 页)`,
            onclick: () => { state.hwActiveSegmentIdx = -1; setCompiledPdfResult(null); renderWorkbench(); },
          }),
          ...segments.map((sg, idx) => el("button", {
            type: "button",
            class: "sw-pill" + (state.hwActiveSegmentIdx === idx ? " active" : ""),
            text: `✂️ ${sg.label}`,
            onclick: () => { state.hwActiveSegmentIdx = idx; setCompiledPdfResult(null); renderWorkbench(); },
          })),
        );
        outWrap.append(segPicker);
      }

      const actionBtns = el("div", { style: "display:flex;flex-wrap:wrap;gap:0.35rem;" },
        el("button", {
          class: "sw-btn small", type: "button", text: "复制 LaTeX",
          onclick: async () => {
            try {
              await navigator.clipboard.writeText(displayedLatex);
              const st = document.getElementById("sw-hw-status");
              if (st) { st.className = "sw-status ok"; st.textContent = "已复制 LaTeX 源码"; }
            } catch { /* ignore */ }
          },
        }),
        el("button", {
          class: "sw-btn small", type: "button", text: "下载 .tex",
          onclick: () => {
            const blob = new Blob([displayedLatex], { type: "application/x-tex;charset=utf-8" });
            const url = URL.createObjectURL(blob);
            const a = el("a", { href: url, download: `${displayedStem}.tex` });
            a.click();
            URL.revokeObjectURL(url);
          },
        }),
        el("button", {
          class: "sw-btn small", type: "button", id: "sw-hw-open-overleaf", text: "🟢 在 Overleaf 打开",
          onclick: () => openInOverleaf(displayedStem, displayedLatex),
        }),
      );

      if (caps.tex_compiler_available) {
        actionBtns.append(el("button", {
          class: "sw-btn small primary", type: "button", id: "sw-hw-compile-pdf",
          disabled: state.busyCompile,
          text: state.busyCompile ? "本地编译中…" : "🔨 本地编译 PDF (XeLaTeX / pdfLaTeX)",
          onclick: () => compileLatexNow(displayedLatex, { switchToPdf: true }),
        }));
      }

      // 3-way view mode switcher: KaTeX Rendered Web Document | Compiled PDF Preview | Editable .tex Source
      const pdfReady = Boolean(state.hwCompiledPdf && state.hwCompiledPdf.ok && state.hwCompiledPdfUrl);
      const viewTabs = el("div", { class: "sw-kind-pills", id: "sw-hw-view-tabs", style: "margin:0.75rem 0 0.45rem;" },
        el("button", {
          type: "button", id: "sw-hw-view-rendered",
          class: "sw-pill" + (state.hwViewMode === "rendered" ? " active" : ""),
          text: "📖 网页公式排版预览",
          onclick: () => { state.hwViewMode = "rendered"; renderWorkbench(); },
        }),
        caps.tex_compiler_available ? el("button", {
          type: "button", id: "sw-hw-view-pdf",
          class: "sw-pill" + (state.hwViewMode === "pdf" ? " active" : ""),
          text: state.busyCompile ? "⏳ 编译 PDF 中…" : (pdfReady ? `📄 编译版 PDF 预览 (✓ ${state.hwCompiledPdf.compiler})` : "📄 编译版 PDF 预览"),
          onclick: () => {
            state.hwViewMode = "pdf";
            if (!pdfReady && !state.busyCompile) compileLatexNow(displayedLatex, { switchToPdf: true });
            else renderWorkbench();
          },
        }) : null,
        el("button", {
          type: "button", id: "sw-hw-view-source",
          class: "sw-pill" + (state.hwViewMode === "source" ? " active" : ""),
          text: "⌨️ 编辑 .tex 源码",
          onclick: () => { state.hwViewMode = "source"; renderWorkbench(); },
        }),
      );

      outWrap.append(
        el("div", { style: "display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:0.4rem;margin-top:0.75rem;" },
          el("h3", { style: "margin:0;font-size:0.92rem;", text: activeSeg ? `📄 分段 LaTeX 成品：${activeSeg.label}` : "📄 手写转 LaTeX 排版与编译成品" }),
          actionBtns,
        ),
        viewTabs,
      );

      if (state.hwCompiledPdf) {
        const cp = state.hwCompiledPdf;
        const pdfActions = el("div", { style: "display:flex;flex-wrap:wrap;gap:0.35rem;" });
        if (cp.ok && state.hwCompiledPdfUrl) {
          if (state.hwViewMode !== "pdf") {
            pdfActions.append(el("button", {
              class: "sw-btn small", type: "button", id: "sw-hw-open-pdf-tab", text: "📄 查看内嵌 PDF",
              onclick: () => { state.hwViewMode = "pdf"; renderWorkbench(); },
            }));
          }
          pdfActions.append(
            el("a", {
              class: "sw-btn small", href: state.hwCompiledPdfUrl, target: "_blank", rel: "noopener",
              text: "↗ 新窗口打开",
            }),
            el("a", {
              class: "sw-btn small primary", id: "sw-hw-download-pdf",
              href: state.hwCompiledPdfUrl, download: `${displayedStem}_compiled.pdf`,
              text: "📥 下载编译好的 PDF",
            }),
          );
        }
        const banner = el("div", {
          id: "sw-hw-compile-result",
          class: cp.ok ? "sw-feedback-banner" : "sw-batch-report",
          style: "margin-top:0.45rem;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:0.5rem;",
        },
          el("div", {},
            el("strong", {
              text: cp.ok
                ? `✅ 本地 ${cp.compiler} 编译成功！（${(cp.pdf_bytes_len / 1024).toFixed(1)} KB · ${(cp.latency_ms / 1000).toFixed(1)}s）`
                : `⚠️ 本地 ${cp.compiler} 编译报错（可切到「编辑 .tex 源码」微调后重试）`,
            }),
            cp.log_excerpt ? el("div", { style: "font-size:0.78rem;color:var(--ink-muted);margin-top:0.2rem;", text: cp.log_excerpt.slice(0, 220) }) : null,
          ),
          pdfActions,
        );
        outWrap.append(banner);
      }

      if (state.hwViewMode === "rendered") {
        outWrap.append(renderLatexDocument(displayedLatex));
      } else if (state.hwViewMode === "pdf") {
        if (pdfReady) {
          outWrap.append(
            el("div", { class: "sw-pdf-wrap" },
              el("iframe", {
                class: "sw-pdf-frame",
                id: "sw-hw-pdf-frame",
                src: state.hwCompiledPdfUrl,
                title: "Compiled LaTeX PDF Preview",
              }),
            ),
          );
        } else {
          outWrap.append(el("div", { class: "sw-empty", style: "padding:1.5rem;" },
            el("p", { text: state.busyCompile ? "正在调用本地 XeLaTeX / pdfLaTeX 编译 PDF…" : "点击上方「本地编译 PDF」按钮生成实时内嵌 PDF 预览。" }),
          ));
        }
      } else {
        const editor = el("textarea", {
          class: "sw-latex-editor",
          id: "sw-hw-latex-pre",
          oninput: (e) => {
            if (activeSeg) activeSeg.latex = e.target.value;
            else r.latex = e.target.value;
          },
        });
        editor.value = displayedLatex;
        outWrap.append(editor);
      }

      body.append(outWrap);
    }

    return body;
  }

  // =========================================================================
  // Tab: Pre-Class 10-Min Preview (Codex x Claude Code Converged Design)
  // =========================================================================

  function buildEpsilonIntuitionWidget() {
    const details = el("details", { class: "sw-eps-card", id: "sw-eps-widget", open: true });
    const summary = el("summary", { text: "🎛️ 拖动 ε 看 N(ε) 与上确界邻域动态变化（打破符号恐惧 · 直观理解 ∀ε>0, ∃N）" });
    const svgNs = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(svgNs, "svg");
    svg.setAttribute("class", "sw-eps-svg");
    svg.setAttribute("viewBox", "0 0 600 175");
    const readout = el("div", { style: "font-size:0.82rem;color:var(--ink-muted);margin-top:0.35rem;" });

    function draw(eps) {
      while (svg.firstChild) svg.removeChild(svg.firstChild);
      const W = 600, H = 175, padL = 42, padR = 16, padT = 16, padB = 26;
      const plotW = W - padL - padR, plotH = H - padT - padB;
      // Sequence a_n = 1 + (-1)^n / n approaching L = 1 (n = 1..28), y in [0, 2.05]
      const yToPx = (y) => padT + plotH * (1 - y / 2.05);
      const xToPx = (n) => padL + ((n - 1) / 27) * plotW;
      const yL = yToPx(1.0);
      const yTop = yToPx(Math.min(2.02, 1.0 + eps));
      const yBot = yToPx(Math.max(0.02, 1.0 - eps));
      const N_thresh = Math.ceil(1.0 / eps);

      const mk = (tag, attrs) => {
        const node = document.createElementNS(svgNs, tag);
        for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
        return node;
      };
      // Shaded epsilon tube (L - eps, L + eps)
      svg.append(mk("rect", { x: padL, y: yTop, width: plotW, height: Math.max(2, yBot - yTop), fill: "#2e8b57", "fill-opacity": "0.18" }));
      // Limit line L = 1
      svg.append(mk("line", { x1: padL, y1: yL, x2: W - padR, y2: yL, stroke: "#2e8b57", "stroke-width": "1.5", "stroke-dasharray": "5,4" }));
      // Axes
      svg.append(mk("line", { x1: padL, y1: padT, x2: padL, y2: H - padB, stroke: "currentColor", "stroke-opacity": "0.35" }));
      svg.append(mk("line", { x1: padL, y1: H - padB, x2: W - padR, y2: H - padB, stroke: "currentColor", "stroke-opacity": "0.35" }));

      // Threshold vertical guide x = N(eps)
      if (N_thresh <= 28) {
        const xN = xToPx(N_thresh);
        svg.append(mk("line", { x1: xN, y1: padT, x2: xN, y2: H - padB, stroke: "#d97706", "stroke-width": "1.6", "stroke-dasharray": "3,3" }));
        const lbl = mk("text", { x: Math.min(W - 62, xN + 4), y: padT + 12, fill: "#d97706", "font-size": "11", "font-weight": "700" });
        lbl.textContent = `N = ${N_thresh}`;
        svg.append(lbl);
      }

      // Labels for L, L+eps, L-eps
      const tL = mk("text", { x: 6, y: yL + 4, fill: "#2e8b57", "font-size": "11", "font-weight": "700" });
      tL.textContent = "L=1";
      svg.append(tL);

      // Plot points a_n = 1 + (-1)^n / n
      for (let n = 1; n <= 28; n++) {
        const val = 1.0 + (n % 2 === 0 ? 1.0 : -1.0) / n;
        const inside = Math.abs(val - 1.0) < eps;
        svg.append(mk("circle", {
          cx: xToPx(n).toFixed(1),
          cy: yToPx(val).toFixed(1),
          r: inside ? "3.6" : "4.2",
          fill: inside ? "#2e8b57" : "#c0392b",
        }));
      }

      readout.replaceChildren(
        renderInline(`当前容差 $\\varepsilon = ${eps.toFixed(2)}$：取门槛 $N(\\varepsilon) = \\lceil 1/\\varepsilon \\rceil = ${N_thresh}$，所有 $n > ${N_thresh}$ 的绿点全部落入绿色带宽 $(1-${eps.toFixed(2)},\\, 1+${eps.toFixed(2)})$ 内（红色为 $n \\le ${N_thresh}$ 的早期点）。`),
      );
    }

    const slider = el("input", {
      type: "range", id: "sw-eps-slider", min: "0.05", max: "0.50", step: "0.01", value: String(state.prevEpsVal),
      style: "width:220px;vertical-align:middle;",
      oninput: (e) => {
        state.prevEpsVal = Number(e.target.value) || 0.22;
        draw(state.prevEpsVal);
      },
    });
    draw(state.prevEpsVal);

    details.append(
      summary,
      el("div", { style: "display:flex;flex-wrap:wrap;align-items:center;gap:0.6rem;margin-top:0.45rem;font-size:0.82rem;" },
        el("span", {}, renderInline("示例数列 $a_n = 1 + \\frac{(-1)^n}{n} \\to 1$ · 拖动容差 $\\varepsilon$：")),
        slider,
      ),
      svg,
      readout,
    );
    return details;
  }

  function buildPreviewTab() {
    const snap = state.snapshot;
    const previews = snap.previews || [];
    const materials = snap.materials || [];
    const body = el("div", { class: "sw-card-body" });
    const statusLine = el("p", { class: "sw-status", id: "sw-prev-status" });

    // Helper: estimate printed book page offset from Chapter 1 bookmark if present
    const estimateOffsetForMat = (mid) => {
      const m = materials.find(x => x.material_id === mid);
      if (!m) return 0;
      const ch1 = materials.find(x => /第一章|第\s*1\s*章|Chapter\s*1\b/i.test(x.title || "") && (x.page_start || 0) > 1);
      return ch1 ? (ch1.page_start - 1) : 0;
    };

    if (!state.prevMatId && materials.length) {
      const firstBook = materials.find(m => m.kind === "textbook" && /第一章|第\s*1\s*章|Chapter\s*1/i.test(m.title || ""))
        || materials.find(m => m.kind === "textbook")
        || materials[0];
      state.prevMatId = firstBook.material_id;
      const est = estimateOffsetForMat(state.prevMatId);
      if (est > 0 && state.prevOffset === "") state.prevOffset = String(est);
    }

    const matSel = el("select", {
      class: "sw-select", id: "sw-prev-mat", style: "flex:1;min-width:210px;",
      onchange: (e) => {
        state.prevMatId = e.target.value;
        const est = estimateOffsetForMat(state.prevMatId);
        if (est > 0) state.prevOffset = String(est);
        renderWorkbench();
      },
    }, el("option", { value: "", text: "— 按主题自由生成（不绑定具体教材页）—" }));
    for (const m of materials) {
      const span = (m.page_start && m.page_end) ? ` [PDF p.${m.page_start}-${m.page_end}]` : ` (${m.page_count}p)`;
      matSel.append(el("option", { value: m.material_id, text: `${m.title}${span}`, selected: m.material_id === state.prevMatId }));
    }

    const pageKindSel = el("select", {
      class: "sw-select", id: "sw-prev-page-kind", style: "width:auto;",
      onchange: (e) => { state.prevPageKind = e.target.value; },
    },
      el("option", { value: "book", text: "📖 纸书页码 (自动换算PDF)", selected: state.prevPageKind === "book" }),
      el("option", { value: "pdf", text: "📄 PDF 物理页码", selected: state.prevPageKind === "pdf" }),
    );
    const pagesIn = el("input", {
      class: "sw-input", id: "sw-prev-pages", style: "width:105px;",
      value: state.prevPages, placeholder: "如 4-5",
      oninput: (e) => { state.prevPages = e.target.value; },
    });
    const offsetIn = el("input", {
      class: "sw-input", id: "sw-prev-offset", type: "number", min: "0", max: "200", style: "width:76px;",
      value: state.prevOffset, placeholder: "0",
      title: "PDF物理页码 - 纸书页码（如封面+目录11页则填11，纸书p.4自动对应PDF p.15）",
      oninput: (e) => { state.prevOffset = e.target.value; },
    });
    const topicIn = el("input", {
      class: "sw-input", id: "sw-prev-topic", style: "flex:1;min-width:170px;",
      value: state.prevTopic, placeholder: "本节主题（可选，如：§2 数集·确界原理 / 数列极限）",
      oninput: (e) => { state.prevTopic = e.target.value; },
    });
    const genBtn = el("button", {
      class: "sw-btn primary", type: "button", id: "sw-prev-gen",
      disabled: state.busyPreview,
      text: state.busyPreview ? "正在生成 10 分钟预习卡…" : "🚀 生成 10 分钟课前预习卡",
      onclick: async () => {
        state.busyPreview = true;
        state.lastPreviewResult = null;
        renderWorkbench();
        try {
          const offsetNum = state.prevOffset !== "" ? Number(state.prevOffset) : undefined;
          const res = await api(`/api/study/courses/${state.activeId}/previews`, {
            body: {
              material_id: state.prevMatId || undefined,
              pages: state.prevPages.trim(),
              page_kind: state.prevPageKind,
              book_page_offset: Number.isFinite(offsetNum) ? offsetNum : undefined,
              topic: state.prevTopic.trim() || undefined,
              minutes: 10,
              ui_language: state.lang,
              ...selectedModelFields(),
            },
          });
          state.busyPreview = false;
          state.activePreviewId = res.preview.preview_id;
          state.prevAnswers = {};
          state.prevReasons = {};
          state.prevCheckedQs = {};
          state.prevCustomQ = "";
          state.prevActiveAnchorIdx = 0;
          await refreshCourses(state.activeId, res.snapshot);
        } catch (err) {
          state.busyPreview = false;
          renderWorkbench();
          const st = document.getElementById("sw-prev-status");
          if (st) { st.className = "sw-status err"; st.textContent = err.message; }
        }
      },
    });

    body.append(
      el("div", { class: "sw-sprint-box", id: "sw-preview-controls" },
        el("div", { style: "font-weight:700;font-size:0.9rem;" }, "📖 课前 10 分钟防掉线预习（三卡闭环：2分钟定义+原页图核验 · 5分钟反例与证明步诊断 · 3分钟带疑问进教室）"),
        el("div", { class: "sw-note-toolbar", style: "margin:0;" }, matSel, pageKindSel, pagesIn,
          el("span", { style: "font-size:0.78rem;color:var(--ink-muted);", text: "纸书偏移:" }), offsetIn,
        ),
        el("div", { class: "sw-note-toolbar", style: "margin:0;" }, topicIn, genBtn),
      ),
      statusLine,
    );

    if (!previews.length) {
      body.append(el("div", { class: "sw-empty" },
        el("h3", { text: "📖 选定明天要讲的章节页码，10 分钟搞懂直觉与防踩坑" }),
        el("p", { text: "支持按老师报的「纸书页码」自动换算 PDF 物理页码、并排显示扫描原页核对 ∀/∃ 符号；预习答错的证明步骤会记为 preview_gap，课后苏格拉底助教优先帮你补齐！" }),
      ));
      return body;
    }

    if (!previews.some(p => p.preview_id === state.activePreviewId)) {
      state.activePreviewId = previews[0].preview_id;
    }
    const picker = el("div", { class: "sw-note-picker" });
    for (const pv of previews) {
      const gapTag = (pv.preview_gaps || []).length ? ` (盲区 ${pv.preview_gaps.length})` : (pv.status === "completed" ? " ✓" : "");
      picker.append(el("button", {
        type: "button",
        class: "sw-pill" + (pv.preview_id === state.activePreviewId ? " active" : ""),
        text: pv.title + gapTag,
        onclick: () => {
          state.activePreviewId = pv.preview_id;
          state.prevAnswers = { ...(pv.answers || {}) };
          state.prevActiveAnchorIdx = 0;
          state.lastPreviewResult = null;
          renderWorkbench();
        },
      }));
    }
    body.append(picker);

    const active = previews.find(p => p.preview_id === state.activePreviewId) || previews[0];
    const pack = active.pack || {};
    const anchors = active.anchors || [];
    const curAnchor = anchors[state.prevActiveAnchorIdx] || anchors[0] || null;
    const savedAnswers = Object.keys(state.prevAnswers).length ? state.prevAnswers : (active.answers || {});
    const gapMap = {};
    for (const g of (active.preview_gaps || [])) gapMap[g.check_id] = g;
    const prevPdfSlot = el("div");

    // Top metadata & export bar
    const headRow = el("div", { style: "display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:0.4rem;margin-bottom:0.75rem;" },
      el("div", { style: "display:flex;flex-wrap:wrap;gap:0.35rem;align-items:center;" },
        el("strong", { text: active.title }),
        el("span", { class: "sw-tag muted", text: active.generated_by }),
        active.book_page_offset > 0 ? el("span", { class: "sw-tag", text: `📐 双页码校准：PDF = 纸书 + ${active.book_page_offset}` }) : null,
        (active.preview_gaps || []).length
          ? el("span", { class: "sw-tag open", text: `⚠️ 已同步 ${active.preview_gaps.length} 个课前盲区至个人档案` })
          : (active.status === "completed" ? el("span", { class: "sw-tag mastered", text: "✓ 预习诊断全过关" }) : null),
      ),
      el("div", { style: "display:flex;flex-wrap:wrap;gap:0.35rem;" },
        (state.localLatex && state.localLatex.tex_compiler_available) ? el("button", {
          class: "sw-btn small", type: "button", id: "sw-prev-export-pdf", text: "🖨️ 导出预习单 A4 PDF",
          onclick: async () => {
            const md = [
              `# ${active.title}`,
              "## 1. 一分钟破冰直觉", pack.intuition || "",
              "## 2. 核心定义与定理", pack.formal_definition || "",
              "## 3. 逆向证明拆步脚手架", pack.proof_scaffold || "",
              "## 4. 课前反例与证明步自测",
              ...(pack.checks || []).map((c, i) => `- **Q${i + 1} [${c.step_label}]**：${c.prompt} → **答案 ${c.answer}**：${c.explanation}`),
              "## 5. 带着进教室的疑问",
              ...((active.classroom_questions || []).length ? active.classroom_questions : (pack.suggested_questions || [])).map(q => `- ${q}`),
            ].join("\n\n");
            const cres = await api(`/api/study/courses/${state.activeId}/export/pdf`, { body: { title: active.title, markdown: md } });
            if (cres.ok && cres.pdf_base64) {
              const bin = atob(cres.pdf_base64);
              const arr = new Uint8Array(bin.length);
              for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
              const url = URL.createObjectURL(new Blob([arr], { type: "application/pdf" }));
              prevPdfSlot.replaceChildren(el("div", { class: "sw-feedback-banner", style: "display:flex;justify-content:space-between;align-items:center;" },
                el("strong", { text: `✅ 预习单 A4 PDF 已编译（${cres.compiler} · ${(cres.pdf_bytes_len / 1024).toFixed(1)} KB · ${(cres.latency_ms / 1000).toFixed(1)}s）` }),
                el("a", { class: "sw-btn small primary", href: url, download: `${active.topic.replace(/[^\w\u4e00-\u9fff-]+/g, "_")}_预习单A4.pdf`, text: "📥 下载 A4 PDF" }),
              ));
            }
          },
        }) : null,
        el("button", {
          class: "sw-btn danger", type: "button", text: T("del"),
          onclick: async () => {
            const res = await api(`/api/study/courses/${state.activeId}/previews/${active.preview_id}`, { method: "DELETE" });
            state.activePreviewId = null;
            await refreshCourses(state.activeId, res.snapshot);
          },
        }),
      ),
    );
    body.append(headRow, prevPdfSlot);

    // Card ①: 2-Min Intuition + Core Definition + Symbol Scanner + Side-by-Side Original Scan Page!
    const defLeft = el("div", {},
      el("h3", { text: "① 2 分钟破冰直觉 & 核心定义（拒绝上课第 10 分钟掉线）" }),
      pack.intuition ? el("div", { style: "padding:0.55rem 0.75rem;border-radius:6px;background:var(--accent-soft);margin-bottom:0.6rem;font-size:0.86rem;" },
        el("strong", { text: "💡 直觉与历史钩子：" }), renderInline(pack.intuition),
      ) : null,
      pack.formal_definition ? renderMarkdown(pack.formal_definition) : null,
    );
    if (pack.symbols && pack.symbols.length) {
      const symGrid = el("div", { class: "sw-sym-grid" });
      for (const s of pack.symbols) {
        symGrid.append(el("div", { class: "sw-sym-item" },
          el("strong", {}, renderInline(s.symbol || "")),
          el("span", { style: "color:var(--ink-muted);" }, renderInline(s.meaning || "")),
        ));
      }
      defLeft.append(el("div", { style: "font-size:0.8rem;font-weight:700;margin-top:0.45rem;", text: "🔤 本节生疏符号扫盲：" }), symGrid);
    }
    if (pack.proof_scaffold) {
      defLeft.append(
        el("div", { style: "margin-top:0.55rem;padding:0.55rem 0.75rem;border-left:3px solid var(--good);background:var(--surface-sunken);border-radius:4px;font-size:0.85rem;" },
          renderMarkdown(pack.proof_scaffold),
        ),
      );
    }

    const card1 = el("div", { class: "sw-prev-card", id: "sw-prev-card-1" });
    if (curAnchor && curAnchor.image_url) {
      const scanImg = el("img", {
        class: "sw-scan-img",
        id: "sw-prev-scan-img",
        src: curAnchor.image_url,
        alt: `Textbook Scan Book p.${curAnchor.book_page} / PDF p.${curAnchor.pdf_page}`,
        title: "点击放大原页扫描图核对 ∀ / ∃ / 上下标符号",
        onclick: () => {
          const zDlg = el("dialog", { class: "modal", style: "max-width:min(920px,95vw);" },
            el("div", { class: "modal-head" },
              el("h2", { text: `🔍 教材原页高清核验 · 纸书 p.${curAnchor.book_page}（PDF p.${curAnchor.pdf_page}）` }),
              el("button", { class: "sw-btn small", type: "button", text: "✕", onclick: () => { zDlg.close(); zDlg.remove(); } }),
            ),
            el("img", { src: curAnchor.image_url, style: "width:100%;max-height:76vh;object-fit:contain;background:#fff;border-radius:6px;" }),
          );
          document.body.append(zDlg);
          zDlg.showModal();
        },
      });
      const anchorBtns = el("div", { style: "display:flex;flex-wrap:wrap;justify-content:center;gap:0.25rem;margin-bottom:0.4rem;" },
        ...anchors.map((a, idx) => el("button", {
          type: "button",
          class: "sw-pill" + (idx === state.prevActiveAnchorIdx ? " active" : ""),
          text: `纸书p.${a.book_page} / PDF p.${a.pdf_page}`,
          onclick: () => { state.prevActiveAnchorIdx = idx; renderWorkbench(); },
        })),
      );
      const scanRight = el("div", { class: "sw-scan-box" },
        el("div", { style: "font-size:0.78rem;font-weight:700;margin-bottom:0.35rem;", text: "📄 扫描原页实景核验（点击放大核对 ∀/∃）" }),
        anchorBtns,
        scanImg,
      );
      card1.append(el("div", { class: "sw-prev-split" }, defLeft, scanRight));
    } else {
      card1.append(defLeft);
    }
    body.append(card1);

    // Interactive ε-N / Supremum visual slider for Math Analysis topics!
    if (pack.show_epsilon_widget) {
      body.append(buildEpsilonIntuitionWidget());
    }

    // Card ②: 5-Min Interactive Counterexample & Proof-Step Diagnosis -> preview_gap Closed Loop!
    const card2 = el("div", { class: "sw-prev-card", id: "sw-prev-card-2" },
      el("h3", { text: "② 5 分钟反例辨析 & 证明拆步微诊断（答错自动记为 preview_gap 注入课后辅导）" }),
    );
    const kindTagMap = { counterexample: "💣 反例辨析", proof_step: "🪜 证明步诊断", prerequisite: "🧭 前置体检" };
    for (let i = 0; i < (pack.checks || []).length; i++) {
      const ch = pack.checks[i];
      const isDone = active.status === "completed";
      const curChoice = savedAnswers[ch.id] || "";
      const isMiss = isDone && Boolean(gapMap[ch.id]);
      const isHit = isDone && !isMiss && Boolean(curChoice);
      const qBox = el("div", { class: "sw-quiz-q" + (isHit ? " correct" : (isMiss ? " wrong" : "")) },
        el("div", { style: "display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:0.35rem;margin-bottom:0.35rem;" },
          el("div", { style: "display:flex;flex-wrap:wrap;gap:0.3rem;align-items:center;" },
            el("span", { class: "sw-tag", text: kindTagMap[ch.kind] || "诊断题" }),
            el("strong", { text: ch.step_label || `第 ${i + 1} 题` }),
            ch.book_page ? el("span", { class: "sw-tag muted", text: `锚点：纸书p.${ch.book_page}/PDF p.${ch.pdf_page}` }) : null,
          ),
          isDone ? el("span", { class: "sw-tag " + (isHit ? "mastered" : "open"), text: isHit ? "✓ 已过关" : "⚠️ 已记入预习盲区" }) : null,
        ),
        renderMarkdown(ch.prompt),
      );
      const optsWrap = el("div", { class: "sw-quiz-opts" });
      for (const opt of (ch.options || [])) {
        const m = opt.match(/^\s*([A-D])/i);
        const val = m ? m[1].toUpperCase() : opt;
        optsWrap.append(el("label", { class: "sw-quiz-opt" },
          el("input", {
            type: "radio",
            name: `prev_${active.preview_id}_${ch.id}`,
            value: val,
            checked: curChoice.toUpperCase() === val,
            onchange: () => { state.prevAnswers[ch.id] = val; },
          }),
          el("span", {}, renderInline(opt)),
        ));
      }
      qBox.append(optsWrap);
      if (isDone) {
        qBox.append(el("div", { style: "margin-top:0.5rem;padding-top:0.45rem;border-top:1px dashed var(--rule);font-size:0.84rem;" },
          el("strong", { text: `解析（正确答案 ${ch.answer}）：` }),
          renderInline(ch.explanation || ""),
        ));
      }
      card2.append(qBox);
    }

    // Card ③: 3-Min Circled Classroom Doubts + 1-Click Handoff to Post-Class Socratic Tutor!
    const suggested = pack.suggested_questions || [];
    const existingQs = active.classroom_questions || [];
    const qChecksWrap = el("div", { style: "display:grid;gap:0.35rem;margin-bottom:0.55rem;" });
    for (const sq of suggested) {
      const checked = state.prevCheckedQs[sq] !== undefined ? state.prevCheckedQs[sq] : existingQs.includes(sq);
      qChecksWrap.append(el("label", { class: "sw-quiz-opt", style: "padding:0.4rem 0.65rem;" },
        el("input", {
          type: "checkbox", checked,
          onchange: (e) => { state.prevCheckedQs[sq] = Boolean(e.target.checked); },
        }),
        el("span", {}, renderInline(sq)),
      ));
    }
    const customQIn = el("input", {
      class: "sw-input", id: "sw-prev-custom-q",
      value: state.prevCustomQ,
      placeholder: "再圈一个你上课想听老师重点讲的疑问（可选）…",
      oninput: (e) => { state.prevCustomQ = e.target.value; },
    });

    const submitPreviewBtn = el("button", {
      class: "sw-btn primary", type: "button", id: "sw-prev-submit",
      disabled: state.busyPreviewSubmit,
      text: state.busyPreviewSubmit ? "正在诊断并同步盲区…" : "✅ 提交预习诊断 & 同步盲区到课后辅导",
      onclick: async () => {
        state.busyPreviewSubmit = true;
        renderWorkbench();
        try {
          const pickedQs = suggested.filter(sq => (state.prevCheckedQs[sq] !== undefined ? state.prevCheckedQs[sq] : existingQs.includes(sq)));
          if (state.prevCustomQ.trim()) pickedQs.push(state.prevCustomQ.trim());
          const res = await api(`/api/study/courses/${state.activeId}/previews/${active.preview_id}`, {
            method: "PATCH",
            body: {
              answers: savedAnswers,
              reasons: state.prevReasons,
              classroom_questions: pickedQs,
            },
          });
          state.busyPreviewSubmit = false;
          state.lastPreviewResult = res;
          await refreshCourses(state.activeId, res.snapshot);
        } catch (err) {
          state.busyPreviewSubmit = false;
          renderWorkbench();
          const st = document.getElementById("sw-prev-status");
          if (st) { st.className = "sw-status err"; st.textContent = err.message; }
        }
      },
    });

    const jumpChatBtn = el("button", {
      class: "sw-btn", type: "button", id: "sw-prev-to-chat",
      text: "💬 带着预习盲区与原页进入苏格拉底答疑",
      onclick: () => {
        const gaps = active.preview_gaps || [];
        const qs = active.classroom_questions || [];
        const anchorTxt = curAnchor ? `（纸书 p.${curAnchor.book_page} / PDF p.${curAnchor.pdf_page}）` : "";
        let prompt = `我刚预习完《${active.topic}》${anchorTxt}。`;
        if (gaps.length) {
          prompt += `我在预习诊断的「${gaps.map(g => g.step).join("、")}」这一步卡住了，请直接针对这个证明步骤用苏格拉底方式一步步追问并带我补齐！`;
        } else if (qs.length) {
          prompt += `我带着这个课堂疑问来请你引导：${qs[0]}`;
        } else {
          prompt += `请用苏格拉底方式抽考我这节最容易踩坑的定义与反例！`;
        }
        state.chatDraft = prompt;
        state.activeTab = "chat";
        renderWorkbench();
        const box = document.getElementById("sw-chat-input");
        if (box) { box.value = prompt; box.focus(); }
      },
    });

    if (state.lastPreviewResult && state.lastPreviewResult.preview && state.lastPreviewResult.preview.preview_id === active.preview_id) {
      const lr = state.lastPreviewResult;
      card2.append(el("div", { class: "sw-feedback-banner", id: "sw-prev-result-banner", style: "margin-top:0.55rem;" },
        el("strong", {
          text: lr.preview_gaps.length
            ? `🔁 预习诊断完成（${lr.correct_count}/${lr.total_checks} 过关）！已将 ${lr.preview_gaps.length} 个薄弱步骤（${lr.preview_gaps.map(g => g.step).join("、")}）写入个人档案，课后苏格拉底助教将优先追问！`
            : `🎉 预习诊断全部过关（${lr.correct_count}/${lr.total_checks}）！你可以带着下方疑问轻松进教室听课。`,
        }),
      ));
    }

    const card3 = el("div", { class: "sw-prev-card", id: "sw-prev-card-3" },
      el("h3", { text: "③ 3 分钟圈出上课想问的疑问 → 课后无缝接入苏格拉底答疑" }),
      qChecksWrap,
      customQIn,
      el("div", { style: "display:flex;flex-wrap:wrap;justify-content:space-between;gap:0.5rem;margin-top:0.75rem;" },
        submitPreviewBtn,
        jumpChatBtn,
      ),
    );

    body.append(card2, card3);
    return body;
  }

  // =========================================================================
  // Study-Tool Ecosystem Hub: Obsidian (.zip+.canvas), Notion/Yuque (.csv),
  // Overleaf direct launch, Interactive Mindmap, 2-Host Podcast & Pomodoro!
  // =========================================================================

  function downloadTextFile(filename, content, mime = "text/plain;charset=utf-8") {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = el("a", { href: url, download: filename });
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 4000);
  }

  async function openInOverleaf(title, content) {
    if (!state.activeId || !content) return;
    try {
      const res = await api(`/api/study/courses/${state.activeId}/export/overleaf`, {
        body: { title: title || "SyllabusGuard_Notes", content },
      });
      const form = document.createElement("form");
      form.method = "POST";
      form.action = res.overleaf_docs_url || "https://www.overleaf.com/docs";
      form.target = "_blank";
      form.style.display = "none";
      const fSnip = document.createElement("textarea");
      fSnip.name = "encoded_snip";
      fSnip.value = encodeURIComponent(res.latex || "");
      const fName = document.createElement("input");
      fName.type = "hidden";
      fName.name = "snip_name";
      fName.value = res.filename || "notes.tex";
      form.append(fSnip, fName);
      document.body.append(form);
      form.submit();
      form.remove();
    } catch (err) {
      alert(err.message);
    }
  }

  async function downloadObsidianVault() {
    if (!state.activeId) return;
    const st = document.getElementById("sw-eco-status");
    if (st) { st.className = "sw-status"; st.textContent = "正在打包 Obsidian 双链知识库与 .canvas 画布…"; }
    try {
      const res = await api(`/api/study/courses/${state.activeId}/export/obsidian`);
      const bin = atob(res.zip_base64);
      const arr = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
      const url = URL.createObjectURL(new Blob([arr], { type: "application/zip" }));
      const a = el("a", { href: url, download: res.filename || "Obsidian_Vault.zip" });
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 4000);
      if (st) {
        st.className = "sw-status ok";
        st.textContent = `✅ 已导出 Obsidian 双链库 ${res.filename}（含 ${res.file_count} 个文件与原生 .canvas 空间导图，解压后在 Obsidian 打开文件夹即可！）`;
      }
      const dlg = el("dialog", { class: "modal", id: "sw-obsidian-modal", style: "max-width:min(680px,92vw);" },
        el("div", { class: "modal-head" },
          el("h2", { text: `🟣 已导出 Obsidian 双链知识库（${res.file_count} 个文件）` }),
          el("button", { class: "sw-btn small", type: "button", text: "✕", onclick: () => { dlg.close(); dlg.remove(); } }),
        ),
        el("p", { style: "font-size:0.84rem;color:var(--ink-muted);margin:0 0 0.6rem;", text: "解压后用 Obsidian「打开本地仓库」，即可直接看到 00_课程主页_MOC.md 双链总览、00_课程知识全景.canvas 空间画布、课前预习、错题本 Callouts 与智能笔记！" }),
        el("ul", { class: "sw-diff-list", style: "max-height:46vh;overflow-y:auto;" },
          ...(res.files || []).slice(0, 24).map(f => el("li", { text: f })),
        ),
      );
      document.body.append(dlg);
      dlg.showModal();
    } catch (err) {
      if (st) { st.className = "sw-status err"; st.textContent = err.message; }
    }
  }

  async function downloadNotionBoard() {
    if (!state.activeId) return;
    const st = document.getElementById("sw-eco-status");
    try {
      const res = await api(`/api/study/courses/${state.activeId}/export/notion`);
      downloadTextFile(res.filename || "Notion_Yuque_Board.csv", res.csv_content || "", "text/csv;charset=utf-8");
      if (st) {
        st.className = "sw-status ok";
        st.textContent = `✅ 已导出 Notion / 语雀通用看板 ${res.filename}（共 ${res.row_count} 行，UTF-8 BOM 零乱码，直接导入 Notion Database 或语雀数据表！）`;
      }
    } catch (err) {
      if (st) { st.className = "sw-status err"; st.textContent = err.message; }
    }
  }

  function togglePomodoroTimer() {
    if (state.pomoRunning) {
      state.pomoRunning = false;
      if (state.pomoTimerId) { clearInterval(state.pomoTimerId); state.pomoTimerId = null; }
      renderModeBar();
      return;
    }
    state.pomoRunning = true;
    state.pomoTimerId = setInterval(() => {
      if (state.pomoRemainingSec > 0) {
        state.pomoRemainingSec -= 1;
        const clk = document.getElementById("sw-pomo-clock");
        if (clk) {
          const mm = String(Math.floor(state.pomoRemainingSec / 60)).padStart(2, "0");
          const ss = String(state.pomoRemainingSec % 60).padStart(2, "0");
          clk.textContent = `🍅 ${mm}:${ss}`;
        }
      } else {
        clearInterval(state.pomoTimerId);
        state.pomoTimerId = null;
        state.pomoRunning = false;
        state.pomoRemainingSec = state.pomoTotalMin * 60;
        logPomodoroCheckin(state.pomoTotalMin);
      }
    }, 1000);
    renderModeBar();
  }

  async function logPomodoroCheckin(minutes = 25, topic = "") {
    if (!state.activeId || state.busyPomoLog) return;
    state.busyPomoLog = true;
    try {
      const effTopic = topic || (state.snapshot && state.snapshot.course && state.snapshot.course.title) || "专注学习";
      const res = await api(`/api/study/courses/${state.activeId}/focus-sessions`, {
        body: { topic: effTopic, minutes: Number(minutes) || 25, mode: "pomodoro" },
      });
      state.busyPomoLog = false;
      state.pomoRunning = false;
      if (state.pomoTimerId) { clearInterval(state.pomoTimerId); state.pomoTimerId = null; }
      state.pomoRemainingSec = state.pomoTotalMin * 60;
      await refreshCourses(state.activeId, res.snapshot);
      const st = document.getElementById("sw-eco-status");
      if (st) { st.className = "sw-status ok"; st.textContent = `🍅 已记录 ${minutes} 分钟番茄专注打卡，学习热力图已点亮！`; }
    } catch (err) {
      state.busyPomoLog = false;
      renderModeBar();
    }
  }

  function stopPodcastSpeech() {
    state.podPlaying = false;
    state.podSpeakIdx = -1;
    try {
      if (typeof window !== "undefined" && window.speechSynthesis) {
        window.speechSynthesis.cancel();
      }
    } catch { /* ignore */ }
  }

  function playPodcastTurns(turns, startIdx = 0) {
    if (!turns || !turns.length) return;
    stopPodcastSpeech();
    if (typeof window === "undefined" || !window.speechSynthesis || typeof SpeechSynthesisUtterance === "undefined") {
      const st = document.getElementById("sw-pod-status");
      if (st) { st.className = "sw-status err"; st.textContent = "当前浏览器不支持语音合成，可直接阅读下方双人脚本或下载 .md/.srt。"; }
      return;
    }
    state.podPlaying = true;
    const voices = window.speechSynthesis.getVoices ? window.speechSynthesis.getVoices() : [];
    const zhVoices = voices.filter(v => /zh|cmn|chinese/i.test(v.lang || v.name || ""));
    const enVoices = voices.filter(v => /en/i.test(v.lang || ""));

    function speakOne(idx) {
      if (!state.podPlaying || idx >= turns.length) {
        state.podPlaying = false;
        state.podSpeakIdx = -1;
        renderWorkbench();
        return;
      }
      state.podSpeakIdx = idx;
      renderWorkbench();
      const t = turns[idx];
      const text = t.spoken_text || t.text || "";
      const utt = new SpeechSynthesisUtterance(text);
      const isZh = /[\u4e00-\u9fff]/.test(text);
      utt.lang = isZh ? "zh-CN" : "en-US";
      utt.rate = state.podRate || 1.15;
      utt.pitch = t.role === "host_a" ? 0.94 : 1.12;
      const pool = isZh ? zhVoices : enVoices;
      if (pool.length >= 2) utt.voice = t.role === "host_a" ? pool[0] : pool[1];
      else if (pool.length === 1) utt.voice = pool[0];
      utt.onend = () => { if (state.podPlaying) speakOne(idx + 1); };
      utt.onerror = () => { if (state.podPlaying) speakOne(idx + 1); };
      window.speechSynthesis.speak(utt);
    }
    speakOne(startIdx);
  }

  async function ensureMindmapLoaded(force = false) {
    if (!state.activeId) return;
    if (!force && state.mindmapData && state.mindmapCourseId === state.activeId) return;
    if (state.busyMindmap) return;
    state.busyMindmap = true;
    try {
      const data = await api(`/api/study/courses/${state.activeId}/mindmap`);
      state.mindmapData = data;
      state.mindmapCourseId = state.activeId;
    } catch { /* ignore */ }
    state.busyMindmap = false;
    if (state.activeTab === "ecosystem") renderWorkbench();
  }

  function renderInteractiveMindmapSvg(mm) {
    const branches = (mm && mm.branches) || [];
    const NS = "http://www.w3.org/2000/svg";
    const rowH = 56;
    const totalH = Math.max(210, branches.length * rowH + 34);
    const W = 780;
    const svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", `0 0 ${W} ${totalH}`);
    svg.setAttribute("class", "sw-mm-svg");
    svg.setAttribute("id", "sw-mm-svg");

    const addSvg = (tag, attrs, textVal = null) => {
      const node = document.createElementNS(NS, tag);
      for (const [k, v] of Object.entries(attrs || {})) node.setAttribute(k, String(v));
      if (textVal !== null) node.textContent = textVal;
      return node;
    };

    const statusColors = {
      weak: { fill: "#fef2f2", stroke: "#dc2626", text: "#991b1b" },
      reviewing: { fill: "#fffbeb", stroke: "#d97706", text: "#92400e" },
      mastered: { fill: "#f0fdf4", stroke: "#16a34a", text: "#166534" },
      neutral: { fill: "#eff6ff", stroke: "#2563eb", text: "#1e3a8a" },
    };

    const rootY = Math.round(totalH / 2) - 24;
    const rootX = 14, rootW = 165, rootH = 48;

    // Draw edges & branch + leaf nodes
    branches.forEach((br, idx) => {
      const by = 18 + idx * rowH;
      const bx = 225, bw = 228, bh = 38;
      const col = statusColors[br.status] || statusColors.neutral;

      // Curved Bezier edge Root -> Branch
      const x1 = rootX + rootW, y1 = rootY + rootH / 2;
      const x2 = bx, y2 = by + bh / 2;
      const mx = (x1 + x2) / 2;
      svg.append(addSvg("path", {
        d: `M ${x1} ${y1} C ${mx} ${y1}, ${mx} ${y2}, ${x2} ${y2}`,
        fill: "none", stroke: col.stroke, "stroke-width": 1.8, opacity: "0.7",
      }));

      // Branch clickable group
      const bg = addSvg("g", { class: "sw-mm-node", "data-node-id": br.id });
      const isSel = state.selectedMapNode && state.selectedMapNode.id === br.id;
      bg.append(addSvg("rect", {
        x: bx, y: by, width: bw, height: bh, rx: 8,
        fill: col.fill, stroke: col.stroke, "stroke-width": isSel ? 2.8 : 1.5,
      }));
      const brLabel = (br.label || "").length > 18 ? (br.label || "").slice(0, 17) + "…" : (br.label || "");
      bg.append(addSvg("text", { x: bx + 10, y: by + 23, fill: col.text, "font-size": "12", "font-weight": "700" }, brLabel));
      bg.onclick = () => {
        state.selectedMapNode = {
          id: br.id, label: br.full_title || br.label, status: br.status,
          detail: br.page_span ? `章节范围：${br.page_span}` : "点击下方按钮一键发起专项预习/抽考/Mock",
          action_topic: br.action_topic || br.label, material_id: br.material_id || "",
        };
        renderWorkbench();
      };
      svg.append(bg);

      // Up to 2 compact child pills on the right
      const kids = (br.children || []).slice(0, 2);
      kids.forEach((ch, j) => {
        const kx = 486 + j * 144, kw = 136, kh = 30, ky = by + 4;
        const kcol = statusColors[ch.status] || statusColors.neutral;
        if (j === 0) {
          svg.append(addSvg("line", {
            x1: bx + bw, y1: by + bh / 2, x2: kx, y2: ky + kh / 2,
            stroke: kcol.stroke, "stroke-width": 1.3, opacity: "0.65",
          }));
        } else {
          svg.append(addSvg("line", {
            x1: kx - 8, y1: ky + kh / 2, x2: kx, y2: ky + kh / 2,
            stroke: kcol.stroke, "stroke-width": 1.2, opacity: "0.6",
          }));
        }
        const kg = addSvg("g", { class: "sw-mm-node", "data-node-id": ch.id });
        const kSel = state.selectedMapNode && state.selectedMapNode.id === ch.id;
        kg.append(addSvg("rect", {
          x: kx, y: ky, width: kw, height: kh, rx: 6,
          fill: kcol.fill, stroke: kcol.stroke, "stroke-width": kSel ? 2.6 : 1.2,
        }));
        const kTxt = (ch.label || "").length > 11 ? (ch.label || "").slice(0, 10) + "…" : (ch.label || "");
        kg.append(addSvg("text", { x: kx + 8, y: ky + 19, fill: kcol.text, "font-size": "11", "font-weight": "600" }, kTxt));
        kg.onclick = () => {
          state.selectedMapNode = {
            id: ch.id, label: ch.label, status: ch.status,
            detail: ch.detail || "", action_topic: ch.action_topic || ch.label,
            material_id: br.material_id || "",
          };
          renderWorkbench();
        };
        svg.append(kg);
      });
    });

    // Root node on the left
    const rg = addSvg("g", { class: "sw-mm-node" });
    rg.append(addSvg("rect", {
      x: rootX, y: rootY, width: rootW, height: rootH, rx: 10,
      fill: "#1e3a8a", stroke: "#1d4ed8", "stroke-width": 2,
    }));
    const rTitle = (mm.course_title || "Course").length > 11 ? (mm.course_title || "").slice(0, 10) + "…" : (mm.course_title || "Course");
    rg.append(addSvg("text", { x: rootX + 12, y: rootY + 22, fill: "#ffffff", "font-size": "12.5", "font-weight": "800" }, rTitle));
    const st = (mm.root && mm.root.stats) || {};
    rg.append(addSvg("text", { x: rootX + 12, y: rootY + 38, fill: "#bfdbfe", "font-size": "10" }, `资料${st.materials || 0} · 盲区${st.weak || 0} · 攻克${st.mastered || 0}`));
    svg.append(rg);

    return svg;
  }

  function buildEcosystemTab() {
    const snap = state.snapshot;
    const body = el("div", { class: "sw-panel-body" });
    const statusLine = el("p", { class: "sw-status", id: "sw-eco-status" });

    if (!state.mindmapData || state.mindmapCourseId !== state.activeId) {
      ensureMindmapLoaded(false);
    }

    // 1. Cross-Tool Ecosystem Export & Integration Hub (6 cards!)
    const firstNote = (snap.notes || [])[0] || null;
    const ecoGrid = el("div", { class: "sw-eco-grid", id: "sw-eco-grid" },
      el("div", { class: "sw-eco-card" },
        el("div", {}, el("strong", { text: "🟣 Obsidian 双链库 + Canvas" }), el("p", { text: "一键打包 MOC 主页、[[双链]]、错题 Callouts 与原生 .canvas 空间导图 (.zip)" })),
        el("button", { class: "sw-btn small primary", type: "button", id: "sw-eco-obsidian", text: "📦 导出 Obsidian Vault (.zip)", onclick: downloadObsidianVault }),
      ),
      el("div", { class: "sw-eco-card" },
        el("div", {}, el("strong", { text: "🃏 Anki 原生公式闪卡" }), el("p", { text: "自动转为 Anki MathJax \\(...\\) 格式 UTF-8 TSV，直接导入 FSRS 刷卡" })),
        el("button", { class: "sw-btn small", type: "button", id: "sw-eco-anki", text: "🃏 导出 Anki 闪卡 (.tsv)", onclick: () => downloadAnkiDeck("all") }),
      ),
      el("div", { class: "sw-eco-card" },
        el("div", {}, el("strong", { text: "📊 Notion / 语雀通关看板" }), el("p", { text: "导出含预习盲区、到期错题、优先级的 UTF-8 BOM CSV 数据表" })),
        el("button", { class: "sw-btn small", type: "button", id: "sw-eco-notion", text: "📊 导出 Notion/语雀 (.csv)", onclick: downloadNotionBoard }),
      ),
      el("div", { class: "sw-eco-card" },
        el("div", {}, el("strong", { text: "🗺️ XMind / Markmap 导图" }), el("p", { text: "导出标准 Markdown 大纲与 Mermaid 代码，直入 XMind/Typora/MarginNote" })),
        el("div", { style: "display:flex;gap:0.35rem;flex-wrap:wrap;" },
          el("button", {
            class: "sw-btn small", type: "button", id: "sw-eco-xmind", text: "📥 XMind .md",
            onclick: () => {
              if (!state.mindmapData) return;
              downloadTextFile(`${snap.course.title.replace(/[^\w\u4e00-\u9fff-]+/g, "_")}_XMind导图.md`, state.mindmapData.xmind_markdown, "text/markdown;charset=utf-8");
              statusLine.className = "sw-status ok"; statusLine.textContent = "✅ 已下载 XMind / Markmap 兼容导图大纲 (.md)";
            },
          }),
          el("button", {
            class: "sw-btn small", type: "button", id: "sw-eco-mermaid", text: "📥 Mermaid",
            onclick: () => {
              if (!state.mindmapData) return;
              downloadTextFile(`${snap.course.title.replace(/[^\w\u4e00-\u9fff-]+/g, "_")}_Mindmap.mmd`, state.mindmapData.mermaid, "text/plain;charset=utf-8");
              statusLine.className = "sw-status ok"; statusLine.textContent = "✅ 已下载 Mermaid 流程图源码 (.mmd)";
            },
          }),
        ),
      ),
      el("div", { class: "sw-eco-card" },
        el("div", {}, el("strong", { text: "🟢 Overleaf 一键协作排版" }), el("p", { text: "将最新智能笔记 / 手写转写 LaTeX 零复制直传 Overleaf 浏览器编辑" })),
        el("button", {
          class: "sw-btn small", type: "button", id: "sw-eco-overleaf", text: "🚀 在 Overleaf 打开最新笔记",
          onclick: () => {
            const content = (state.hwResult && state.hwResult.latex)
              || (firstNote && firstNote.markdown)
              || (state.mindmapData && state.mindmapData.xmind_markdown)
              || `# ${snap.course.title}\n\n课程整理中`;
            const title = (firstNote && firstNote.title) || snap.course.title;
            openInOverleaf(title, content);
          },
        }),
      ),
      el("div", { class: "sw-eco-card" },
        el("div", {}, el("strong", { text: "🤖 Claude Code / Cursor MCP" }), el("p", { text: "支持标准 stdio MCP 服务，让外部 AI 编码工具直连你的课程上下文" })),
        el("button", {
          class: "sw-btn small", type: "button", id: "sw-eco-mcp-copy", text: "📋 复制 MCP 启动命令",
          onclick: async () => {
            try {
              await navigator.clipboard.writeText("python -m syllabusguard.mcp_server");
              statusLine.className = "sw-status ok"; statusLine.textContent = "✅ 已复制 MCP 命令：python -m syllabusguard.mcp_server";
            } catch { /* ignore */ }
          },
        }),
      ),
    );
    body.append(
      el("div", { style: "font-weight:700;font-size:0.94rem;margin-bottom:0.5rem;" }, "🔌 跨学习工具生态一键互联（Obsidian · Anki · Notion/语雀 · XMind · Overleaf · MCP）"),
      ecoGrid,
      statusLine,
    );

    // 2. Interactive Course Knowledge & Weakness Mindmap (MarginNote / XMind style!)
    const mmCard = el("div", { class: "sw-prev-card", id: "sw-mindmap-card" },
      el("div", { style: "display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:0.4rem;margin-bottom:0.55rem;" },
        el("h3", { style: "margin:0;", text: "🗺️ 交互式课程知识图谱 & 薄弱点热力图（点击任意节点一键预习 / 抽考 / Mock）" }),
        el("div", { style: "display:flex;gap:0.3rem;align-items:center;font-size:0.75rem;" },
          el("span", { class: "sw-tag open", text: "🔴 薄弱/盲区" }),
          el("span", { class: "sw-tag reviewing", text: "🟡 预习中" }),
          el("span", { class: "sw-tag mastered", text: "🟢 已攻克" }),
          el("button", { class: "sw-btn small ghost", type: "button", text: "↻ 刷新", onclick: () => ensureMindmapLoaded(true) }),
        ),
      ),
    );
    if (state.mindmapData && state.mindmapCourseId === state.activeId) {
      mmCard.append(el("div", { class: "sw-mm-wrap" }, renderInteractiveMindmapSvg(state.mindmapData)));
      if (state.selectedMapNode) {
        const sn = state.selectedMapNode;
        mmCard.append(el("div", { class: "sw-mm-action", id: "sw-mm-action-bar" },
          el("div", {},
            el("strong", { text: `📌 已选中节点：${sn.label}` }),
            sn.detail ? el("div", { style: "font-size:0.78rem;color:var(--ink-muted);margin-top:0.15rem;", text: sn.detail }) : null,
          ),
          el("div", { style: "display:flex;flex-wrap:wrap;gap:0.35rem;" },
            el("button", {
              class: "sw-btn small primary", type: "button", id: "sw-mm-act-chat", text: "💬 苏格拉底抽考此考点",
              onclick: () => {
                state.chatDraft = `请针对知识图谱里的「${sn.action_topic}」对我做一次苏格拉底深度追问，先检查我对核心定义与反例的掌握！`;
                state.activeTab = "chat";
                renderWorkbench();
              },
            }),
            el("button", {
              class: "sw-btn small", type: "button", id: "sw-mm-act-preview", text: "📖 课前预习此节",
              onclick: () => {
                state.prevTopic = sn.action_topic;
                if (sn.material_id) state.prevMatId = sn.material_id;
                state.activeTab = "preview";
                renderWorkbench();
              },
            }),
            el("button", {
              class: "sw-btn small", type: "button", id: "sw-mm-act-quiz", text: "🧪 去出 Mock 小测",
              onclick: () => { state.activeTab = "quiz"; renderWorkbench(); },
            }),
          ),
        ));
      }
    } else {
      mmCard.append(el("p", { class: "sw-status", text: "正在构建课程知识图谱…" }));
    }
    body.append(mmCard);

    // 3. NotebookLM-Style 2-Host Audio Overview Podcast!
    const podcasts = snap.podcasts || [];
    const podStatus = el("p", { class: "sw-status", id: "sw-pod-status" });
    const podFocusIn = el("input", {
      class: "sw-input", id: "sw-pod-focus", style: "flex:1;min-width:190px;",
      value: state.podcastFocus,
      placeholder: "播客串讲主题（留空则自动聚焦最新课前预习盲区与到期错题）…",
      oninput: (e) => { state.podcastFocus = e.target.value; },
    });
    const podStyleSel = el("select", {
      class: "sw-select", id: "sw-pod-style", style: "width:auto;",
      onchange: (e) => { state.podcastStyle = e.target.value; },
    },
      el("option", { value: "feynman_duo", text: "🎙️ 费曼双人串讲（教授×同学）", selected: state.podcastStyle === "feynman_duo" }),
      el("option", { value: "exam_cram", text: "🔥 考前高频踩坑速听", selected: state.podcastStyle === "exam_cram" }),
      el("option", { value: "socratic_debate", text: "⚡ 苏格拉底反例辩论", selected: state.podcastStyle === "socratic_debate" }),
    );
    const podGenBtn = el("button", {
      class: "sw-btn primary", type: "button", id: "sw-pod-gen",
      disabled: state.busyPodcast,
      text: state.busyPodcast ? "正在录制双人考前播客…" : "🎧 生成双人考前音频播客",
      onclick: async () => {
        state.busyPodcast = true;
        renderWorkbench();
        try {
          const res = await api(`/api/study/courses/${state.activeId}/audio-overview`, {
            body: {
              focus: state.podcastFocus.trim() || undefined,
              style: state.podcastStyle,
              ui_language: state.lang,
              ...selectedModelFields(),
            },
          });
          state.busyPodcast = false;
          state.activePodcastId = res.podcast.podcast_id;
          await refreshCourses(state.activeId, res.snapshot);
        } catch (err) {
          state.busyPodcast = false;
          renderWorkbench();
          const st = document.getElementById("sw-pod-status");
          if (st) { st.className = "sw-status err"; st.textContent = err.message; }
        }
      },
    });

    const podCard = el("div", { class: "sw-prev-card", id: "sw-podcast-card" },
      el("h3", { text: "🎧 NotebookLM 式双人考前音频播客（通勤 / 散步 / 睡前磨耳朵 · 浏览器原生双音色免费播放）" }),
      el("div", { class: "sw-note-toolbar", style: "margin-bottom:0.4rem;" }, podFocusIn, podStyleSel, podGenBtn),
      podStatus,
    );

    if (podcasts.length) {
      if (!podcasts.some(p => p.podcast_id === state.activePodcastId)) {
        state.activePodcastId = podcasts[0].podcast_id;
      }
      const pPicker = el("div", { class: "sw-note-picker" });
      for (const pd of podcasts) {
        pPicker.append(el("button", {
          type: "button",
          class: "sw-pill" + (pd.podcast_id === state.activePodcastId ? " active" : ""),
          text: `${pd.title} (~${pd.duration_min}m)`,
          onclick: () => { stopPodcastSpeech(); state.activePodcastId = pd.podcast_id; renderWorkbench(); },
        }));
      }
      podCard.append(pPicker);

      const curPod = podcasts.find(p => p.podcast_id === state.activePodcastId) || podcasts[0];
      const turns = curPod.turns || [];
      const rateSel = el("select", {
        class: "sw-select", style: "width:auto;",
        onchange: (e) => { state.podRate = Number(e.target.value) || 1.15; },
      },
        ...[1.0, 1.15, 1.35, 1.6, 2.0].map(r => el("option", { value: String(r), text: `${r}x 倍速`, selected: Math.abs(state.podRate - r) < 0.01 })),
      );
      const playerBar = el("div", { class: "sw-pod-player", id: "sw-pod-player" },
        el("button", {
          class: "sw-btn small primary", type: "button", id: "sw-pod-play",
          text: state.podPlaying ? "⏹ 停止朗读" : "▶ 播放双人播客",
          onclick: () => {
            if (state.podPlaying) { stopPodcastSpeech(); renderWorkbench(); }
            else { playPodcastTurns(turns, 0); }
          },
        }),
        rateSel,
        el("span", { class: "sw-tag muted", text: `${curPod.generated_by} · ${turns.length} 轮对谈 · 约 ${curPod.duration_min} 分钟` }),
        el("button", {
          class: "sw-btn small", type: "button", text: "📥 下载脚本 .md",
          onclick: () => {
            const md = `# ${curPod.title}\n\n` + turns.map(t => `**${t.speaker}**：${t.text}`).join("\n\n") + "\n";
            downloadTextFile(`${curPod.title.replace(/[^\w\u4e00-\u9fff-]+/g, "_")}.md`, md, "text/markdown;charset=utf-8");
          },
        }),
        el("button", {
          class: "sw-btn danger", type: "button", style: "margin-left:auto;", text: T("del"),
          onclick: async () => {
            stopPodcastSpeech();
            const res = await api(`/api/study/courses/${state.activeId}/audio-overview/${curPod.podcast_id}`, { method: "DELETE" });
            state.activePodcastId = null;
            await refreshCourses(state.activeId, res.snapshot);
          },
        }),
      );
      const turnsWrap = el("div", { class: "sw-pod-turns", id: "sw-pod-turns" });
      turns.forEach((t, idx) => {
        const isNow = state.podPlaying && state.podSpeakIdx === idx;
        turnsWrap.append(el("div", {
          class: `sw-pod-turn ${t.role || "host_a"}${isNow ? " speaking" : ""}`,
          onclick: () => playPodcastTurns(turns, idx),
          title: "点击从这一轮开始播放",
          style: "cursor:pointer;",
        },
          el("strong", { style: "color:var(--accent);margin-right:0.4rem;", text: `${t.role === "host_a" ? "👨‍🏫" : "🧑‍🎓"} ${t.speaker}：` }),
          renderInline(t.text || ""),
        ));
      });
      podCard.append(playerBar, turnsWrap);
    } else {
      podCard.append(el("p", { style: "font-size:0.83rem;color:var(--ink-muted);margin:0.35rem 0 0;", text: "点击上方按钮，自动把你的教材章节、预习盲区和错题编成一段 3-4 分钟的双人对话播客，支持浏览器零流量双音色倍速朗读！" }));
    }
    body.append(podCard);

    // 4. 12-Week Study Activity & Pomodoro Focus Heatmap!
    const hm = snap.focus_heatmap || { total_focus_minutes: 0, total_focus_sessions: 0, active_streak_days: 0, days: [], recent_sessions: [] };
    const hmGrid = el("div", { class: "sw-hm-grid", id: "sw-hm-grid" });
    for (const d of (hm.days || [])) {
      hmGrid.append(el("div", {
        class: `sw-hm-cell l${d.level || 0}`,
        title: `${d.day} · 专注 ${d.minutes || 0} 分钟 · 学习互动 ${d.events || 0} 次`,
      }));
    }
    const hmCard = el("div", { class: "sw-prev-card", id: "sw-heatmap-card" },
      el("div", { style: "display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:0.45rem;margin-bottom:0.45rem;" },
        el("h3", { style: "margin:0;", text: "🍅 12 周学习打卡热力图 & 番茄钟专注统计" }),
        el("div", { style: "display:flex;flex-wrap:wrap;gap:0.35rem;align-items:center;" },
          el("span", { class: "sw-tag mastered", text: `🔥 连续活跃 ${hm.active_streak_days || 0} 天` }),
          el("span", { class: "sw-tag", text: `⏱️ 累计专注 ${hm.total_focus_minutes || 0} 分钟 (${hm.total_focus_sessions || 0} 个番茄)` }),
          el("button", {
            class: "sw-btn small primary", type: "button", id: "sw-eco-log-pomo",
            disabled: state.busyPomoLog,
            text: "🍅 记录 25 分钟专注打卡",
            onclick: () => logPomodoroCheckin(25),
          }),
        ),
      ),
      hmGrid,
    );
    body.append(hmCard);

    return body;
  }

  // =========================================================================
  // Tab: Full-Semester Syllabus Study Planner & Interactive Chapter Review
  // =========================================================================

  function buildPlannerTab() {
    const snap = state.snapshot;
    const body = el("div", { class: "sw-panel-body" });
    const plans = snap.semester_plans || [];
    const reviews = snap.chapter_reviews || [];

    const subNav = el("div", { class: "sw-kind-pills", id: "sw-planner-subnav", style: "margin-bottom:0.85rem;" },
      el("button", {
        type: "button", id: "sw-sub-semester",
        class: "sw-pill" + (state.plannerSubView === "semester" ? " active" : ""),
        text: `📅 课程大纲与全学期规划 (${plans.length})`,
        onclick: () => { state.plannerSubView = "semester"; renderWorkbench(); },
      }),
      el("button", {
        type: "button", id: "sw-sub-chapter",
        class: "sw-pill" + (state.plannerSubView === "chapter" ? " active" : ""),
        text: `📚 章节深度总结与回顾 (${reviews.length})`,
        onclick: () => { state.plannerSubView = "chapter"; renderWorkbench(); },
      }),
    );
    body.append(subNav);

    if (state.plannerSubView === "semester") {
      const statusLine = el("p", { class: "sw-status", id: "sw-plan-status" });
      const sylFileIn = el("input", {
        type: "file", id: "sw-syl-file", accept: ".pdf,.docx,.md,.txt,.png,.jpg,.jpeg,.webp", style: "display:none",
        onchange: async (e) => {
          const f = e.target.files && e.target.files[0];
          if (!f) return;
          state.sylUploadName = f.name;
          state.sylUploadB64 = await fileToBase64(f);
          renderWorkbench();
        },
      });
      const sylTextIn = el("textarea", {
        class: "sw-textarea", id: "sw-syl-text", rows: "3",
        placeholder: "粘贴课程大纲 / 教学日历（如：第1周 实数集与函数；第2周 数列极限；第8周 期中考试…；留空则自动读取资料库大纲与教材章节）…",
        oninput: (e) => { state.sylTextDraft = e.target.value; },
      });
      sylTextIn.value = state.sylTextDraft;
      const wkSel = el("select", { class: "sw-select", id: "sw-plan-weeks", style: "width:auto;", onchange: (e) => { state.planWeeks = Number(e.target.value) || 16; } },
        ...[8, 12, 16, 18].map(w => el("option", { value: String(w), text: `${w} 周学期`, selected: state.planWeeks === w })),
      );
      const hrIn = el("input", {
        class: "sw-input", id: "sw-plan-hours", type: "number", min: "2", max: "40", style: "width:76px;",
        value: String(state.planWeeklyHours),
        oninput: (e) => { state.planWeeklyHours = Number(e.target.value) || 6; },
      });
      const goalIn = el("input", {
        class: "sw-input", id: "sw-plan-goal", style: "flex:1;min-width:160px;",
        value: state.planGoal, placeholder: "学期目标（可选，如：满绩拿 A / 期末 90+ / 考研一轮）",
        oninput: (e) => { state.planGoal = e.target.value; },
      });
      const genPlanBtn = el("button", {
        class: "sw-btn primary", type: "button", id: "sw-plan-gen",
        disabled: state.busyPlan,
        text: state.busyPlan ? "正在解析大纲并排期…" : "🚀 导入大纲 & 生成全学期规划",
        onclick: async () => {
          state.busyPlan = true;
          renderWorkbench();
          try {
            const res = await api(`/api/study/courses/${state.activeId}/semester-plan`, {
              body: {
                syllabus_text: state.sylTextDraft.trim(),
                uploaded_filename: state.sylUploadName || undefined,
                uploaded_base64: state.sylUploadB64 || undefined,
                total_weeks: state.planWeeks,
                weekly_hours: state.planWeeklyHours,
                target_goal: state.planGoal.trim(),
                ui_language: state.lang,
                ...selectedModelFields(),
              },
            });
            state.busyPlan = false;
            state.activePlanId = res.plan.plan_id;
            state.sylUploadName = "";
            state.sylUploadB64 = "";
            await refreshCourses(state.activeId, res.snapshot);
          } catch (err) {
            state.busyPlan = false;
            renderWorkbench();
            const st = document.getElementById("sw-plan-status");
            if (st) { st.className = "sw-status err"; st.textContent = err.message; }
          }
        },
      });

      body.append(
        el("div", { class: "sw-sprint-box", id: "sw-plan-box" },
          el("div", { style: "display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:0.4rem;" },
            el("strong", { style: "font-size:0.9rem;", text: "📅 导入课程大纲（Syllabus）→ 全学期逐周学习规划 + 手机日历 .ics 同步" }),
            el("div", { style: "display:flex;gap:0.35rem;" },
              sylFileIn,
              el("button", { class: "sw-btn small", type: "button", text: state.sylUploadName ? `📎 ${state.sylUploadName}` : "📤 上传大纲文件 (PDF/Word/图)", onclick: () => sylFileIn.click() }),
            ),
          ),
          sylTextIn,
          el("div", { class: "sw-note-toolbar", style: "margin:0;" },
            wkSel,
            el("span", { style: "font-size:0.8rem;color:var(--ink-muted);", text: "每周投入(h):" }), hrIn,
            goalIn, genPlanBtn,
          ),
        ),
        statusLine,
      );

      if (!plans.length) {
        body.append(el("div", { class: "sw-empty" },
          el("h3", { text: "📅 导入课程大纲，一键排好整学期节奏" }),
          el("p", { text: "支持直接读取资料库里的大纲与教材章节，也可上传 PDF/Word 教学日历或粘贴文字；每周自带预习/错题/回顾勾选进度条，还能导出 .ics 导入手机日历！" }),
        ));
        return body;
      }

      if (!plans.some(p => p.plan_id === state.activePlanId)) state.activePlanId = plans[0].plan_id;
      const pPicker = el("div", { class: "sw-note-picker" });
      for (const pl of plans) {
        pPicker.append(el("button", {
          type: "button", class: "sw-pill" + (pl.plan_id === state.activePlanId ? " active" : ""),
          text: `${pl.title} (${pl.completion_pct || 0}%)`,
          onclick: () => { state.activePlanId = pl.plan_id; renderWorkbench(); },
        }));
      }
      body.append(pPicker);

      const curPlan = plans.find(p => p.plan_id === state.activePlanId) || plans[0];
      const planPdfSlot = el("div");
      body.append(
        el("div", { style: "display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:0.45rem;" },
          el("div", { style: "display:flex;flex-wrap:wrap;gap:0.35rem;align-items:center;" },
            el("strong", { text: curPlan.title }),
            el("span", { class: "sw-tag muted", text: `${curPlan.generated_by} · 每周 ${curPlan.weekly_hours}h` }),
            el("span", { class: "sw-tag mastered", id: "sw-plan-pct-badge", text: `完成进度 ${curPlan.completion_pct || 0}%` }),
          ),
          el("div", { style: "display:flex;flex-wrap:wrap;gap:0.35rem;" },
            el("button", {
              class: "sw-btn small primary", type: "button", id: "sw-plan-export-ics", text: "📆 导出日历 (.ics)",
              onclick: async () => {
                const res = await api(`/api/study/courses/${state.activeId}/semester-plan/${curPlan.plan_id}/ics`);
                downloadTextFile(res.filename || "Semester_Plan.ics", res.ics_content || "", "text/calendar;charset=utf-8");
                statusLine.className = "sw-status ok";
                statusLine.textContent = `✅ 已导出 ${res.filename}（含 ${res.events_count} 周日程提醒，双击直接导入 Apple / Google / Outlook / 飞书日历！）`;
              },
            }),
            (state.localLatex && state.localLatex.tex_compiler_available) ? el("button", {
              class: "sw-btn small", type: "button", text: "🖨️ 导出规划 A4 PDF",
              onclick: async () => {
                const md = [`# ${curPlan.title}`, ...(curPlan.weeks || []).map(w => `## 第 ${w.week} 周 · ${w.topic} (${w.milestone})\n` + (w.tasks || []).map(t => `- [${t.done ? "x" : " "}] ${t.text}`).join("\n"))].join("\n\n");
                const cres = await api(`/api/study/courses/${state.activeId}/export/pdf`, { body: { title: curPlan.title, markdown: md } });
                if (cres.ok && cres.pdf_base64) {
                  const bin = atob(cres.pdf_base64); const arr = new Uint8Array(bin.length);
                  for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
                  const url = URL.createObjectURL(new Blob([arr], { type: "application/pdf" }));
                  planPdfSlot.replaceChildren(el("div", { class: "sw-feedback-banner", style: "display:flex;justify-content:space-between;align-items:center;" },
                    el("strong", { text: `✅ 全学期规划 A4 PDF 已编译 (${(cres.pdf_bytes_len / 1024).toFixed(1)} KB)` }),
                    el("a", { class: "sw-btn small primary", href: url, download: `${curPlan.title.replace(/[^\w\u4e00-\u9fff-]+/g, "_")}.pdf`, text: "📥 下载 PDF" }),
                  ));
                }
              },
            }) : null,
            el("button", {
              class: "sw-btn danger", type: "button", text: T("del"),
              onclick: async () => {
                const res = await api(`/api/study/courses/${state.activeId}/semester-plan/${curPlan.plan_id}`, { method: "DELETE" });
                state.activePlanId = null;
                await refreshCourses(state.activeId, res.snapshot);
              },
            }),
          ),
        ),
        el("div", { class: "sw-prog-wrap" }, el("div", { class: "sw-prog-bar", style: `width:${curPlan.completion_pct || 0}%;` })),
        planPdfSlot,
      );

      if (curPlan.milestones && curPlan.milestones.length) {
        body.append(el("div", { style: "display:flex;flex-wrap:wrap;gap:0.35rem;margin-bottom:0.75rem;" },
          ...curPlan.milestones.map(ms => el("span", { class: "sw-tag open", text: `📌 第 ${ms.week} 周：${ms.label}` })),
        ));
      }

      const wkGrid = el("div", { class: "sw-week-grid", id: "sw-week-grid" });
      (curPlan.weeks || []).forEach((w, wIdx) => {
        const tasks = w.tasks || [];
        const allDone = tasks.length > 0 && tasks.every(t => t.done);
        const isExam = /考|midterm|final|决战|期中|期末/i.test((w.milestone || "") + (w.topic || ""));
        const card = el("div", { class: "sw-week-card" + (isExam ? " is-exam" : (allDone ? " is-done" : "")) },
          el("div", { style: "display:flex;justify-content:space-between;align-items:center;gap:0.35rem;" },
            el("strong", { style: "font-size:0.88rem;", text: `第 ${w.week} 周 · ${w.topic}` }),
            el("span", { class: "sw-tag " + (isExam ? "open" : (allDone ? "mastered" : "muted")), text: w.milestone || "推进" }),
          ),
        );
        tasks.forEach((t, tIdx) => {
          card.append(el("label", { class: "sw-check-row" + (t.done ? " done" : "") },
            el("input", {
              type: "checkbox", checked: Boolean(t.done),
              onchange: async (e) => {
                const updatedWeeks = JSON.parse(JSON.stringify(curPlan.weeks || []));
                updatedWeeks[wIdx].tasks[tIdx].done = Boolean(e.target.checked);
                const res = await api(`/api/study/courses/${state.activeId}/semester-plan/${curPlan.plan_id}`, {
                  method: "PATCH", body: { weeks: updatedWeeks },
                });
                await refreshCourses(state.activeId, res.snapshot);
              },
            }),
            el("span", {}, renderInline(t.text || "")),
          ));
        });
        card.append(el("div", { style: "display:flex;flex-wrap:wrap;gap:0.3rem;margin-top:0.2rem;" },
          el("button", {
            class: "sw-btn small ghost", type: "button", text: "📖 预习本周",
            onclick: () => { state.prevTopic = w.chapter_ref || w.topic; state.activeTab = "preview"; renderWorkbench(); },
          }),
          el("button", {
            class: "sw-btn small ghost", type: "button", text: "📚 回顾本章",
            onclick: () => { state.chapTitleDraft = w.chapter_ref || w.topic; state.plannerSubView = "chapter"; renderWorkbench(); },
          }),
        ));
        wkGrid.append(card);
      });
      body.append(wkGrid);
      return body;
    }

    // Sub-view B: Chapter Deep Summary & Interactive Mastery Review (+ Feynman Recall!)
    const chapStatus = el("p", { class: "sw-status", id: "sw-chap-status" });
    const mats = snap.materials || [];
    const chapMatSel = el("select", {
      class: "sw-select", id: "sw-chap-mat-sel", style: "flex:1;min-width:210px;",
      onchange: (e) => { state.chapMatId = e.target.value; },
    }, el("option", { value: "", text: "— 按下方输入的章节名自由总结 —" }));
    for (const m of mats) {
      chapMatSel.append(el("option", { value: m.material_id, text: `[${kindLabel(m.kind)}] ${m.title}`, selected: m.material_id === state.chapMatId }));
    }
    const chapTitleIn = el("input", {
      class: "sw-input", id: "sw-chap-title-in", style: "flex:1;min-width:170px;",
      value: state.chapTitleDraft, placeholder: "章节名（可选，如：第一章 实数集与函数 / 数列极限）",
      oninput: (e) => { state.chapTitleDraft = e.target.value; },
    });
    const chapGenBtn = el("button", {
      class: "sw-btn primary", type: "button", id: "sw-chap-gen",
      disabled: state.busyChapterReview,
      text: state.busyChapterReview ? "正在生成章节总结与回顾卡…" : "📚 生成章节总结 & 回顾清单",
      onclick: async () => {
        state.busyChapterReview = true;
        renderWorkbench();
        try {
          const res = await api(`/api/study/courses/${state.activeId}/chapters/review`, {
            body: {
              material_id: state.chapMatId || undefined,
              chapter_title: state.chapTitleDraft.trim() || undefined,
              ui_language: state.lang,
              ...selectedModelFields(),
            },
          });
          state.busyChapterReview = false;
          state.activeChapterReviewId = res.review.review_id;
          state.feynmanDraft = "";
          await refreshCourses(state.activeId, res.snapshot);
        } catch (err) {
          state.busyChapterReview = false;
          renderWorkbench();
          const st = document.getElementById("sw-chap-status");
          if (st) { st.className = "sw-status err"; st.textContent = err.message; }
        }
      },
    });

    body.append(
      el("div", { class: "sw-sprint-box", id: "sw-chap-box" },
        el("strong", { style: "font-size:0.9rem;", text: "📚 章节深度总结 & 交互式章节回顾（核心定理公式卡 + 本章盲区陷阱 + 掌握度自检 + 费曼默写体检）" }),
        el("div", { class: "sw-note-toolbar", style: "margin:0;" }, chapMatSel, chapTitleIn, chapGenBtn),
      ),
      chapStatus,
    );

    if (!reviews.length) {
      body.append(el("div", { class: "sw-empty" },
        el("h3", { text: "📚 选一章教材或讲义，做一次彻底的章节总结与回顾" }),
        el("p", { text: "系统会自动抽取本章核心定理与必背公式、关联你本章的预习盲区和错题，并生成可打钩的掌握度自检清单与费曼口述体检！" }),
      ));
      return body;
    }

    if (!reviews.some(r => r.review_id === state.activeChapterReviewId)) state.activeChapterReviewId = reviews[0].review_id;
    const rPicker = el("div", { class: "sw-note-picker" });
    for (const rv of reviews) {
      rPicker.append(el("button", {
        type: "button", class: "sw-pill" + (rv.review_id === state.activeChapterReviewId ? " active" : ""),
        text: `${rv.chapter_title} (${rv.mastery_pct || 0}%)`,
        onclick: () => { state.activeChapterReviewId = rv.review_id; state.feynmanDraft = rv.feynman_attempt || ""; renderWorkbench(); },
      }));
    }
    body.append(rPicker);

    const curRev = reviews.find(r => r.review_id === state.activeChapterReviewId) || reviews[0];
    const chapPdfSlot = el("div");
    const chapFullMd = [
      `# ${curRev.chapter_title} · 章节总结与回顾卡`,
      curRev.summary_markdown || "",
      "## 核心公式与成立前提",
      ...(curRev.key_formulas || []).map(f => `- **${f.name}**：${f.latex}（前提：${f.condition}）`),
      "## 本章高频丢分陷阱",
      ...(curRev.pitfalls || []).map(p => `- ${p}`),
      "## 掌握度回顾清单",
      ...(curRev.checklist || []).map(c => `- [${c.done ? "x" : " "}] ${c.text}`),
    ].join("\n\n");

    body.append(
      el("div", { style: "display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:0.4rem;" },
        el("div", { style: "display:flex;flex-wrap:wrap;gap:0.35rem;align-items:center;" },
          el("strong", { text: `📚 ${curRev.chapter_title}` }),
          el("span", { class: "sw-tag muted", text: curRev.generated_by }),
          el("span", { class: "sw-tag mastered", id: "sw-chap-mastery-badge", text: `本章掌握度 ${curRev.mastery_pct || 0}%` }),
        ),
        el("div", { style: "display:flex;flex-wrap:wrap;gap:0.35rem;" },
          (state.localLatex && state.localLatex.tex_compiler_available) ? el("button", {
            class: "sw-btn small", type: "button", text: "🖨️ 导出本章 A4 PDF",
            onclick: async () => {
              const cres = await api(`/api/study/courses/${state.activeId}/export/pdf`, { body: { title: `${curRev.chapter_title}_章节总结`, markdown: chapFullMd } });
              if (cres.ok && cres.pdf_base64) {
                const bin = atob(cres.pdf_base64); const arr = new Uint8Array(bin.length);
                for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
                const url = URL.createObjectURL(new Blob([arr], { type: "application/pdf" }));
                chapPdfSlot.replaceChildren(el("div", { class: "sw-feedback-banner", style: "display:flex;justify-content:space-between;align-items:center;" },
                  el("strong", { text: `✅ 本章复习单 A4 PDF 已编译 (${(cres.pdf_bytes_len / 1024).toFixed(1)} KB)` }),
                  el("a", { class: "sw-btn small primary", href: url, download: `${curRev.chapter_title.replace(/[^\w\u4e00-\u9fff-]+/g, "_")}_回顾.pdf`, text: "📥 下载 PDF" }),
                ));
              }
            },
          }) : null,
          el("button", { class: "sw-btn small", type: "button", text: "🟢 Overleaf 打开", onclick: () => openInOverleaf(curRev.chapter_title, chapFullMd) }),
          el("button", {
            class: "sw-btn danger", type: "button", text: T("del"),
            onclick: async () => {
              const res = await api(`/api/study/courses/${state.activeId}/chapters/review/${curRev.review_id}`, { method: "DELETE" });
              state.activeChapterReviewId = null;
              await refreshCourses(state.activeId, res.snapshot);
            },
          }),
        ),
      ),
      el("div", { class: "sw-prog-wrap" }, el("div", { class: "sw-prog-bar", style: `width:${curRev.mastery_pct || 0}%;` })),
      chapPdfSlot,
    );

    // Summary + Key Formulas + Pitfalls
    const sumCard = el("div", { class: "sw-prev-card", id: "sw-chap-summary-card" },
      renderMarkdown(curRev.summary_markdown || ""),
    );
    if (curRev.key_formulas && curRev.key_formulas.length) {
      const fGrid = el("div", { class: "sw-formula-grid" });
      for (const f of curRev.key_formulas) {
        fGrid.append(el("div", { class: "sw-formula-card" },
          el("strong", {}, renderInline(f.name || "")),
          el("div", { style: "margin:0.35rem 0;" }, renderInline(f.latex || "")),
          f.condition ? el("div", { style: "font-size:0.78rem;color:var(--ink-muted);" }, el("strong", { text: "前提：" }), renderInline(f.condition)) : null,
        ));
      }
      sumCard.append(el("h3", { style: "margin-top:0.65rem;", text: "📐 本章必背公式与成立前提" }), fGrid);
    }
    if (curRev.pitfalls && curRev.pitfalls.length) {
      sumCard.append(
        el("h3", { style: "margin-top:0.65rem;", text: "⚠️ 本章高频丢分陷阱（含你的预习盲区与错题）" }),
        el("ul", { class: "sw-diff-list" }, ...curRev.pitfalls.map(p => el("li", {}, renderInline(p)))),
      );
    }
    body.append(sumCard);

    // Interactive Mastery Checklist + Feynman 30-Second Recall Self-Check!
    const ckCard = el("div", { class: "sw-prev-card", id: "sw-chap-checklist-card" },
      el("h3", { text: "✅ 章节回顾掌握度自检清单（打钩实时更新本章掌握度）" }),
    );
    const ckWrap = el("div", { style: "display:grid;gap:0.42rem;margin-bottom:0.75rem;" });
    (curRev.checklist || []).forEach((item, idx) => {
      ckWrap.append(el("label", { class: "sw-check-row" + (item.done ? " done" : "") },
        el("input", {
          type: "checkbox", checked: Boolean(item.done),
          onchange: async (e) => {
            const nextCk = JSON.parse(JSON.stringify(curRev.checklist || []));
            nextCk[idx].done = Boolean(e.target.checked);
            const res = await api(`/api/study/courses/${state.activeId}/chapters/review/${curRev.review_id}`, {
              method: "PATCH", body: { checklist: nextCk },
            });
            await refreshCourses(state.activeId, res.snapshot);
          },
        }),
        el("span", {}, renderInline(item.text || "")),
      ));
    });
    ckCard.append(ckWrap);

    const feynIn = el("textarea", {
      class: "sw-textarea", id: "sw-chap-feynman-in", rows: "3",
      placeholder: "🗣️ 费曼 30 秒口述/默写自测：合上书用自己的话复述本章核心定义、成立前提与一个反例，提交让助教帮你找漏点…",
      oninput: (e) => { state.feynmanDraft = e.target.value; },
    });
    feynIn.value = state.feynmanDraft || curRev.feynman_attempt || "";
    const feynBtn = el("button", {
      class: "sw-btn primary", type: "button", id: "sw-chap-feynman-btn",
      disabled: state.busyFeynman,
      text: state.busyFeynman ? "正在点评费曼复述…" : "🗣️ 提交费曼复述体检",
      onclick: async () => {
        const txt = feynIn.value.trim();
        if (!txt) return;
        state.busyFeynman = true;
        renderWorkbench();
        try {
          const res = await api(`/api/study/courses/${state.activeId}/chapters/review/${curRev.review_id}`, {
            method: "PATCH",
            body: {
              feynman_attempt: txt,
              ui_language: state.lang,
              ...selectedModelFields(),
            },
          });
          state.busyFeynman = false;
          await refreshCourses(state.activeId, res.snapshot);
        } catch (err) {
          state.busyFeynman = false;
          renderWorkbench();
          chapStatus.className = "sw-status err";
          chapStatus.textContent = err.message;
        }
      },
    });
    ckCard.append(
      el("h3", { style: "margin-top:0.5rem;", text: "🗣️ 费曼 30 秒默写自测" }),
      feynIn,
      el("div", { style: "display:flex;justify-content:flex-end;margin-top:0.45rem;" }, feynBtn),
    );
    if (curRev.feynman_feedback) {
      ckCard.append(el("div", { class: "sw-feedback-banner", id: "sw-chap-feynman-fb", style: "margin-top:0.6rem;" },
        renderMarkdown(curRev.feynman_feedback),
      ));
    }
    body.append(ckCard);

    return body;
  }

  function buildMainWorkspace() {
    const snap = state.snapshot;
    const summary = snap.summary;
    const card = el("section", { class: "sw-card" });

    const tabs = el("div", { class: "sw-tabs", role: "tablist" });
    for (const [id, icon, labelKey, count] of [
      ["preview", "📖", "tabPreview", summary.previews_count || 0],
      ["planner", "📅", "tabPlanner", (summary.plans_count || 0) + (summary.chapters_reviewed_count || 0)],
      ["chat", "💬", "tabChat", summary.questions_count],
      ["handwriting", "✍️", "tabHandwriting", null],
      ["records", "📝", "tabRecords", summary.mistakes_open],
      ["quiz", "🧪", "tabQuiz", summary.quizzes_count || 0],
      ["notes", "✨", "tabNotes", summary.notes_count],
      ["ecosystem", "🗺️", "tabEcosystem", summary.podcasts_count || 0],
      ["profile", "👤", "tabProfile", summary.weak_points_count || 0],
    ]) {
      tabs.append(el("button", {
        type: "button",
        role: "tab",
        id: `sw-tab-${id}`,
        class: "sw-tab" + (state.activeTab === id ? " active" : ""),
        "aria-selected": state.activeTab === id ? "true" : "false",
        onclick: () => { state.activeTab = id; renderWorkbench(); },
      }, icon + " " + T(labelKey), count !== null ? el("span", { class: "sw-tab-count", text: String(count) }) : null));
    }
    card.append(tabs);

    if (state.activeTab === "preview") card.append(buildPreviewTab());
    else if (state.activeTab === "planner") card.append(buildPlannerTab());
    else if (state.activeTab === "chat") card.append(buildChatTab());
    else if (state.activeTab === "quiz") card.append(buildQuizTab());
    else if (state.activeTab === "profile") card.append(buildProfileTab());
    else if (state.activeTab === "handwriting") card.append(buildHandwritingTab());
    else if (state.activeTab === "records") card.append(buildRecordsTab());
    else if (state.activeTab === "ecosystem") card.append(buildEcosystemTab());
    else card.append(buildNotesTab());

    return card;
  }

  function renderWorkbench() {
    if (state.viewMode !== "study") return;
    if (!state.snapshot) {
      const presets = (state.edition && state.edition.id === "cn" && Array.isArray(state.edition.sample_presets))
        ? state.edition.sample_presets
        : null;
      const sampleButtons = presets
        ? presets.map(p => el("button", {
            class: "sw-btn", type: "button", text: p.label,
            onclick: () => handleSeedSample(p.id),
          }))
        : [el("button", { class: "sw-btn", type: "button", id: "sw-empty-sample-btn", text: T("sampleCourse"), onclick: () => handleSeedSample() })];

      const highlights = (state.edition && state.edition.domestic_highlights && state.edition.domestic_highlights.length)
        ? el("ul", { style: "text-align:left;max-width:660px;margin:0.8rem auto;font-size:0.84rem;color:var(--ink-muted);line-height:1.65;" },
            ...state.edition.domestic_highlights.map(h => el("li", { text: h })),
          )
        : null;

      workbenchMount.replaceChildren(el("div", { class: "sw-card" },
        el("div", { class: "sw-empty" },
          el("h3", { text: "🎓 " + T("emptyCourseTitle") }),
          el("p", { text: T("emptyCourseBody") }),
          highlights,
          el("div", { style: "display:flex;flex-wrap:wrap;justify-content:center;gap:0.65rem;" },
            el("button", { class: "sw-btn primary", type: "button", text: T("newCourse"), onclick: openNewCourseDialog }),
            ...sampleButtons,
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
      const [st, prov] = await Promise.all([
        api("/api/agent/status").catch(() => null),
        api("/api/study/providers").catch(() => null),
      ]);
      if (st && st.configured && st.model) state.serverModel = st.model;
      if (prov && Array.isArray(prov.providers)) {
        state.providers = prov.providers;
        if (prov.edition) state.edition = prov.edition;
        if (prov.max_upload_mb) state.maxUploadMb = prov.max_upload_mb;
        if (prov.local_latex) state.localLatex = prov.local_latex;
        applyEditionBranding();
      }
    } catch { /* ignore */ }
    try {
      await refreshCourses();
    } catch {
      renderAll();
    }
  }

  init();
})();
