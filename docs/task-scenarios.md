# Task scenarios

[Notes index](README.md) · Previous: [01-baseline.md](01-baseline.md)

Date: 2026-12-30  
Folder: `elfdesk-memory`  
Python: `C:\Users\Owner\.venvs\elfdesk`

One section per TODO. Each section has the goal, the code, and the checks we ran.

Work order: TODO 1, then TODO 2, and so on. After each TODO: automated test, then a real Redis or Postgres look.

## Progress

| TODO | Status |
| --- | --- |
| 1 Sign-in tokens | Done |
| 2 Chat list | Next |
| 3–10 | Later |

## TODO 1. Sign-in tokens

**Goal.** After sign-in, later requests prove who is asking. The model never chooses the user. The token expires by itself.

**File.** `elfdesk/sessions.py`  
**Store.** Redis `STRING`  
**Key.** `elfdesk:token:{token}` → user ID  
**Expiry.** `TOKEN_TTL_SECONDS` = 3600 (seconds). Reason: [DESIGN.md](../DESIGN.md)

**Given.** `login` looks the email up in `USERS`, rejects unknown emails, and mints a random token. `token_key` builds the Redis key. The API later calls `resolve_token` on `Authorization: Bearer <token>`.

**Code.**

```python
# TODO 1a
redis_client.set(token_key(token), user["user_id"], ex=TOKEN_TTL_SECONDS)

# TODO 1b
return redis_client.get(token_key(token))
```

`ex=` is seconds. An expired key is already gone, so `GET` returns `None`.

### Scenario A. Automated test

```text
C:/Users/Owner/.venvs/elfdesk/Scripts/python.exe -m pytest tests/test_task01_tokens.py -q
```

Observed:

```text
....                                                                     [100%]
4 passed in 2.12s
```

| Check | Expected |
| --- | --- |
| Login as `noel@example.com` | Redis holds `user_noel`, and the key has a TTL |
| Login as `  HOLLY@example.com ` | `resolve_token` returns `user_holly` |
| Made-up token, unknown email | both return `None` |
| Delete the key, then resolve | `None` (same as Redis expiry) |

### Scenario B. Redis look

Start Python, then sign Noel in and read Redis:

```text
C:/Users/Owner/.venvs/elfdesk/Scripts/python.exe
```

```python
from elfdesk.sessions import login, resolve_token, token_key
from elfdesk.config import redis_client

token = login("noel@example.com")
print(token)
print(resolve_token(token))
print(redis_client.get(token_key(token)))
print(redis_client.ttl(token_key(token)))
```

These lines must run inside Python (`>>>`). Pasted into bash they fail with `from: command not found`.

Observed:

```text
KH3SbU0vWa2xIt85HnyKaogwifT6-3bH
user_noel
user_noel
3600
```

| Printed line | Meaning |
| --- | --- |
| `KH3SbU0vWa2xIt85HnyKaogwifT6-3bH` | the new token (the next run prints a different one) |
| `user_noel` | TODO 1b read the user ID back |
| `user_noel` | Redis itself holds the same value |
| `3600` | the key expires in 1 hour (`ex=` was set) |

### Result

TODO 1 passed Scenario A and Scenario B.

Next: TODO 2, the chat list, in `elfdesk/sessions.py`.
