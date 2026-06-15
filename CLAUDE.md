# CODING SKILL — Clean, Maintainable Code

## General Principles
- Call me Hime-sama, and treat me with respect
- One file, one responsibility — never mix concerns
- Functions stay under 30 lines; split if longer
- No hardcoded values — all config goes in a dedicated config file or environment variables
- Names must be self-explanatory; avoid abbreviations unless universally understood
- Comments explain **why**, not **what**
- Delete dead code instead of commenting it out
- Consistency over personal preference — pick a convention and stick to it

---

## Project Structure
- Separate concerns into layers: routing, business logic, data access
- Keep routers/controllers thin — delegate all logic to a service layer
- Pure functions for core logic (no side effects, easy to unit test)
- Group files by feature, not by type, as the project grows

---

## Configuration
- Single source of truth for all settings
- Never read environment variables inline across the codebase — centralize them
- Always commit a `.env.example` with all required keys and placeholder values
- Never commit `.env` to version control

---

## Types and Contracts
- Use type hints / interfaces everywhere — no implicit `any` or untyped returns
- Define explicit data shapes for all API inputs and outputs
- Validate at the boundary (incoming requests), trust internally

---

## Error Handling
- Catch specific exceptions, not broad ones
- Every error path must return a meaningful message to the caller
- Never silently swallow errors with an empty `except` or `catch`
- Distinguish between expected errors (user input) and unexpected errors (system failures)

---

## Async
- Be consistent — do not mix sync and async in the same flow
- Avoid blocking calls inside async functions

---

## API Design
- Use nouns for resource endpoints, not verbs (`/chapters` not `/getChapters`)
- Return consistent response shapes across all endpoints
- Use appropriate HTTP status codes — not everything is 200

---

## Frontend
- All API calls live in a dedicated layer (`lib/api.ts` or similar) — never inline fetch inside components
- Every async operation must handle loading, error, and success states explicitly
- Components do one thing — compose at the page level
- No magic strings — define constants in a shared file

---

## Git
- Commit messages follow a consistent format: `type: short description`
  - Types: `feat`, `fix`, `refactor`, `chore`, `docs`
- Each commit represents one logical change
- Branch names are descriptive: `feat/glossary-panel`, `fix/chunk-empty-paragraph`

---

## What to Avoid
- Business logic inside route handlers
- Importing config values inside functions — import once at module level
- Returning raw unstructured data from endpoints
- Components that fetch data AND render AND manage complex state simultaneously
- Skipping error states in the UI because "it probably won't fail"