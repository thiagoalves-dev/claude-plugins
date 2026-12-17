# Reviews — every code and security review, phase or final

Applies to every review step: each phase's 3.N.2.2 (code) and 3.N.2.3 (security), and the global
4.1000 (final code review) and 4.1001 (final security review). A review is never the agent reading
its own diff: it runs the review skills, checked against the rules, and records how it ran.

`SPRINT = python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sprint.py" -C <project root>`

## 1. Gather the rules

`SPRINT review-context <ID>` lists everything the review checks against. Read all of it:

- **The repo's rules**: its CLAUDE.md / AGENTS.md, contributing docs, PR template and `.ai/` files
  (listed per repo), plus every file those reference.
- **Company rules**: the files in `.sprint.json` `review.rules` (PR policy, platform rules,
  security-sensitive definition…), set with `SPRINT review-config --add-rule <path>`.
- **The item's Standards and Requirements.**
- **Best practices** for the language and framework, where the rules above say nothing.

## 2. Run, in this order

1. **The repo's own review tools**, if it has any (a CI review job, a label-triggered AI review, a
   linter or static analysis it documents). A bot's review is an extra input, never a replacement.
2. **`/code-review <level>`** for a code review step (`level` from `review-context`, default
   `high`; `max` or `ultra` only when the person asks). Target: the phase's changes (its branch
   against the previous phase's branch or the base) for 3.N.2.2; the whole change on the top of the
   stack for 4.1000.
3. **`/security-review`** for a security review step, on the same target.
4. **A rules check by the agent**: go through the diff against every rule gathered in step 1 and
   the Requirements, so a finding can cite its rule ("CLAUDE.md: no inline comments").

The security review also says whether the change matches the project's security-sensitive
definition (when the rules define one), so the PR gets the right label before it opens.

## 3. Findings

Every finding (from any of the four) becomes a sub-entry tied to the step:
in a phase, `SPRINT check add <ID> 3.N.1 "<fix> (<rule or skill>)" --from 3.N.2.2`; for a final
review, `SPRINT check finding <ID> "<fix>" --from 4.1000 --repo <repo>`. The step can't be ticked
while one is open. After the fixes, the review runs again (all four parts) before it's ticked.

## 4. Tick: record how it ran

```
SPRINT check done <ID> 3.1.2.2 --note "code-review high + repo review job + rules check (CLAUDE.md, .ai/style.md, pr-policy.md): 2 findings fixed" --commit api=653ada2
SPRINT check done <ID> 4.1001 --note "security-review + rules check: 0 findings; not security-sensitive" --commit api=<HEAD> --commit web=<HEAD>
```

- The CLI refuses a review tick without `--note` and a `--commit <repo>=<sha>` per repo reviewed,
  and never accepts n/a for a review.
- **Final reviews (4.1000, 4.1001) run on the latest commit**: the CLI refuses a commit that isn't
  each repo's current HEAD. They're never "covered by the phase reviews".
- A commit after a final review makes it stale: `SPRINT reviews <ID>` lists them, and
  `/sprint:status` and the hook show them; `SPRINT reviews <ID> --reopen` reopens them to run again.
