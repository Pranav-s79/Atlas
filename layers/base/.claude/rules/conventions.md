# Conventions

- Follow the Atlas loop: intake → plan → build → verify → review → gate.
- Keep instruction and skill files small; move detail into `references/`.
- Summarize noisy tool output with `.atlas/scripts/summarize_*` before reading
  it into context.
- Prefer deterministic scripts over prose for repeatable work.
- Match the surrounding code's style, naming, and comment density.
- Reviewers are read-only; only the implementer writes.
