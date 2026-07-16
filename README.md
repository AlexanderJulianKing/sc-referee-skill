# sc-referee

An independent, deterministic referee for computational biology analyses, packaged as an Agent Skill
for **Claude Science** and **Claude Code**.

Referee does not ask a language model whether your analysis looks right. It reconstructs the design
you actually ran, **recomputes the statistically correct procedure**, and reports what it found. When
it cannot establish something, it says *not checked* rather than guessing.

## Install

**Requires Python 3.11.x.** The engine wheel is bundled in this repo; there is nothing to fetch from
PyPI, because sc-referee is not published there.

### Claude Science

1. Download [`sc-referee.zip`](../../releases/latest) from the latest release.
2. Import it as a skill.
3. Ask Claude to review your analysis folder.

### Claude Code

```bash
/plugin marketplace add AlexanderJulianKing/sc-referee-skill
/plugin install sc-referee
```

## How it works

You point it at an analysis folder. Then, in order:

1. **Claude classifies the analysis.** The engine has no API key and does not want one: Claude is
   already in your session, and it reads your folder and hands the engine a proposal. Claude fills in
   *roles only* (which column is the condition, the replicate unit, the genotype dosage). It cannot
   author a formula, because the schema it fills cannot express one.
2. **The engine synthesizes the design** from those roles and your data. A formula derived from the
   data cannot contradict the data.
3. **You ratify it.** Referee shows you what it reconstructed, in plain language, and asks. Nothing
   can be flagged until you confirm the design is right. If Claude got it wrong, this is where you
   fix it.
4. **The engine audits and recomputes**, and writes an HTML report plus a JSON verdict.

## What it checks

Fourteen registered checks, each declaring the evidence it needs and the strongest conclusion that
evidence supports:

`confounding` (four variants, including random-intercept and conditional) · `experimental_unit`
(pseudoreplication) · `multiple_testing` · `count_model` · `double_dipping` · `effect_size` ·
`pseudobulk_integrity` · `pairing` · `contamination_confound` · `allele_orientation` ·
`hic_loop_strength`

## Honest limits

Please read these. They are the point, not fine print.

- **A clean audit means "no supported check fired."** It does not mean the analysis is correct.
  Referee only knows what it supports.
- **Exit code 0 does not mean clean.** It means no *blocker* fired. A `major` finding also exits 0.
  The verdict lives in the JSON (`worst_status`, `fully_audited`, `coverage`), and the skill instructs
  Claude to read it from there.
- **"Not checked" is a real answer.** When the folder does not establish something (say, which allele
  a genotype dosage counts, which decides the *sign* of an eQTL effect), Referee abstains and tells you
  what is missing. It will not guess, because a plausible guess is worse than a gap.
- **Nothing blocks before you ratify the design.** By construction.
- **The report is authoritative**, not what Claude says in chat. If they disagree, the report is right.
- **Without the `engine` extra**, `--engine simple` is advisory only and cannot block.

## Privacy

Your data and the full report stay in your execution environment. The skill needs no Referee account,
no API key, and no second credential. See
[`references/disclosure.md`](plugins/sc-referee/skills/sc-referee/references/disclosure.md).

## Trouble

See [`references/troubleshooting.md`](plugins/sc-referee/skills/sc-referee/references/troubleshooting.md)
for install problems, unsupported layouts, and engine selection.

## License

Apache-2.0. The engine wheel is built from a private source tree; this repository distributes the
skill and that released artifact.
