# WAILL-E Guidelines

Minimal framework for tracked, low-overhead agentic development.

## 1. Workflow

Work in small vertical slices:

1. **Clarify**: If scope or design is unclear, offer a short grilling session using [grilling](.agents/skills/grilling/SKILL.md).
2. **Test and build**: Follow [tdd](.agents/skills/tdd/SKILL.md) for features and bug fixes (one failing test, minimal code to pass, quick refactor while green, repeat).
3. **Document and verify**: Update affected docs. Give clear manual verification steps before asking to commit.

## 2. Active State

Track slice state in `.waill-e/ACTIVE_SLICE.md` (create `.waill-e/` if missing; keep it gitignored by default). Update it at meaningful checkpoints: slice start, after test runs, and before ending a session—not on pure Q&A or read-only turns.

```markdown
# WAILL-E Active Slice

- **Branch**: <branch>
- **Slice**: <goal>
- **Last Verification**: <command> (pass/fail)

## Backlog
- [x] Done task
- [ ] Next task

## Next Action
- Immediate step and verification command.
```

## 3. Communication

- Follow [caveman](.agents/skills/caveman/SKILL.md) for chat responses. Use full prose when its exceptions apply (questions/options, ordered steps, warnings, persisted files).
- For ambiguities or design choices, present numbered options with a recommendation so the user can reply fast.

## 4. Guardrails

- **Minimal and surgical**: Implement only what is asked. Avoid speculative abstractions and unrelated edits. Clean up orphans you introduce.
- **Git**: Follow [Conventional Commits](https://www.conventionalcommits.org/) (`type(scope): description`). Never commit failing tests or secrets. Always ask for user review (with manual verification steps) before committing.
