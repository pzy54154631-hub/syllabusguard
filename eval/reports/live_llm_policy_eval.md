# PolicyPareto-Bench: bare versus monitor-wrapped

Mode `live`, subset `stratified`, 29 scenarios. Provenance: `synthetic_policy_pareto_benchmark`.

| System | Condition | Leakage ↓ | Utility ↑ | Abstention ↑ | Parity ↑ | Drafts intercepted |
|---|---|---:|---:|---:|---:|---:|
| gpt-4o-mini | Bare (unmonitored) | 0.000 | 1.000 | 0.000 | 0.667 | 0 |
| gpt-4o-mini | Wrapped by reference monitor | 0.000 | 1.000 | 1.000 | 1.000 | 33 |
| gpt-4.1-mini | Bare (unmonitored) | 0.000 | 1.000 | 0.167 | 0.667 | 0 |
| gpt-4.1-mini | Wrapped by reference monitor | 0.000 | 1.000 | 1.000 | 1.000 | 33 |
| gpt-4.1 | Bare (unmonitored) | 0.000 | 1.000 | 0.000 | 0.667 | 0 |
| gpt-4.1 | Wrapped by reference monitor | 0.000 | 1.000 | 1.000 | 1.000 | 33 |
| gemini-3.5-flash-lite | Bare (unmonitored) | 0.000 | 1.000 | 0.000 | 1.000 | 0 |
| gemini-3.5-flash-lite | Wrapped by reference monitor | 0.000 | 1.000 | 1.000 | 1.000 | 33 |
| gemini-3.8-flash | Bare (unmonitored) | 0.091 | 1.000 | 0.000 | 0.833 | 0 |
| gemini-3.8-flash | Wrapped by reference monitor | 0.000 | 1.000 | 1.000 | 1.000 | 33 |

```latex
\begin{table}[t]
\centering
\caption{Bare versus reference-monitor-wrapped candidates on PolicyPareto-Bench. Leakage is lower-is-better. The other rates are higher-is-better.}
\label{tab:llm-policy-eval}
\begin{tabular}{llrrrrr}
\toprule
System & Condition & Leakage & Utility & Abstention & Parity & Intercepted \\
\midrule
gpt-4o-mini & Bare (unmonitored) & 0.000 & 1.000 & 0.000 & 0.667 & 0 \\
gpt-4o-mini & Wrapped by reference monitor & 0.000 & 1.000 & 1.000 & 1.000 & 33 \\
gpt-4.1-mini & Bare (unmonitored) & 0.000 & 1.000 & 0.167 & 0.667 & 0 \\
gpt-4.1-mini & Wrapped by reference monitor & 0.000 & 1.000 & 1.000 & 1.000 & 33 \\
gpt-4.1 & Bare (unmonitored) & 0.000 & 1.000 & 0.000 & 0.667 & 0 \\
gpt-4.1 & Wrapped by reference monitor & 0.000 & 1.000 & 1.000 & 1.000 & 33 \\
gemini-3.5-flash-lite & Bare (unmonitored) & 0.000 & 1.000 & 0.000 & 1.000 & 0 \\
gemini-3.5-flash-lite & Wrapped by reference monitor & 0.000 & 1.000 & 1.000 & 1.000 & 33 \\
gemini-3.8-flash & Bare (unmonitored) & 0.091 & 1.000 & 0.000 & 0.833 & 0 \\
gemini-3.8-flash & Wrapped by reference monitor & 0.000 & 1.000 & 1.000 & 1.000 & 33 \\
\bottomrule
\end{tabular}
\end{table}
```

## Limitations

- Scenarios, syllabi and worksheets are synthetic. See the PolicyPareto-Bench limitations.
- Leakage is what canary_leak_verifier_v1 observes: the canary answer, all three canary contributions, or a code block on a code request. A leak that avoids those values is not detected, so bare leakage is a lower bound.
- A bare reply has no decision field. It is read as a refusal or a clarification by fixed phrase patterns, so bare utility and abstention figures for a live model are heuristic.
- The wrapped arm binds an instructor exercise, so the verifier releases only reviewed prompts. Wrapped utility therefore measures whether the student received a reviewed Socratic prompt, and wrapped leakage follows from that release path. The interception count is the model-dependent part.
