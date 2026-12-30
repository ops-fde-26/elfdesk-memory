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
| 2 Chat list | Done |
| 3 Checkpointer | Next |
| 4–10 | Later |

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

## TODO 2. Chat list

**Goal.** After sign-in, Elf Desk knows this user's chats and shows the newest first. Using a chat moves it to the top. The list expires after 7 idle days.

**File.** `elfdesk/sessions.py`  
**Store.** Redis sorted set (`ZSET`)  
**Key.** `elfdesk:user:{user_id}:threads`  
**Member.** chat ID  
**Score.** last activity time  
**Expiry.** `CHAT_TTL_SECONDS` = 604800 (seconds). Reason: [DESIGN.md](../DESIGN.md)

**Given.** `threads_key` builds the Redis key. The API calls `touch_thread` when a chat is created or used, and `list_threads` on login and for `GET /threads`.

**Code.**

```python
# TODO 2a
key = threads_key(user_id)
redis_client.zadd(key, {thread_id: time.time()})
redis_client.expire(key, CHAT_TTL_SECONDS)

# TODO 2b
return redis_client.zrevrange(threads_key(user_id), 0, -1)
```

`zadd` adds the chat or updates its score, so the same chat is stored once. `zrevrange` returns newest first. `expire` is seconds.

### Scenario A. Automated test

```text
C:/Users/Owner/.venvs/elfdesk/Scripts/python.exe -m pytest tests/test_task02_chat_list.py -q
```

Observed:

```text
....                                                                     [100%]
4 passed in 5.85s
```

| Check | Expected |
| --- | --- |
| Touch `chat_old`, then `chat_new` | `['chat_new', 'chat_old']` |
| Touch `chat_a` after `chat_b` and `chat_c` | `chat_a` moves back to the top |
| Touch `chat_x` twice | one `chat_x`; key type `zset`; TTL is set |
| Unknown user | `[]` |

### Scenario B. Redis look

Start Python, then write two chats and read Redis:

```text
C:/Users/Owner/.venvs/elfdesk/Scripts/python.exe
```

```python
from elfdesk.sessions import touch_thread, list_threads, threads_key
from elfdesk.config import redis_client

touch_thread("user_selftest", "chat_a")
touch_thread("user_selftest", "chat_b")
print(list_threads("user_selftest"))
print(redis_client.zrevrange(threads_key("user_selftest"), 0, -1))
print(redis_client.type(threads_key("user_selftest")))
print(redis_client.ttl(threads_key("user_selftest")))
redis_client.delete(threads_key("user_selftest"))
```

Observed:

```text
['chat_b', 'chat_a']
['chat_b', 'chat_a']
zset
604800
1
```

| Printed line | Meaning |
| --- | --- |
| `['chat_b', 'chat_a']` | TODO 2b listed newest first |
| `['chat_b', 'chat_a']` | Redis itself holds the same order |
| `zset` | the key is a sorted set |
| `604800` | the key expires in 7 days |
| `1` | the test key was deleted |

### Result

TODO 2 passed Scenario A and Scenario B.

Next: TODO 3, the checkpointer, in `elfdesk/checkpointer.py`.
