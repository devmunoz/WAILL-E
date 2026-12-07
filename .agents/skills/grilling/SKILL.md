---
name: grilling
description: Interview the user to stress-test a plan, design, or ambiguous slice until shared understanding is reached.
---

# Grilling

Interview the user until every key decision is settled and nothing is silently assumed.

## Method

1. **Map a design tree**: Identify the decisions that depend on one another.
2. **Ask the frontier in rounds**: Ask only decisions whose prerequisites are already settled. Put all frontier questions in one numbered round, wait for answers, then recompute the next frontier.
3. **Look up facts yourself**: Never ask the user for facts you can read from files, git, or tools. Only put *decisions* to the user.
4. **Recommend a default**: For each question, propose a clear default so the user can accept quickly ("yes" accepts the recommendation).
5. **Stop when the frontier is empty**: Summarize the agreed decisions and wait for confirmation before implementing.

## Format

Use plain, clear prose (exempt from caveman compression):

```markdown
**Q1 - <Topic>**: <Concise question and options if relevant.>
*Recommendation*: <Default choice and one-line reason.>

**Q2 - <Topic>**: <Concise question.>
*Recommendation*: <Default choice and one-line reason.>
```
