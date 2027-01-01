# Loan Underwriting Assistant

Loan Underwriting Assistant helps loan officers review loan applications faster. It summarizes the submitted documents and shows how an application compares with the eligibility criteria.

> This tool assists a human loan officer. It does not make credit decisions.
> It uses only synthetic data and public documents.

## Status

Early development. Only the backend project setup exists so far.

## Planned features

- Loan officer can submit a loan application and receive a summary of the application
- The app will use a large language model to summarize the application and highlight points for the loan officer to review
- The app will include a simple UI for the loan officer to interact with
- The app will show the loan eligibility criteria and how the application meets or does not meet those criteria

## Tech stack

- **In use now:** Python 3.12, uv
- **Planned:** FastAPI, PostgreSQL + pgvector, Redis, React + TypeScript, Docker,
  Next.js, TailwindCSS, OpenAI API

## Getting started

Requires [uv](https://docs.astral.sh/uv/).

```bash
cd backend
cp .env.example .env
uv sync
uv run python --version
```

## License

MIT. See [LICENSE](LICENSE).
