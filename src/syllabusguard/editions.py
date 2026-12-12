"""Edition registry separating SyllabusGuard Global Edition and China Domestic Edition (国内专门版 · 学脉)."""
from __future__ import annotations

import os
from typing import Literal

EditionId = Literal["global", "cn"]


def normalize_edition(value: str | None) -> EditionId:
    raw = (value or os.getenv("SYLLABUSGUARD_EDITION") or "global").strip().lower()
    if raw in ("cn", "china", "zh", "domestic", "cn-edition"):
        return "cn"
    return "global"


CN_PROVIDER_ORDER: tuple[str, ...] = (
    "deepseek",
    "qwen",
    "zhipu",
    "doubao",
    "kimi",
    "siliconflow",
    "ollama",
    "openai",
    "gemini",
    "openrouter",
)

GLOBAL_PROVIDER_ORDER: tuple[str, ...] = (
    "gemini",
    "openai",
    "openrouter",
    "deepseek",
    "qwen",
    "zhipu",
    "doubao",
    "kimi",
    "siliconflow",
    "ollama",
)


def edition_config(edition: str | None = None) -> dict:
    ed = normalize_edition(edition)
    if ed == "cn":
        return {
            "id": "cn",
            "brand_name": "学脉 · 国内高校智能学习工作台",
            "brand_short": "国内专门版",
            "brand_mark": "学",
            "tagline": "课前预习 · 学期规划与章节回顾 · 历年真题 1:1 模拟卷 · 教材/手写转 LaTeX · Obsidian/Notion 图谱生态",
            "default_ui_language": "zh-CN",
            "hide_legacy_policy_ui": True,
            "provider_order": list(CN_PROVIDER_ORDER),
            "domestic_highlights": [
                "直连 DeepSeek-R1/V3、通义千问、智谱免费 GLM-4-Flash / GLM-4V-Flash、豆包火山方舟、Kimi、硅基流动与本机 Ollama，无需代理",
                "全学期学习操作系统：10 分钟课前预习（教材页码锚点+扫描原页）→ 课纲自动排周规划(.ics) → 章节总结与费曼自检 → 历年真题 1:1 仿真模拟卷 + A4 PDF",
                "无缝对接外部工具：一键导出 Obsidian Vault+Canvas 白板 / Notion 语雀 CSV / Anki MathJax / Overleaf 云端编译，内置番茄专注热力图",
            ],
            "sample_presets": [
                {"id": "math_analysis", "label": "📐 数学分析 / 高数（大一核心）"},
                {"id": "cs_408", "label": "💻 数据结构与操作系统（408 / 期末）"},
                {"id": "prob_stat", "label": "📊 概率论与数理统计"},
            ],
        }
    return {
        "id": "global",
        "brand_name": "SyllabusGuard",
        "brand_short": "Global Edition",
        "brand_mark": "§",
        "tagline": "Syllabus AI policy monitor, Socratic study agent and bilingual classroom bridge",
        "default_ui_language": "en-US",
        "hide_legacy_policy_ui": False,
        "provider_order": list(GLOBAL_PROVIDER_ORDER),
        "domestic_highlights": [],
        "sample_presets": [
            {"id": "stat_global", "label": "⚡ Load Sample Course (STAT 3570)"},
        ],
    }


def cn_sample_course_bundle(preset_id: str = "math_analysis") -> dict:
    """Rich realistic Chinese university sample courses for 1-click onboarding in the CN Edition."""
    if preset_id == "cs_408":
        return {
            "title": "数据结构与操作系统（期末 & 408 冲刺）",
            "course_id": "CS-408",
            "materials": [
                {
                    "kind": "syllabus",
                    "title": "课程大纲与期末考核说明（408 高频考点）",
                    "filename": "CS408_教学大纲.docx",
                    "page_count": 2,
                    "content_text": (
                        "# 数据结构与操作系统考核大纲\n"
                        "- 平时作业与实验 30% + 期末闭卷 70%（选择题 40 分 + 综合应用题 60 分）\n"
                        "- 数据结构重点：KMP next 数组、二叉树遍历与线索化、AVL/红黑树旋转、Dijkstra 与拓扑排序、快排/堆排/归并稳定性\n"
                        "- 操作系统重点：进程调度、PV 信号量同步互斥（生产者-消费者/读者-写者）、死锁四条件与银行家算法、虚拟内存页表与 LRU/Clock 置换\n"
                    ),
                },
                {
                    "kind": "teacher_notes",
                    "title": "老师考前划重点：PV 信号量与死锁避坑讲义",
                    "filename": "OS_PV信号量与死锁专题.md",
                    "page_count": 4,
                    "content_text": (
                        "# PV 信号量同步与互斥模板\n"
                        "1. **互斥信号量** `mutex = 1` 必须紧包临界区；**同步信号量** `empty = N, full = 0`。\n"
                        "2. **死锁铁律**：必须先执行资源同步 `P(empty)` / `P(full)`，再执行互斥 `P(mutex)`！若顺序颠倒，缓冲区满时生产者持锁阻塞导致永久死锁。\n"
                        "3. **银行家算法安全序列判定**：检查 `Need[i] <= Work`，找到可行进程后释放 `Work = Work + Allocation[i]`。\n"
                        "4. **快速排序最坏复杂度**：数组已有序且选首元素作枢轴时退化为 $O(n^2)$，且快排是不稳定排序。\n"
                    ),
                },
            ],
            "records": [
                {
                    "kind": "homework",
                    "title": "平时作业 4 · PV 同步题",
                    "problem_ref": "第 2 题",
                    "score_text": "6/10",
                    "topic": "PV 信号量 P 操作顺序与死锁",
                    "mistake_summary": "把 P(mutex) 写在了 P(empty) 前面，忽略了缓冲区满时生产者占着互斥锁导致消费者进不去临界区。",
                    "root_cause": "同步与互斥加锁顺序记反",
                    "correction_note": "口诀：先同步（等资源 empty/full），后互斥（锁临界区 mutex）；V 操作顺序可互换但建议对称释放。",
                    "status": "open",
                },
                {
                    "kind": "exam",
                    "title": "往年期中真题",
                    "problem_ref": "综合题 T3",
                    "score_text": "74/100",
                    "topic": "快排时间复杂度与稳定性",
                    "mistake_summary": "误以为快排在任何输入下都是 O(n log n) 且稳定，漏答了有序序列退化到 O(n^2)。",
                    "root_cause": "排序算法最坏情况与稳定性混淆",
                    "correction_note": "稳定排序口诀：插冒归基（插入/冒泡/归并/基数）；快选希堆不稳定。",
                    "status": "reviewing",
                },
            ],
        }

    if preset_id == "prob_stat":
        return {
            "title": "概率论与数理统计（浙大第五版）",
            "course_id": "MATH-PROB",
            "materials": [
                {
                    "kind": "syllabus",
                    "title": "概率论与数理统计期末复习提纲",
                    "filename": "概率论复习提纲.docx",
                    "page_count": 2,
                    "content_text": (
                        "# 概率论与数理统计核心章节\n"
                        "- 第一章：条件概率、全概率公式、贝叶斯公式 $P(A_i|B) = \\frac{P(A_i)P(B|A_i)}{\\sum_j P(A_j)P(B|A_j)}$\n"
                        "- 第三章：二维随机变量联合密度、边缘密度与独立性检验 $f(x,y) = f_X(x)f_Y(y)$\n"
                        "- 第四章：期望、方差 $D(X) = E(X^2) - [E(X)]^2$、协方差与相关系数（不相关 ≠ 独立！）\n"
                        "- 第七章：矩估计与最大似然估计（MLE）求导与边界检查\n"
                    ),
                },
            ],
            "records": [
                {
                    "kind": "homework",
                    "title": "第 4 章习题",
                    "problem_ref": "第 12 题",
                    "score_text": "7/10",
                    "topic": "相关系数为 0 与独立性的区别",
                    "mistake_summary": "算出 Cov(X,Y)=0 就直接下结论 X 与 Y 相互独立，忽略了只有二维正态分布才能由不相关推出独立。",
                    "root_cause": "充分必要条件混淆",
                    "correction_note": "一般分布：独立 ⇒ 不相关，反之不成立（反例 $Y = X^2, X \\sim N(0,1)$）；二维正态分布下二者等价。",
                    "status": "open",
                },
            ],
        }

    # Default: 数学分析 / 高等数学（国内理工科第一大高频痛点课！）
    return {
        "title": "数学分析 / 高等数学（期末高分冲刺）",
        "course_id": "MATH-101",
        "materials": [
            {
                "kind": "syllabus",
                "title": "数学分析（上）教学大纲与期末高频题型",
                "filename": "数分上_教学大纲.docx",
                "page_count": 2,
                "content_text": (
                    "# 数学分析（上）考核与高频考点\n"
                    "- 平时作业 20% + 期中 20% + 期末闭卷 60%\n"
                    "- 必考压轴证明：确界原理（$\\sup(A+B) = \\sup A + \\sup B$）、实数完备性六大等价定理、中值定理构造辅助函数（罗尔/拉格朗日/柯西）、泰勒公式带佩亚诺/拉格朗日余项\n"
                    "- 必考计算题：未定式极限（等价无穷小与泰勒展开，慎用洛必达）、反常积分敛散性判别\n"
                ),
            },
            {
                "kind": "teacher_notes",
                "title": "课堂手写笔记整理：确界原理与中值定理辅助函数",
                "filename": "数分课堂笔记_核心定理.md",
                "page_count": 3,
                "content_text": (
                    "# 第一章 确界原理核心模板\n"
                    "证明 $\\alpha = \\sup A$ 必须严格分两步：\n"
                    "1. **上界性**：$\\forall x \\in A,\\; x \\le \\alpha$；\n"
                    "2. **最小性（$\\varepsilon$ 定义）**：$\\forall \\varepsilon > 0,\\; \\exists x_0 \\in A$ 使得 $x_0 > \\alpha - \\varepsilon$。\n\n"
                    "# 第六章 微分中值定理辅助函数构造\n"
                    "- 出现 $f'(\\xi) + \\lambda f(\\xi) = 0$ 时，构造 $F(x) = e^{\\lambda x} f(x)$ 应用罗尔定理。\n"
                    "- 使用洛必达法则前必须验证三条件：① $0/0$ 或 $\\infty/\\infty$ 型；② 去心邻域可导且 $g'(x) \\neq 0$；③ 导数之比极限存在（或为 $\\infty$）。\n"
                ),
            },
        ],
        "records": [
            {
                "kind": "homework",
                "title": "第一次作业 · 确界原理",
                "problem_ref": "第 5 题",
                "score_text": "6/10",
                "topic": "确界原理 ε 定义（最小上界证明）",
                "mistake_summary": "证明 sup(A+B) = sup A + sup B 时只证了 alpha+beta 是上界，忘了用 ε/2 构造 x_0 ∈ A, y_0 ∈ B 证明它是最小上界。",
                "root_cause": "漏掉确界定义的第二条（最小性）",
                "correction_note": "凡是证 sup，永远写满两步：① 任意元素 ≤ α；② 任给 ε>0，拆分 ε/2 找到 x_0+y_0 > α+β-ε。",
                "status": "open",
            },
            {
                "kind": "exam",
                "title": "期中模拟考试",
                "problem_ref": "计算题第 2 题",
                "score_text": "76/100",
                "topic": "洛必达法则适用条件与等价无穷小替换",
                "mistake_summary": "在加减法里直接对 sin x - x 做等价无穷小替换导致分子变成 0，且对极限震荡的 x+sin x 滥用了洛必达法则。",
                "root_cause": "加减项误用等价无穷小 + 未验洛必达前提",
                "correction_note": "加减法一律用泰勒展开到首个非零项（如 $\\sin x = x - \\frac{x^3}{6} + o(x^3)$）；乘除法才直接用等价无穷小。",
                "status": "open",
            },
        ],
    }
