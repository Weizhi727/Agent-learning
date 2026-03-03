# Analysis Markdown Format Specification

This document defines the format for recording past analyses.
Files saved in this format are automatically loaded by the agent as memory/context.

---

## File Naming Convention

```
<FACTORY_CODE>_<topic>_<YYYYMM>.md
```

Examples:
- `TY_yield_202401.md`
- `GL_temperature_correlation_202312.md`
- `TY_defect_rate_distribution_202402.md`

---

## Required Structure

Every analysis file must follow this exact structure:

```markdown
---
factory: TY
date: 2024-01-15
dataset: TY_production_2024Q1.xlsx
analyst: Your Name
tags: correlation, yield, temperature
---

# [Short title of this analysis]

## Context
One paragraph explaining WHY this analysis was done.
What question were you trying to answer? What triggered it?

## Dataset Info
- **Factory**: TY
- **Time Range**: 2024-01-01 ~ 2024-03-31
- **Rows**: 1,200
- **Key Columns**:
  - `column_A`: What this column represents (unit, measurement context)
  - `column_B`: What this column represents
  - `column_C`: What this column represents

## Findings

### [Finding 1 title]
- **Type**: Correlation / Distribution / Trend / Anomaly
- **Columns involved**: `column_A`, `column_B`
- **Method**: Pearson / Spearman / IQR / Visual
- **Result**: Numerical result (e.g. r=0.85, p<0.01)
- **Interpretation**: Plain-language explanation of what the result means
  for this factory context.
- **Visualisation**: `outputs/scatter_column_A_vs_column_B_TY.png`

### [Finding 2 title]
... (repeat as needed)

## Conclusions
- Bullet-point summary of actionable insights.
- What was confirmed, what was surprising.
- What should NOT be re-investigated (already resolved).

## Recommended Next Steps
- [ ] Things that still need investigation
- [ ] Follow-up analyses suggested
- [ ] Columns worth watching

## Notes / Caveats
- Data quality issues noticed (missing values, sensor drift, etc.)
- Assumptions made during analysis
- Limitations of the findings
```

---

## Frontmatter Fields

| Field     | Required | Description |
|-----------|----------|-------------|
| `factory` | Yes      | Factory code in UPPERCASE (TY, GL, …) |
| `date`    | Yes      | Analysis date: YYYY-MM-DD |
| `dataset` | Yes      | Filename of the data used |
| `analyst` | No       | Person who did the analysis |
| `tags`    | No       | Comma-separated keywords for search |

---

## How the Agent Uses These Files

1. **Auto-loading**: At startup the agent calls `build_context_prompt(factory_code)`
   which reads all `analyses/*.md` files matching the factory and prepends them to
   the system prompt as background knowledge.

2. **Avoiding redundancy**: If a finding already exists, the agent will reference it
   rather than re-running the same computation.

3. **Suggesting follow-ups**: The agent reads the `Recommended Next Steps` section
   and may proactively suggest those analyses.

4. **Manual loading**: The user can say
   *"load my previous analysis on TY yield"*
   and the agent will call `load_previous_analysis("TY_yield_202401")`.

---

## Tips for Maximum Agent Usefulness

- **Be specific in column descriptions** — the agent uses these to map natural language
  ("temperature") to actual column names ("amb_temp_C").
- **Record numerical results** — the agent can then compare new runs to past baselines.
- **Use consistent column names** — makes cross-file correlation possible.
- **Mark resolved items as [x]** in Next Steps so the agent knows not to redo them.
- **Add caveats** — helps the agent warn users about known data quality issues.
