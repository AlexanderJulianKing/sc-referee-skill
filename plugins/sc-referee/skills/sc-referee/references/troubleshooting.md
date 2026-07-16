# Troubleshooting

## Install

**sc-referee is NOT on PyPI.** `pip install sc-referee` fails with "package not found" — that is
expected, not a bug. The wheel ships inside this skill at
`assets/sc_referee-0.0.1-py3-none-any.whl`. Install that file:

```bash
pip install "<skill_dir>/assets/sc_referee-0.0.1-py3-none-any.whl[engine]"
```

**`uv: command not found`** — `uv` is not guaranteed to exist in the host sandbox. Use `pip`. Do not
try to install `uv` first.

**Wrong Python** — the wheel pins `>=3.11,<3.12`. On 3.12+ pip fails with exactly:

```
ERROR: Package 'sc-referee' requires a different Python: 3.12.13 not in '<3.12,>=3.11'
```

Check first with `python --version`. If you see that error, **stop and report it verbatim**. Do not
substitute another interpreter, do not build from source, do not `--ignore-requires-python`, and do not
proceed with a partial review. It is a packaging constraint for the maintainer to resolve, not
something to route around.

**`sc-referee: command not found`, or `No module named 'sc_referee'` after a successful install** —
almost always TWO INTERPRETERS, not a bad install. A host can run one interpreter in the shell,
another in a notebook kernel, and a third in a workspace virtualenv; `pip install` into one is
invisible to the others. `python -m sc_referee.cli` does NOT fix this on its own, because it fails
for the same reason.

Ask the failing shell which interpreter it uses, then install with that interpreter's pip:

```bash
python -c "import sys; print(sys.executable)"
"<that dir>/pip" install "<skill_dir>/assets/sc_referee-0.0.1-py3-none-any.whl[engine]"
```

Do not search the filesystem for the package, and do not create a new environment to escape it. On
some hosts environment creation fails outright with `critical libmamba filesystem error: in
current_path: call to getcwd failed: Operation not permitted`. That is a host quirk, not your
problem to solve: install into the interpreter that already exists.

**`no supported data matrix found`** — a config error (exit 2), not a bug. The engine reads an
`.h5ad` (counts in `X` or a `counts` layer, cell metadata in `obs`), or `counts.csv` (cells × genes,
cell-id index) plus `obs.csv`. Build one of those from the scientist's data; do not reshape their
originals in place.

**The `engine` extra fails but the base wheel installs** — pydeseq2/scanpy come from PyPI and need
network. Without them you must pass `--engine simple`, which is advisory only and cannot block. Say so.

**Offline** — the base wheel is bundled and installs offline; the `engine` extra is not. The audit
itself makes no network call once installed.

## Engine selection

**`--engine pydeseq2`** (default) — the recompute path. A check can **block**. Requires the `engine`
extra (`pydeseq2`, `scanpy`).

**`--engine simple`** — **advisory only, cannot block.** If you fall back to this because the extra is
missing, say so explicitly in your summary. A "clean" simple-engine run is much weaker than a clean
pydeseq2 run and must not be reported as equivalent.

## Exit codes from `audit`

The exit code is a **CI signal, not the verdict**. Read `referee-report.json` for the verdict.

| Code | Meaning | What you do |
|---|---|---|
| `0` | no **blocker** fired — **this does not mean clean** | read `worst_status` / `fully_audited` / `coverage` from the JSON and report those. A `major` flagged finding exits `0` |
| `1` | a blocker fired | a *successful* audit that found a real problem. Report it. Do not retry, work around, or soften it |
| `2` | the design cannot be evaluated | a config problem. Fix `sc-referee.yaml` with the scientist; do not reinterpret the science |

Worked example — a real run on a folder whose analyst adjusted for quality proxies but omitted the
batch variable exits `0`, and its JSON says:

```
worst_status: major        fully_audited: false      ci_conclusion: neutral
coverage.human_states: {clear: 2, flagged: 1, not_checked: 3}
findings[0]: confounding | major | flagged
  "condition is partly confounded with a technical variable (run) that your model leaves out..."
```

Exit `0`, and yet there is a major confounding finding. Report the JSON, never the exit code.

## Unsupported or unevaluated

If the engine says a check is unsupported, not run, or needs evidence, relay that verbatim. **Never
convert it to "clear," "fine," or "passed."** Unsupported scope is the honest answer, and misreporting
it is the single worst failure mode of this skill.

## Design keeps coming back wrong

`init` is a deterministic heuristic and is often wrong about experimental unit and replicate structure —
that is the whole reason a human confirms. Edit `sc-referee.yaml` directly with the scientist's answers
and re-run `sc-referee confirm <folder>`. Changing the analysis after confirming invalidates the
binding; re-confirm before auditing again.

## Multi-file / multi-step analyses

`sc-referee bundle <export>` inventories a multi-step export — it **parses, never runs** it — and says
honestly what can be audited. `sc-referee compile <folder>` takes a raw folder through bindings, the
human ceremony, and model-free replay.
