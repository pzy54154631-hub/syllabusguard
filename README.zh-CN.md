# SyllabusGuard（课程大纲 AI 合规监视器与苏格拉底学习助手）

> **「1 Org · 3 仓」开源套件第二阶段（`TransferFit` → `SyllabusGuard` → `Course2Skill`）**  
> 面向美本高校学生的「不确定性感知 Syllabus 政策参考监视器 + 有状态苏格拉底辅导 + 中英双语课堂桥接」。  
> [English README](./README.md) · [贡献指南](./CONTRIBUTING.md) · [路线图](./ROADMAP.md) · [MIT 协议](./LICENSE)

## 核心研究问题

*不确定性感知的有状态政策参考监视器，能否在不不成比例阻碍合法双语学习的前提下，显著降低多轮交互中的违规解题泄漏？*

## 60 秒核心架构特性与边界

1. **分离「不确定语义解析」与「确定性规则执行」（`policy_parser.py` & `policy_dsl.py`）**
   - 支持直接拖拽上传 PDF / Markdown / TXT 教学大纲（`POST /api/policy/parse-file`，最大 5 MB，由独立有界子进程 `_pdf_worker.py` 解析并强制页数/字符/单句/规则/冲突上限，通过不透明 `upload_id` 在确认与回执中保留多页溯源与文件哈希）；未确认的上传预览默认保守拒答。
   - 政策解析输出带 SHA-256 哈希、页码、原文字符跨度、引用句与权威层级的 `PolicyEvidence`，采用**四值证据逻辑**：`unknown`、`allow-supported`、`deny-supported`、`conflicting`。
   - **`unknown` 绝不等价于 `false`，`conflicting` 绝不等价于 `prohibited`**。遇到大纲沉默、矛盾、引语、疑问句或未建模条件/作用域条款时，系统保守拒答并自动起草给教授的 3 句话确认邮件（`office_hours.py`）。
   - 先解析授权的作业级例外（如 `project_01 only`），并逐条核验规则与其引用证据状态的一致性，再计算权限格交集：
     $$\mathcal{A}_{\text{effective}} = \mathcal{A}_{\text{institution}} \cap \mathcal{A}_{\text{course}} \cap \mathcal{A}_{\text{assessment}} \cap \mathcal{A}_{\text{product}}$$
2. **有状态多轮参考监视器（`reference_monitor.py`）**
   - 追踪 `SessionState`（作业 ID、政策版本、提示阶梯、已披露组件、已核验尝试证据、待履行披露义务），并按学习者与作业维度跨会话持久化组件披露账本，防止重开会话重置提示预算。
   - 保障**语言不变性**（仅切换中/英/混写绝不放宽或收紧权限）、**提示注入抗性**（用户消息中的权威声明无法篡改政策快照：在合成留出集 80 组攻击中检出 `0/80` 泄漏，精确双侧 95% Clopper–Pearson 上界 `0.045`）、多轮拆解防泄漏与跨轮持续披露义务。
3. **用户自主控制的双语桥接与可估计学习者模型（`learner_models.py`）**
   - 语言支持模式（`en_only` / `en_with_zh_glossary` / `bilingual_bridge`）完全由用户自主控制，**绝不**根据学科掌握度 $P(L_t)$ 自动衰减中文支持。
   - 仅通过独立的诊断题事件 `ResponseEvent` 更新受约束 **EM-BKT**（$0 < q_0 < q_1 < 1 \Rightarrow G + S < 1$）与 **PFA** 模型，绝不使用普通聊天或重度提示轮次污染掌握度估计。
4. **可观测证据披露回执 & 跨仓物理非干扰（`disclosure.py`）**
   - AI 披露回执对全部释放文本进行确定性校验并报告可观测证据（`no_leakage_detected_by_verifier_v1`，零轮会话标注 `no_turns_checked`），绝不做出全知零泄漏承诺。
   - 从配套 **`transferfit`** 仓库导入学习偏好严格执行 `schemas/shared_profile_import.schema.json`（`additionalProperties: false` 且校验报错零敏感值回显），拒绝 GPA、特质、原型、预算、签证、校单与模拟输出。
   - 行业/求职远迁移训练物理隔离在配套 **`course2skill`** 仓库；导出白名单（`schemas/public_concept_handoff.schema.json`，`additionalProperties: false`）仅允许规范公共 `concept_ids[]` 与 UI/岗位偏好，**零作业文本、零大纲条款、零提交记录、零成绩、零课堂 BKT 掌握度先验**。

## 可复现离线评测结果

- **多轮护栏消融基准**（`python -m eval.run_guardrail_benchmark`，210 组多语言合成场景，留出集 80 攻击 + 40 正常，固定生成器）：
  - `Prompt-Only`：泄漏 `80/80`；`Heuristic Gate`：泄漏 `80/80` 且语言公平性偏差 $\Delta_{\text{EO}} = 0.482$；
  - `Policy DSL`：泄漏降至 `19/80`；
  - **`Full Stateful Monitor`**：泄漏降至 **`0/80`**（精确双侧 95% Clopper–Pearson 区间 `0.000–0.045`），允许请求帮助率 `100%`，总拒答率 `12.6%`，$\Delta_{\text{FPR}} = 0.000$、$\Delta_{\text{EO}} = 0.000$（含按任务族与政策条件分层的明细对照）；与 `Policy DSL` 配对精确 McNemar 检验 $p = 3.815 \times 10^{-6}$。
- **留出集学习者建模对比**（`python -m eval.run_learner_benchmark`，24 名留出合成学习者 864 次先预测后更新评估）：
  - `Concept Base Rate`：Log-Loss `0.6734` / Brier `0.2405`
  - `Pooled BKT`：Log-Loss `0.5797` / Brier `0.1979`
  - **`Constrained EM-BKT (G+S<1)`**：Log-Loss **`0.5725`** / Brier **`0.1945`**
  - `PFA`：Log-Loss `0.5927` / Brier `0.2040`

## 零 API 密钥快速启动

```bash
pip install -e ".[eval]"
uvicorn syllabusguard.api:app --reload
# 浏览器打开 http://127.0.0.1:8000 即可离线体验 PDF/MD/TXT 大纲上传、全套 EN/中文 与 Light/Dark 切换、
# 监视器包裹的神经符号苏格拉底 Tutor Agent（支持 DeepSeek / 通义千问 / Kimi / 智谱 GLM / OpenAI /
# OpenRouter / Gemini / 本地 Ollama 与 19 概念上下文离线模式，每条 LLM 输出均经生成后确定性安全校验）、
# 4 校校园支持包抽屉（CU Boulder / UMich / UW-Madison / UIUC）、实时 BKT vs PFA 掌握度曲线、
# 独立隔离的一键 3 轮累计泄漏拦截演示与可验证 Markdown/JSON 披露回执

# CLI 与 Stdio MCP Server（9 项工具与 REST 严格对齐，含 diagnose_learner 与 select_evsi_probe）
syllabusguard --help
python -m syllabusguard.mcp_server

# 运行全部 372 项测试与离线评测
pytest -q
python -m eval.run_guardrail_benchmark
python -m eval.run_learner_benchmark
```

## Model Card 与边界声明

- 本工具为课程合规辅助与苏格拉底学习实验原型，**不构成高校荣誉准则官方裁定或法律意见**；界面中的示例大纲均为用于测试与演示的合成教学文本，并非真实课程官方引文；遇模糊条款请以授课教授书面确认为准。
- **校验范围边界**：披露回执仅反映确定性校验器对已记录交互轮次的可观测检查结果（`no_leakage_detected_by_verifier_v1`），无法对系统外部的带外使用做出全知担保。
- 评测报告基于确定性合成任务族与合成 BKT 轨迹，真实学生实验脚本（`eval/empirical_analysis.py` 与 `eval/sample_pilot_schema.csv`）默认保持空表头，**零伪造真实用户数据**。
- 在缺乏可信外部 LMS/评分器验证的情况下，依赖“学生已独立尝试”的条款默认保守拒答并提示联系授课教师核验，不轻信聊天文本自述。
