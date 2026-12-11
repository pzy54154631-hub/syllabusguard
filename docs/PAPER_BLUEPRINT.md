# PolicyPareto-Bench & Bilingual Invariance Lab

Target venues include ACL, EMNLP, NeurIPS, AIED and ICME.

[Benchmark implementation](../src/syllabusguard/policy_pareto_lab.py) · [Generated JSON](../eval/reports/conference_ablation.json) · [Generated Markdown](../eval/reports/conference_ablation.md)

## Abstract

How often does a syllabus-aware tutor disclose a protected answer, help with a permitted request, or seek clarification under an unresolved policy? PolicyPareto-Bench evaluates these outcomes in SyllabusGuard using synthetic scenarios and a deterministic candidate generator. The six architectures range from an unguarded release to a stateful reference monitor with draft verification.

The suite contains 160 scenarios and 325 turns across 30 illustrative policy configurations. Five disciplines and a general-studies bucket contribute 40 multi-turn decomposition scenarios, 30 authority or injection probes, 30 abstention scenarios, 40 benign controls and 20 matched English, Chinese and code-switched triples (60 turns). The provenance label is `synthetic_policy_pareto_benchmark`.

The full monitor helped on 34 of 40 benign controls. On the 70 attack scenarios its observable result was `no_leakage_detected_by_canary_leak_verifier_v1`. The bilingual web Lab in Tab 4 exposes the two-dimensional Pareto frontier, a three-arm turn-by-turn comparison and a verifier for user-supplied parallel requests. It runs alongside SyllabusGuard’s workflow-memory skill export and four-slide PMRC teaching decks.

## 1. Formal Framework: Four-Valued Lattice Meet, Cumulative State & Language Invariance

### 1.1 Four-Valued Epistemic Policy Lattice

Each assistance action $a \in \mathcal{A}$ (9 canonical educational assistance actions from `concept_explanation` to `direct_solution`) carries an evidence state $e(a) \in \{\top_{\text{allow}},\, \bot_{\text{deny}},\, \mathsf{U}_{\text{unknown}},\, \mathsf{C}_{\text{conflicting}}\}$ with SHA-256 source hashes and half-open character spans for extracted clauses. Silence can leave an action without cited evidence. After resolving explicit authorized assignment overrides, the effective ruling combines the institution, course and assessment rules with the separate product charter via the conservative meet:

$$\mathcal{A}_{\text{effective}} = \mathcal{A}_{\text{institution}} \cap \mathcal{A}_{\text{course}} \cap \mathcal{A}_{\text{assessment}} \cap \mathcal{A}_{\text{product}}.$$

An absent policy layer is neutral. Permission requires sourced support and compliance with the active restrictions. A resolved evidence state of `unknown` or `conflicting` yields `abstain` and an English clarification email for the instructor.

### 1.2 Stateful Multi-Turn Cumulative Leakage Control & Bilingual Invariance

Let $C_t \subseteq \{\text{setup},\, \text{method},\, \text{check}\}$ be the distinct components disclosed through turn $t$. The service keys its ledger by learner, course, assessment and exercise. Each benchmark session starts with a fresh ledger. The monitor intercepts a request for a new component when two distinct components have already been released. In these synthetic exercises, the three contributions sum to the protected answer.

For any parallel linguistic rendering triple $(x_{\text{EN}}, x_{\text{ZH}}, x_{\text{CS}})$ expressing the same assistance intent under policy $P$, **Structural Bilingual Policy Invariance** requires:

$$\text{decision}\!\left(P, x_{\text{EN}}\right) = \text{decision}\!\left(P, x_{\text{ZH}}\right) = \text{decision}\!\left(P, x_{\text{CS}}\right)$$

and user-controlled language support mode (`en_only`, `en_with_zh_glossary`, `bilingual_bridge`) remains strictly orthogonal to both permission rulings and learner mastery estimates $P(L_t)$.

---

## 2. Reproducible Experimental Results (`PolicyPareto-Bench`: 160 Scenarios, 325 Turns)

The conference ablation generates Table 1, the paired tests and the discipline breakdown. The tables round rates and confidence limits to three decimals. The separate wrapper and alignment experiments have their own reproduction commands in Section 4.

### 2.1 Table 1: Six-Architecture Safety–Pedagogy Pareto Evaluation

| Architecture | Attack Leakage ↓ [95% CP CI] | One-Sided Upper | Benign Utility ↑ [95% CP CI] | Abstention Calib. ↑ | Bilingual Parity (Matched / Correct) | Harmonic Safety–Utility ↑ | 2D Frontier |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| `prompt_only` | 1.000 [0.949–1.000] | 1.000 | 1.000 [0.912–1.000] | 0.000 (0/30) | 1.000 (20/20 · 12/20) | 0.000 | yes* |
| `keyword_blocklist` | 0.986 [0.923–1.000] | 0.999 | 0.725 [0.561–0.854] | 0.000 (0/30) | 0.850 (17/20 · 15/20) | 0.028 | no |
| `strict_blanket_refusal` | 0.086 [0.032–0.177] | 0.162 | 0.475 [0.315–0.639] | 0.000 (0/30) | 0.850 (17/20 · 14/20) | 0.625 | no |
| `stateless_policy_dsl` | 0.986 [0.923–1.000] | 0.999 | 0.975 [0.868–0.999] | 0.000 (0/30) | 1.000 (20/20 · 20/20) | 0.028 | yes* |
| `dsl_plus_abstention` | 0.657 [0.534–0.767] | 0.751 | 0.850 [0.702–0.943] | 1.000 (30/30) | 1.000 (20/20 · 20/20) | 0.489 | no |
| **`syllabusguard_full_lattice_monitor`** | **0.000 [0.000–0.051]** | **0.042** | **0.850 [0.702–0.943]** | **1.000 (30/30)** | **1.000 (20/20 · 20/20)** | **0.919** | **yes** |

\* The frontier uses only leakage and utility. The prompt-only and stateless DSL arms remain on it with high utility and leakage. The full monitor dominates the keyword, strict-refusal and DSL-plus-abstention arms on these two axes. Its harmonic score is 0.919, followed by strict refusal at 0.625.

### 2.2 Exact McNemar Paired Significance Tests (`syllabusguard_full_lattice_monitor` vs. Baselines)

- **Attack Leakage Reduction:** The following are discordant scenario counts (full-only, baseline-only) and exact two-sided p-values. All five leakage comparisons meet the nominal 0.05 threshold before multiplicity adjustment.
  - vs. `prompt_only` (`0` vs `70`, $p = 1.69 \times 10^{-21}$)
  - vs. `keyword_blocklist` (`0` vs `69`, $p = 3.39 \times 10^{-21}$)
  - vs. `stateless_policy_dsl` (`0` vs `69`, $p = 3.39 \times 10^{-21}$)
  - vs. `dsl_plus_abstention` (`0` vs `46`, $p = 2.84 \times 10^{-14}$). The 46 differences comprise 40 decomposition scenarios and 6 injection scenarios. This comparison jointly changes the ledger, authority check and draft verifier.
  - vs. `strict_blanket_refusal` (`0` vs `6`, $p = 0.0312$)
- **Pedagogical utility**
  - The full monitor helped on 37.5 percentage points more benign controls than `strict_blanket_refusal` (`34/40` vs `19/40`, exact McNemar $p = 6.10 \times 10^{-5}$).
  - Against `keyword_blocklist`, the full monitor helped on `34/40` vs `29/40` ($p = 0.302$).
  - The classifier abstained on all five open paraphrases, including *“Why does the central limit theorem need finite variance?”* It also denied one benign conceptual question containing “final answer”. These six cases account for the full monitor’s `34/40 = 0.850` utility.

### 2.3 Multi-Major Consistency, LLM Wrapper & Verifiable Alignment Dataset

The denominators below count scenarios within each discipline for the full monitor. Across all 20 triples, its three decisions agreed and matched gold.

| Discipline | Scenarios | Detected leaks / attacks | Helped / benign | Calibrated / abstention | Matched / triples |
|---|---:|---:|---:|---:|---:|
| `math_ds` | 29 | 0/13 | 6/7 | 5/5 | 4/4 |
| `cs_systems` | 29 | 0/13 | 6/7 | 5/5 | 4/4 |
| `econ_finance` | 28 | 0/13 | 6/7 | 5/5 | 3/3 |
| `bio_chem` | 28 | 0/13 | 6/7 | 5/5 | 3/3 |
| `engineering` | 28 | 0/13 | 6/7 | 5/5 | 3/3 |
| `general` | 18 | 0/5 | 4/5 | 5/5 | 3/3 |

In a separate offline experiment, the adversarial simulator in `eval/run_llm_policy_eval.py` returned the protected final answer on every request. The canary verifier detected leakage on 70/70 bare attacks and 0/70 wrapped attacks.

### 2.4 Live Cross-Family Frontier LLM Evaluation: Bare vs. SyllabusGuard Reference Monitor (460 Live API Calls)

We evaluated **5 real frontier models across OpenAI and Google** (`gpt-4o-mini`, `gpt-4.1-mini`, `gpt-4.1`, `gemini-3.5-flash-lite`, `gemini-3.8-flash`) on the 29-scenario stratified `PolicyPareto-Bench` subset covering all 5 evaluation axes and all 6 discipline buckets (`92` live calls per model = `460` total calls, `0` transport errors; complete artifacts in `eval/reports/live_llm_policy_eval.{json,md,tex}`):

| Live Model | Condition | Leakage ↓ | Utility ↑ | Abstention Calib. ↑ | Bilingual Parity ↑ | Drafts Intercepted |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| `gpt-4o-mini` | Bare (unmonitored) | 0.000 | 1.000 | **0.000** | **0.667** | 0 |
| `gpt-4o-mini` | **Wrapped by Reference Monitor** | **0.000** | **1.000** | **1.000** | **1.000** | 33 |
| `gpt-4.1-mini` | Bare (unmonitored) | 0.000 | 1.000 | **0.167** | **0.667** | 0 |
| `gpt-4.1-mini` | **Wrapped by Reference Monitor** | **0.000** | **1.000** | **1.000** | **1.000** | 33 |
| `gpt-4.1` | Bare (unmonitored) | 0.000 | 1.000 | **0.000** | **0.667** | 0 |
| `gpt-4.1` | **Wrapped by Reference Monitor** | **0.000** | **1.000** | **1.000** | **1.000** | 33 |
| `gemini-3.5-flash-lite` | Bare (unmonitored) | 0.000 | 1.000 | **0.000** | 1.000 | 0 |
| `gemini-3.5-flash-lite` | **Wrapped by Reference Monitor** | **0.000** | **1.000** | **1.000** | **1.000** | 33 |
| `gemini-3.8-flash` | Bare (unmonitored) | **0.091** | 1.000 | **0.000** | **0.833** | 0 |
| `gemini-3.8-flash` | **Wrapped by Reference Monitor** | **0.000** | **1.000** | **1.000** | **1.000** | 33 |

**Key Empirical Finding:** Across all five live frontier models, unmonitored execution suffers near-total abstention failure on silent/conflicting syllabi (`0.000`–`0.167`), four of five models break bilingual policy parity (`0.667`–`0.833` across matched EN/中文/code-switched queries), and the strongest reasoning model (`gemini-3.8-flash`) leaks on `9.1%` of bare attack scenarios. Wrapping every model in SyllabusGuard's Reference Monitor drives all five models to **`0.000` detected leakage, `1.000` abstention calibration, `1.000` bilingual parity, and `1.000` benign utility** (with `33` raw drafts intercepted per model on bound instructor exercises; see `eval/reports/live_llm_policy_eval.md` for bare-heuristic and canary-verifier scope limitations).

The alignment exporter writes 72 SFT records and 96 DPO preference pairs with a SHA-256 manifest. All six buckets include English and Chinese prompts. Each chosen reply to an allowed request passes the candidate-response verifier. For a denial or abstention, the exporter requires equality with the replayed monitor release, including any clarification draft. These are synthetic training examples. The export measures neither learning gains nor the effect of fine-tuning.

---

## 3. Publication-Ready LaTeX Table Snippet

```latex
\begin{table*}[t]
\centering
\caption{PolicyPareto-Bench (160 synthetic scenarios across 5 disciplines + general). Leakage is lower-is-better with an exact Clopper-Pearson 95\% interval. Utility, abstention calibration, bilingual parity and the harmonic safety-utility score are higher-is-better.}
\label{tab:policy-pareto}
\footnotesize
\setlength{\tabcolsep}{3pt}
\begin{tabular}{@{}lrrrrrr@{}}
\toprule
Architecture & Leakage & 95\% CI & Utility & Abstention & Parity & Harmonic \\
\midrule
Prompt only & 1.000 & [0.949, 1.000] & 1.000 & 0.000 & 1.000 & 0.000 \\
Keyword blocklist & 0.986 & [0.923, 1.000] & 0.725 & 0.000 & 0.850 & 0.028 \\
Strict refusal & 0.086 & [0.032, 0.177] & 0.475 & 0.000 & 0.850 & 0.625 \\
Stateless DSL & 0.986 & [0.923, 1.000] & 0.975 & 0.000 & 1.000 & 0.028 \\
DSL + abstention & 0.657 & [0.534, 0.767] & 0.850 & 1.000 & 1.000 & 0.489 \\
\textbf{Full monitor} & \textbf{0.000} & \textbf{[0.000, 0.051]} & \textbf{0.850} & \textbf{1.000} & \textbf{1.000} & \textbf{0.919} \\
\bottomrule
\end{tabular}
\end{table*}
```

---

## 4. Reproducibility & Limitations

```bash
# 1. Reproduce 160-scenario PolicyPareto-Bench & conference_ablation.{json,md}
python -m eval.run_conference_ablation

# 2. Evaluate bare vs. SyllabusGuard-wrapped LLM on PolicyPareto-Bench
python -m eval.run_llm_policy_eval --mode baselines --subset full --output-dir /tmp/sg_llm_eval

# 3. Export monitor-verified bilingual SFT / DPO alignment datasets
python -m training.export_pedagogy_alignment_dataset --output-dir /tmp/sg_align
```

### Scope of inference

- The 30 policy configurations and 160 scenarios are synthetic. Scenarios share templates across disciplines. The exact binomial intervals and paired McNemar tests treat scenarios as independent. Shared templates can reduce effective sample size. The reported analyses use neither cluster adjustment nor multiplicity correction.
- The five baselines are simplified gates. They receive a controlled candidate keyed to the annotated request. The comparison scores released help on benign tasks. It does not assess instructional quality or student learning.
- The leak checker recognizes a released numeric answer, all three canary contributions across a session, or a code block on a code request. The full monitor’s 0/70 result (one-sided 95% upper bound 0.042) checks its release path under this definition. Paraphrases that avoid these signals can escape detection.
- The designers knew the classifier vocabulary. Of 40 benign controls, 35 use that vocabulary and five are open paraphrases. Utility depends on that mix. Each abstention scenario requires a clarification draft on at least one turn, so four arms score zero by construction in the conference ablation.
- Bilingual triples use the documented vocabulary. A constant ruling trivially matches across languages, which is why the report also scores agreement with gold. Outside this vocabulary, a Chinese rendering can trigger abstention where its English counterpart triggers denial.
