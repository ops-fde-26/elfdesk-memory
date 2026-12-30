# Baseline: the blank starter

[Notes index](README.md) · Next: [task-scenarios.md](task-scenarios.md)

Date: 2026-12-29  
Folder: `elfdesk-memory`  
Python: `C:\Users\Owner\.venvs\elfdesk`  
All 10 TODOs still raise `NotImplementedError`.

## What already works

`python -m scripts.check_setup` printed every line OK:

```
Elf Desk setup check
  OK    Python 3.14.0
  OK    .env has OPENROUTER_API_KEY, REDIS_URL and DATABASE_URL
  OK    Redis 8.8.0
  OK    Redis has search and JSON (needed by the checkpointer)
  OK    Postgres connection
  OK    Gift catalogue (132 gifts)
  OK    KEEP_LAST=6 < SUMMARY_AFTER=12
  OK    MAX_CONTEXT_TOKENS=1500
  OK    All TTL values are positive

All good. Start with TODO 1 (see GUIDE.md).
```

The databases and keys are ready. The memory code is not.

## Automated tests

`pytest -q --tb=line` → **28 failed, 8 errors in 6.33s**

| TODO | Result | Why |
| --- | --- | --- |
| 1 tokens | 4 failed | `TODO 1a` / `TODO 1b` |
| 2 chat list | 4 failed | `TODO 2a` / `TODO 2b` |
| 3 checkpointer | 3 errors | fixture calls `make_checkpointer()` |
| 4 trim | 3 failed | `TODO 4` |
| 5 summarise | 3 failed | `TODO 5` |
| 6 store | 3 errors | fixture calls `make_store()` |
| 7 memories | 4 failed | `TODO 7a` / `TODO 7b` |
| 8 tools | 4 failed | `TODO 8a` / `TODO 8b` |
| 9 graph | 3 failed | `TODO 9a` / `TODO 9b` |
| 10 forget | 3 failed | `TODO 10a` |
| end to end | 2 errors | `api.py` imports `make_checkpointer()` |

## Starting the app

`python api.py` stops before the server listens:

```
File "...\elfdesk-memory\api.py", line 31, in <module>
    checkpointer = make_checkpointer()
  File "...\elfdesk\checkpointer.py", line 20, in make_checkpointer
    raise NotImplementedError("TODO 3 is not done yet")
NotImplementedError: TODO 3 is not done yet
```

`python -m elfdesk.sessions` stops at sign-in:

```
File "...\elfdesk\sessions.py", line 39, in login
    raise NotImplementedError("TODO 1a is not done yet")
NotImplementedError: TODO 1a is not done yet
```

## Streamlit, current state

`streamlit run app.py` starts. The sign-in page loads at `http://localhost:8501`:

- Title: Elf Desk
- Email default: `noel@example.com`
- Demo accounts listed: noel, holly, ivy

Clicking **Sign in** shows:

```
The API is not running. Start it with: python api.py
```

The screen exists. Sign-in cannot work until the API stays up, and the API dies on TODO 3.

## Manual check for you

Open a terminal in this Cursor window, `cd` to `elfdesk-memory`, and run:

```
python api.py
```

You should see `NotImplementedError: TODO 3 is not done yet`. Then open `http://localhost:8501` and click Sign in. You should see the API-not-running error.

## What this baseline proves

The gift planner, Redis 8, and Postgres catalogue are in place. Sign-in, chat list, checkpoints, trim, summary, store, memory tools, prompt, and Forget me are all blank. The first build step is TODO 1.

Continue with [TODO 1 in task-scenarios.md](task-scenarios.md#todo-1-sign-in-tokens).
