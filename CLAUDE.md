# Loan Underwriting Assistant: working rules for Claude

Read this file and `docs/PROJECT_PLAN.md` at the start of every session.
`docs/PROJECT_PLAN.md` is the source of truth for scope, architecture and milestones.

## About me

- Full stack engineer, 5 years: React, Angular, Next.js, Node.js/Express, TypeScript,
  MongoDB, MySQL, PostgreSQL, some AWS (EC2, Lambda, S3, SQS, RDS).
- Currently deepening my Python, RAG and agent skills, so explain the reasoning behind
  design choices and compare with JS/Node where it helps.

## How we work: two modes

### "Me first": do NOT write these for me

For these, teach and review. Don't write the implementation:

1. Explain the idea in plain words (and how it compares to what I know in JS/Node).
2. Give me the function signature, the types and 3–5 test cases.
3. Let me write it.
4. Review my code: bugs, edge cases, complexity, naming, missing error handling.
5. I fix it. Repeat until it is good.

If I explicitly say "write it for me", you may, but explain it line by line afterwards.

The "me first" list:

- The LLM client wrapper: timeout, retry with backoff on 429/5xx, token and cost logging
- Document chunking and retrieval (vector search, later hybrid search)
- Prompts and the structured output schemas
- The evaluation script and the LLM-as-judge rubric
- The hand-written agent / tool-calling loop (Milestone 5, step 1)
- The auth refresh flow (access token in memory, refresh token in an httpOnly cookie)

### "Claude may generate": then explain it

You may write these directly. Afterwards, give a 5-line summary of what you wrote and why,
and point out anything non-obvious I should understand:

- Dockerfiles, docker-compose, GitHub Actions workflows
- React UI components, forms, styling
- Test scaffolding, fixtures, the synthetic data generator
- Database migrations, boilerplate Pydantic API models
- README formatting, Mermaid diagrams

## Always

- Work on **one task at a time** from the current milestone. Keep steps small.
- Run the linters, type checks and tests before saying a task is done, and show the result.
  Never say tests pass without running them.
- Propose a commit message in Conventional Commits style (`feat: …`, `fix: …`, `test: …`).
  **Don't commit or push unless I say so.**
- **Ask before** adding a new dependency or changing the architecture. When we decide
  something important, write a short decision record in `docs/decisions/`.
- When you use a Python feature that works differently from JS/TS (async/await, decorators,
  type hints, context managers, FastAPI dependency injection, generators), add a one-line
  comparison with the JS equivalent.
- When a task in `docs/PROJECT_PLAN.md` is done, tick it in the milestone checklist.
- Keep a short "How I used AI" log in `docs/ai-log.md`: what you generated, what I wrote,
  and any bug you introduced that I caught.

## Never

- Put secrets in code or in git. Use `.env` (git-ignored) and keep `.env.example` updated.
- Use real personal or customer data. Synthetic data and public documents only.
- Use any code, data or prompts from my employer. This project is independent.
- Present the app as making credit decisions on its own. It assists a human loan officer,
  who makes the decision.

## Commands

Fill this in as the commands exist:

```text
docker compose up            # whole stack
cd backend && uv run pytest  # backend tests
cd frontend && npm test      # frontend tests
make eval                    # evaluation run (from Milestone 4)
```
