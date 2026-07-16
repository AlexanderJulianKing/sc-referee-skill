# What leaves the machine

Read this if the scientist asks what is shared, or before you consider pasting anything large.

## What stays local

- **Raw analysis files.** The engine reads the granted folder in place. Nothing uploads them.
- **The full report.** `referee-report.html` / `.json` are written into the execution environment and
  are the authoritative result. Point the scientist at the file; do not paste it wholesale.
- **`sc-referee.yaml`.** The reconstructed design lives beside the analysis.

"Local" means **the environment the engine ran in**. If your host executes code on managed remote
compute rather than the scientist's own machine, say that plainly rather than claiming the files never
left their laptop. What is reliably true either way: **nothing is sent to Referee-operated
infrastructure — there is no Referee server in this path.**

## What crosses to the model

Anything you read into context crosses the Anthropic boundary. That includes the design yaml, the
findings you relay, and any file you open. This is expected — the scientist chose to use an assistant
— but it should be deliberate rather than accidental:

- Read the design yaml (small, necessary).
- Read the audit's structured output (necessary to relay).
- **Do not** read the full HTML report into context unless the scientist explicitly asks you to
  inspect it. Opening it in their browser is not disclosure; pasting it into chat is.
- **Do not** page through raw matrices, count tables, or bulk result rows "to have a look." You are
  not the reviewer; the engine is.

## No second credential

The skill never asks for a Referee API key, and it does not need `ANTHROPIC_API_KEY`. You are the
model in this loop: `init --emit-input` hands you the folder summary and the roles schema, and
`init --proposal` takes your answer back, so nothing here calls out to a second model. A key would
buy a worse classification than yours — you can read the folder. If you find yourself wanting one,
something is wrong; stop and say so.

Your proposal is data, not authority. It fills roles only, the engine synthesizes every formula from
those roles and the data, and no check can render a verdict until the scientist ratifies the design.

## No hosted profile

There is a hosted connector/sidecar profile in this project. It is **not** part of this skill and must
never be installed, enabled, or contacted implicitly. If someone wants it, that is a separate,
explicit installation with its own consent.
