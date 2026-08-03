# sc-referee skill

The Claude Code and Codex plugin for
[sc-referee](https://github.com/AlexanderJulianKing/sc-referee), a conservative evidence compiler
for scientific analyses.

It inspects a project without running project-authored code. It reports narrowly demonstrated
issues, preserves important unknowns as questions or disclosures, and states what it could not
check. A quiet audit is not a certificate that an analysis is correct.

## Install

### Claude Code

Run these commands inside Claude Code:

```text
/plugin marketplace add AlexanderJulianKing/sc-referee-skill
/plugin install sc-referee@sc-referee
/reload-plugins
```

Then ask Claude to audit a project or invoke `/sc-referee:scientific-audit` directly.

### Codex

Run:

```bash
codex plugin marketplace add AlexanderJulianKing/sc-referee-skill
codex plugin add sc-referee@sc-referee
```

Start a new task, then ask Codex to audit a project or invoke
`$sc-referee:scientific-audit` directly.

## First use

The plugin includes the exact `sc-referee` 0.3.0 engine wheel. On first use, the skill:

1. verifies the wheel against its pinned SHA-256 digest;
2. asks before creating an isolated runtime or using the network;
3. installs the engine and its declared dependencies under `~/.cache/sc-referee-skill`; and
4. reuses that content-bound runtime on later audits.

Python 3.11 or newer is required. The engine wheel is bundled, but its third-party dependencies
are downloaded during the approved first-use setup, so initial setup is not fully offline. Nothing
is installed into the project being audited, and project setup files, scripts, notebooks, and
workflows are not executed. The bootstrapper uses the platform-native virtual-environment layout
(symlinks on POSIX systems and copies on Windows), with one clean retry using the alternate layout
for Python distributions or filesystems that require it.

## Included skills

- `scientific-audit` runs and interprets a conservative post-hoc audit.
- `method-contract` freezes either the bounded expected-count/background profile or one atomic
  scientist-authorized option from the installed scientific-check registry before implementation,
  then binds it automatically to a later audit.

The audit can recognize registered, evidence-backed patterns in supported source and result
formats. These include some design, model, selection-reuse, effect-size, sequence-record boundary,
selected cross-artifact feature-identifier, and result-consistency problems. Registered method
choices can be frozen before coding and compared automatically during the later audit. A selected exact
feature-identifier mismatch first becomes a focused human question; it is not silently called a
Finding. Unsupported languages, opaque operations, missing context, and scientific questions that
require human judgment remain explicit coverage limits rather than being guessed at.

The bundled engine also contains the generic contract-bound comparison path exercised across ten
development task families and the domain-neutral dependence evaluator. These paths remain
experimental: without separately published qualification for an exact binding, they produce
evaluation-only candidates, questions, covered negatives, or disclosures—not production Findings.

## Privacy and authority

The runtime needs no sc-referee account or API key. Files and reports stay in the environment where
the plugin runs, subject to the host application's own data handling. The generated audit bundle
and HTML report—not conversational wording—are authoritative.

## Development checks

```bash
python3 -m unittest discover -s tests -v
python3 plugins/sc-referee/scripts/bootstrap_runtime.py --check
```

## License

Apache-2.0. The bundled wheel is pinned to the source commit recorded in
`plugins/sc-referee/assets/runtime-manifest.json`.
