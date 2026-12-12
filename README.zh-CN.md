<div align="center">

# 学脉 · SyllabusGuard

**高校全流程本地私有 AI 课程操作系统 —— 提供 🇨🇳 国内专门版 & 🌐 国际版双轨发行**

*乱序资料一拖拆章拆作业 · 课前 10 分钟预习（双页码校准 + 原页核验 + ε-N 滑块）· 大纲 16 周规划 (.ics) · 拍照先转 LaTeX 再问 DeepSeek · 历年真题 1:1 仿真模拟卷 · Obsidian/Anki/Notion 生态 · 1 秒本地 XeLaTeX 编译 A4 PDF*

[![产品官网](https://img.shields.io/badge/%E5%AE%98%E6%96%B9%E4%BA%A7%E5%93%81%E4%B8%BB%E9%A1%B5-%E5%9C%A8%E7%BA%BF%E4%BD%93%E9%AA%8C-1d4ed8?style=for-the-badge)](https://pzy54154631-hub.github.io/syllabusguard/)
[![9步演示](https://img.shields.io/badge/5%E5%88%86%E9%92%9F%E6%BC%94%E7%A4%BA%E6%95%99%E7%A8%8B-%E6%95%B0%E5%88%86Mock%E5%8C%85-0f766e?style=for-the-badge)](https://pzy54154631-hub.github.io/syllabusguard/demo/)
[![CI](https://img.shields.io/github/actions/workflow/status/pzy54154631-hub/syllabusguard/ci.yml?branch=main&label=CI&style=for-the-badge)](https://github.com/pzy54154631-hub/syllabusguard/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/pzy54154631-hub/syllabusguard?style=for-the-badge&color=0f766e)](https://github.com/pzy54154631-hub/syllabusguard/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=for-the-badge)](./LICENSE)

[**🌐 在线互动产品官网**](https://pzy54154631-hub.github.io/syllabusguard/) · [**🎬 9 步数分演示教程 & Mock 包**](https://pzy54154631-hub.github.io/syllabusguard/demo/) · [**English README**](./README.md) · [**🇨🇳 国内版部署指南**](./README.cn-edition.md) · [**🚀 60 秒快速启动**](#60-秒快速启动) · [**📦 最新 Release**](https://github.com/pzy54154631-hub/syllabusguard/releases/latest)

<br/>

<img src="./docs/screenshots/semester-planner-chapter.png" alt="学脉国内专门版 v1.2 实机首屏：39份数学分析书签拆章资料库、9大模块、课程大纲规划与番茄钟" width="100%" />

<sub><em>基于真实 740 页扫描版《数学分析》教材 + 78 页手写课堂笔记实机运行截图 —— 9 大核心模块、纯 CPU 零 GPU、内置离线 KaTeX、数据全留本机 SQLite。</em></sub>

</div>

---

### 核心场景实机画廊（全学期课程操作系统）

| 📖 课前 10 分钟预习（真实扫描原页核验 + $\varepsilon$-$N$ 滑块） | 📅 课程大纲 16 周规划（`.ics` 日历）+ 章节费曼回顾 |
| :---: | :---: |
| ![课前10分钟预习实机截图](./docs/screenshots/preclass-preview-math.png) | ![课程大纲全学期规划与章节回顾实机截屏](./docs/screenshots/semester-planner-chapter.png) |

| 📄 历年真题命题剖析 → 1:1 仿真模拟卷 + 双 A4 PDF | 🗺️ 跨工具生态互联中心（Obsidian / Anki / Notion / Overleaf + 脑图） |
| :---: | :---: |
| ![历年真题风格剖析与1比1仿真模拟卷实机截屏](./docs/screenshots/past-exam-simulator.png) | ![跨学习工具生态互联中心与交互知识图谱截屏](./docs/screenshots/ecosystem-hub-mindmap.png) |

<details>
<summary><b>🔥 展开更多实机截屏：期末倒计时冲刺 1.0 秒 XeLaTeX A4 PDF &amp; 拍照先转 LaTeX 苏格拉底对话</b></summary>

<br/>

| 🔥 期末倒计时冲刺 + 1.0 秒本地 XeLaTeX 编译 A4 PDF | 📷 两阶段拍照先转 LaTeX 再问任意模型 |
| :---: | :---: |
| ![国内专门版主工作台与本地XeLaTeX编译截图](./docs/screenshots/cn-workbench-sprint-pdf.png) | ![拍照先转LaTeX苏格拉底对话实机截屏](./docs/screenshots/photo-to-latex-socratic-chat.png) |

</details>

> **双版本清晰隔离（`SYLLABUSGUARD_EDITION=cn|global`）**：
> - **🇨🇳 国内专门版（`cn`，学脉 CourseOS CN）**：专为国内本科/研究生/期末突击/考研打造，去除无关海外合规界面，国产大模型直连零墙（DeepSeek-R1/V3 折叠思维链、通义千问、智谱免费 GLM-4-Flash/4V-Flash、豆包火山方舟、Kimi、硅基流动、本机 Ollama），内置清华/阿里云镜像一键 Docker 部署。
> - **🌐 国际版（`global`）**：面向海外高校场景，保留 Syllabus 政策合规参考监视器、双语课堂桥接与 MCP/评测研究工具。

---

## 为什么做这个项目？（直击国内大学生真实痛点）

| 大学生真实痛点 | 通用聊天 AI / NotebookLM / K12 搜题软件 | **学脉 · SyllabusGuard 国内专门版** |
| :--- | :--- | :--- |
| **课前不预习上课 10 分钟掉线，预习又啃不动硬核教材**（扫描版 PDF 页码与纸书页码对不上） | 生成长篇废话；不对照原书扫描页；预习完和课后答疑完全割裂 | **📖 课前 10 分钟防掉线预习**：**纸书页码 / PDF 页码双校准**、**左右分屏核对教材扫描原页图片**、**可拖动 $\varepsilon$-$N$ 直觉滑块**，外加 **3 道反例与证明拆步体检**；做错的步骤自动沉淀为 **`preview_gap` 预习盲区** 直通个人档案与课后苏格拉底答疑 |
| **资料散乱 & 超大扫描教材难喂给 AI**（200 MB 扫描教材、微信/超星 Word、PPT、板书照片） | 大小受限、扫描件读不出正文、手动清洗文档耗时两天 | **单文件 250 MB / 1200 页**拖入即整理；纯扫描 PDF **按真实书签自动拆章** + **按页即点即 OCR 提取正文入库**；原生支持 **`.docx` (Word/WPS)**、`.pptx`、照片与 ZIP |
| **发题图提问：DeepSeek 等模型不支持识图，或直接识图易错公式** | DeepSeek-R1 不能发图；多模态直答复杂高数公式易漏符号、上下文沉重 | **两阶段「照片先转标准 LaTeX → 再问任意模型」**：支持 `📷 传题图` / 拖拽 / `Ctrl+V` 贴截图，自动校正手机拍照旋转，先经视觉模型或本机 CPU RapidOCR 转规范 LaTeX，再交给 DeepSeek-R1/V3 或任意模型辅导 |
| **网页里满屏裸 LaTeX 看不懂 & 怕 AI 自信瞎编** | 原始 `\frac`/`\sup` 源码难读，AI 幻觉让人不敢背 | **内置本地离线 KaTeX 0.19.1** 全站公式排版；支持 **🔒 严守上传资料防幻觉模式**，且回答下方每条 **`📚 引用资料` 均可点击直接溯源核查原文** |
| **理科错题手抄 10 分钟、整理完就吃灰** | 电子错题本只存原图、不能去红笔杂迹、无法导入 Anki | **📷 拍错题一键入库**（自动去手写杂迹还原干净 LaTeX 原题 + 归类错因与订正）、**艾宾浩斯 1/3/7/14 天到期提醒**、**🎯 错题变式重做卷**、**🃏 一键导出 Anki 原生公式闪卡 (`.tsv`)** |
| **考前需要严厉踩点抽考 & 可打印 A4 速背卡** | AI 回复假大空像“开水煮白菜”，没有打印版复习资料 | 支持一键切换 **🎯 严厉考官踩点抽考模式**；内置 **🔥 期末倒计时冲刺计划 + 考前速背卡**，本机 `xelatex` **~1 秒一键编译可打印 A4 中文+公式 PDF** |

---

## 系统架构一览

```mermaid
flowchart LR
    A["多格式课程资料 (250 MB PDF / .docx / .pptx / 照片 / ZIP)"] --> B["自动拆分与分类 (真实 PDF 书签 + 本地 CPU OCR)"]
    B --> C[("本地 SQLite + 磁盘 PDF 缓存")]
    P["拍照 / Ctrl+V 贴题图或错题"] --> L["第 1 阶段: 照片 -> 规范 LaTeX (本地 RapidOCR / 视觉模型)"]
    L --> T["第 2 阶段: 苏格拉底引导 / 严厉考官抽考 (DeepSeek-R1 / 千问 / 智谱 / 豆包 / Ollama / 离线)"]
    C --> T
    C --> M["Mock 小测闭环 + 个人实时薄弱点档案 + 艾宾浩斯错题本"]
    M --> E["成品输出: 网页 KaTeX 排版 · 可打印 A4 PDF (XeLaTeX) · Anki 公式闪卡 (.tsv)"]
```

---

## 60 秒快速启动

### 国内专门版（🇨🇳 推荐国内高校同学直接使用，免代理）
```bash
# 方式 1：一键 Docker（内置阿里云 APT + 清华 PyPI 镜像，纯 CPU 零 GPU）
cp .env.cn.example .env.cn   # 可选：填入 DeepSeek / 智谱(免费) / 通义千问 / 豆包 Key（不填也能离线跑）
docker compose -f docker-compose.cn.yml up -d --build
# 如需在容器内直接内置 XeLaTeX 编译 A4 PDF，可传 --build-arg INSTALL_TEX=true 构建镜像
# 浏览器打开 http://127.0.0.1:8002/

# 方式 2：Windows 一键脚本
.\start_cn.ps1

# 方式 3：Python 命令行
pip install -e ".[ocr]" -i https://pypi.tuna.tsinghua.edu.cn/simple
syllabusguard serve --edition cn --port 8002
```

### 国际版（🌐 海外高校场景，含 Syllabus 政策监控）
```bash
cp .env.example .env
docker compose up -d --build
# 或：syllabusguard serve --edition global --port 8000
```

> **推荐高性价比国内模型组合**：
> - **零成本学生党**：本机 CPU RapidOCR 或 **智谱 `glm-4v-flash`（免费识图转 LaTeX）** + **DeepSeek-R1/V3** 或 **智谱 `glm-4-flash`（免费对话）**。
> - **100% 离线零流量**：本机 CPU RapidOCR + **Ollama（`qwen2.5` / `deepseek-r1:7b`）**，所有教材、笔记与 API Key 均留在本机。

### 🎬 5 分钟零门槛实操演示（仓库自带《数学分析》乱序 Mock 包）

想快速上手或给同学/导师做 5 分钟实机演示？启动后直接访问 **`http://127.0.0.1:8002/demo/`**（或在线浏览 [互动演示教程页](https://pzy54154631-hub.github.io/syllabusguard/demo/) 与 [Markdown 9 步分镜文档](./docs/DEMO_TUTORIAL_MATH_ANALYSIS.md)）：
- 一键拖入 **`demo_packs/math_analysis_demo/math_analysis_messy_pack.zip`**（26 KB）：自动解压多层乱序文件夹、按书签将 12 页教材拆成 3 章、将合并 HW1–HW3 拆成 3 份作业、提取 PPT 讲者备注并智能识别脏文件名（0 跳过）。
- 配套 **`03_老师板书手写笔记_上确界与递推极限.png`** 演示手写转 LaTeX + 本地 XeLaTeX 编译 PDF，配套 **`08_拍错题照片_递推极限未证存在直接取极限.png`** 演示拍错题一键入库与拍照转 LaTeX 追问。

---

## 核心功能清单

1. **📖 课前 10 分钟防掉线预习**：输入纸书页码（自动识别封面/目录偏移，如《数学分析》纸书 p.4-5 自动映射 PDF p.15-16），左屏直看**教材扫描原页图片**（点击高清放大）、右屏看 **直觉钩子 + KaTeX 正式定义 + 交互式 $\varepsilon$-$N$ 滑块 + 3 题反例/证明拆步体检**；预习卡壳步骤自动写入 `preview_gap` 同步到个人学习档案，并一键带入课后苏格拉底答疑。
2. **📚 智能课程资料库**：一次拖入多份 PDF（最大 250 MB / 1200 页，纯扫描带书签教材自动按章拆）、Word/WPS (`.docx`)、PPT (`.pptx`)、照片与 ZIP；点击任意扫描章节 **`查看原文`** 可按页即点即 OCR 提取正文并永久入库。
3. **💬 苏格拉底引导 / 🎯 严厉考官踩点抽考**：支持上传/粘贴题图先转 LaTeX 再问任意模型；支持 **🔒 严守资料防幻觉**、**点击引用溯源原文**、以及 **DeepSeek-R1 `<think>` 可折叠深度思考链**。
4. **✍️ 手写笔记多方交叉校验转 LaTeX**：已上传大 PDF 零重传直选，超长文档自动分段转写再合并（本地最多 200 页、云端/混合最多 120 页）；转写完成**自动呈现 KaTeX 网页排版预览**并**自动本地 `xelatex` 编译出可内嵌查看与下载的 PDF**。
5. **📝 艾宾浩斯错题本**：支持 **`📷 拍错题一键入库`**（自动去杂迹还原干净原题 + 拆解错因与订正）、1/3/7/14 天到期复盘提醒、一键 **`🎯 生成错题变式重做卷`**、**`🃏 导出 Anki 闪卡`** 与 **`🖨️ 导出错题本 A4 PDF`**。
6. **📅 课程大纲全学期规划 & 📚 章节总结与回顾（`📅 规划与章节`）**：导入课程大纲（上传 PDF/Word/照片或粘贴）自动生成逐周任务卡与进度条，支持一键导出 **`.ics` 日历文件**（直导 Apple/Google/华为/飞书日历）；任选章节生成核心定理公式卡、高频陷阱、可打钩掌握度自检清单与 **🗣️ 费曼 30 秒默写自测**。
7. **📄 历年真题 1:1 仿真模拟卷 & 🧪 Mock 小测（`🧪 模拟与真题`）**：上传或粘贴以前考试真题，自动剖析题型分值、高频考点与阅卷坑，1:1 命制全新仿真模拟卷并支持一键编译 **A4 试题卷 / 解析卷 PDF** 与 Overleaf 打开；交卷批改后错题自动回流错题本并实时更新个人档案。
8. **🔥 期末/考研倒计时冲刺 & A4 速背卡**：按考试倒计时天数生成每日排期 + 考前公式/避坑速背卡，一键本地编译可打印 A4 PDF 或导出 Anki 闪卡。
9. **🗺️ 跨学习工具生态互联（`🗺️ 图谱与生态`）**：一键导出 **Obsidian 双链库 + 原生 `.canvas` 空间导图 (`.zip`)**、**Notion / 语雀看板 (`.csv`)**、**XMind / Markmap / Mermaid 思维导图**、**Overleaf 一键直传打开**；内置**可点击 SVG 课程知识与薄弱点热力图谱**与 **🍅 番茄钟 12 周学习热力图**。

---

## 本地开发、测试与学术评测

```bash
pip install -e ".[eval,ocr]"
node --check web/study_workbench.js
node --test tests/export_consent.test.cjs
pytest -q

# 国际版策略参考监视器与学习者建模离线基准（可复现）
python -m eval.run_guardrail_benchmark   # 留出集 0/80 泄漏 (95% CI 0.000-0.045), ΔFPR=0, ΔEO=0
python -m eval.run_learner_benchmark     # 受约束 EM-BKT Log-Loss 0.5725 / Brier 0.1945
```

## Edu-OSS 大学生涯开源三件套

| 阶段 | 开源仓库 | 核心定位 | 在线体验 / Release |
| :--- | :--- | :--- | :--- |
| **Stage 1** | [TransferFit](https://github.com/pzy54154631-hub/transferfit) | CN→US 本科转学决策、相关认证 CVaR、KL-DRO 鲁棒规划与心理适配 | [🌐 在线网页版](https://pzy54154631-hub.github.io/transferfit/) · [v1.0.0](https://github.com/pzy54154631-hub/transferfit/releases/tag/v1.0.0) |
| **Stage 2** | **学脉 · SyllabusGuard** *（本仓库）* | 高校本地私有 AI 课程操作系统（国内专门版 + 国际版） | [🌐 在线产品官网](https://pzy54154631-hub.github.io/syllabusguard/) · [🎬 9 步演示](https://pzy54154631-hub.github.io/syllabusguard/demo/) · [最新 Release](https://github.com/pzy54154631-hub/syllabusguard/releases/latest) |
| **Stage 3** | [Course2Skill](https://github.com/pzy54154631-hub/course2skill) | 5 专业 12 路径课内→求职远迁移、48 任务反事实实验台与 Career Copilot | [v1.0.0](https://github.com/pzy54154631-hub/course2skill/releases/tag/v1.0.0) |

## 开源协议与安全说明

- 采用 **MIT License** 开源（[LICENSE](./LICENSE)）；内置离线 KaTeX 资源遵循 MIT 协议。
- API Key 仅存放于服务端 `.env` 或浏览器当前标签页 `sessionStorage`，绝不写入数据库或提交至仓库；本地 TeX 编译器严格启用 `-no-shell-escape` 并拒绝 `\write18` 等危险原语。
