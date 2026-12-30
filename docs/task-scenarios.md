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
| 3 Checkpointer | Done |
| 4 Trim | Done |
| 5 Summary | Done |
| 6 Store | Done |
| 7 Load and delete memories | Done |
| 8 Memory tools | Next |
| 9–10 | Later |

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

## TODO 3. Checkpointer

**Goal.** Save every step of one chat in Redis 8, keyed by `thread_id`. The same chat continues. A new chat starts empty. Idle chats expire after 7 days, and reading a chat restarts that clock.

**File.** `elfdesk/checkpointer.py`  
**Store.** Redis 8, via `RedisSaver`  
**Key.** checkpoint keys that contain the `thread_id`  
**Expiry.** `CHECKPOINT_TTL_MINUTES` = 10080 (minutes). Reason: [DESIGN.md](../DESIGN.md)

**Given.** `api.py` calls `make_checkpointer()` at startup. Redis 8 is required because the checkpointer needs JSON and Search.

**Code.**

```python
saver = RedisSaver(
    redis_url=REDIS_URL,
    ttl={"default_ttl": CHECKPOINT_TTL_MINUTES, "refresh_on_read": True},
)
saver.setup()
return saver
```

`default_ttl` is minutes, not seconds. `10080` minutes = `604800` seconds, the same 7 days as the TODO 2 chat list. `setup()` creates the indexes and is safe to call on every start.

### Scenario A. Automated test

```text
C:/Users/Owner/.venvs/elfdesk/Scripts/python.exe -m pytest tests/test_task03_checkpointer.py -q
```

Observed:

```text
...                                                                      [100%]
3 passed in 5.30s
```

| Check | Expected |
| --- | --- |
| `make_checkpointer()` | a `RedisSaver` with `default_ttl` 10080 and `refresh_on_read` True |
| Same `thread_id`, two turns | earlier messages are still there |
| Different `thread_id` | starts empty |
| Checkpoint keys | exist, and every key has a TTL |

### Scenario B. Redis look

Start Python, build a tiny graph on the checkpointer, send two turns, then read Redis:

```text
C:/Users/Owner/.venvs/elfdesk/Scripts/python.exe
```

```python
from elfdesk.checkpointer import make_checkpointer
from elfdesk.config import redis_client
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph import START, MessagesState, StateGraph

saver = make_checkpointer()
print(type(saver).__name__)
print(saver.ttl_config)

g = StateGraph(MessagesState)
g.add_node("echo", lambda s: {"messages": [AIMessage("ok")]})
g.add_edge(START, "echo")
graph = g.compile(checkpointer=saver)

thread = "thread_todo3_look"
config = {"configurable": {"thread_id": thread}}
graph.invoke({"messages": [HumanMessage("one")]}, config)
graph.invoke({"messages": [HumanMessage("two")]}, config)
print([m.content for m in graph.get_state(config).values["messages"]])

keys = list(redis_client.scan_iter(match=f"*{thread}*", count=1000))
print(len(keys) > 0)
print(all(redis_client.ttl(k) > 0 for k in keys))
print(max(redis_client.ttl(k) for k in keys))
saver.delete_thread(thread)
```

Observed:

```text
RedisSaver
{'default_ttl': 10080, 'refresh_on_read': True}
['one', 'ok', 'two', 'ok']
True
True
604799
```

| Printed line | Meaning |
| --- | --- |
| `RedisSaver` | TODO 3 returned the Redis checkpointer |
| `default_ttl`: 10080, `refresh_on_read`: True | expiry is 7 days in minutes, and a read restarts the clock |
| `['one', 'ok', 'two', 'ok']` | the second turn still had the first turn |
| `True` | checkpoint keys were written |
| `True` | every key has a TTL |
| `604799` | about 7 days in seconds; one second had already passed |

### Result

TODO 3 passed Scenario A and Scenario B.

## TODO 4. Trim

**Goal.** The checkpointer still saves the whole chat. The model only sees the newest messages that fit `MAX_CONTEXT_TOKENS`. Trimming does not change the saved thread.

**File.** `elfdesk/context.py`  
**Budget.** `MAX_CONTEXT_TOKENS` = 1500. Reason: [DESIGN.md](../DESIGN.md)

**Given.** If one turn is bigger than the whole budget, `trim_for_model` keeps that turn from its question. The agent will call this function in TODO 9.

**Code.**

```python
trimmed = trim_messages(
    messages,
    strategy="last",
    token_counter=count_tokens_approximately,
    max_tokens=MAX_CONTEXT_TOKENS,
    start_on="human",
    end_on=("human", "tool"),
)
```

`strategy="last"` keeps the newest messages. The result starts on a human message and ends on a human or tool message, so a tool result is never left without the request that asked for it.

### Scenario A. Automated test

```text
C:/Users/Owner/.venvs/elfdesk/Scripts/python.exe -m pytest tests/test_task04_trim.py -q
```

Observed:

```text
...                                                                      [100%]
3 passed in 1.97s
```

| Check | Expected |
| --- | --- |
| Long thread | sent tokens ≤ 1500, newest message kept, fewer messages than saved |
| Shape | starts on `human`, ends on `human` or `tool`, original order |
| Short thread | unchanged; the input list is not modified |

### Scenario B. Local look

Start Python, build a long thread, trim it, and compare saved vs sent:

```text
C:/Users/Owner/.venvs/elfdesk/Scripts/python.exe
```

```python
from elfdesk.context import trim_for_model
from elfdesk.config import MAX_CONTEXT_TOKENS
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.messages.utils import count_tokens_approximately

msgs = []
for i in range(20):
    msgs.append(HumanMessage(f"Question {i}: " + "gift ideas please " * 10, id=f"h{i}"))
    msgs.append(AIMessage("", tool_calls=[{"name": "search_gifts", "args": {"query": "toy"}, "id": f"c{i}"}], id=f"a{i}"))
    msgs.append(ToolMessage("[results] " + "TOY-101 Wooden train set 1499 " * 8, tool_call_id=f"c{i}", id=f"t{i}"))
    msgs.append(AIMessage(f"Answer {i}: " + "here are some ideas " * 10, id=f"r{i}"))
msgs.append(HumanMessage("Latest question", id="last"))

before = list(msgs)
out = trim_for_model(msgs)
print(len(msgs), "saved")
print(len(out), "sent")
print(count_tokens_approximately(out), "tokens, budget", MAX_CONTEXT_TOKENS)
print(out[0].type, out[-1].id)
print(msgs == before)
```

Observed:

```text
81 saved
29 sent
1450 tokens, budget 1500
human last
True
```

| Printed line | Meaning |
| --- | --- |
| `81 saved` | the full thread is still 81 messages |
| `29 sent` | the model would see only the newest 29 |
| `1450 tokens, budget 1500` | the sent list fits the budget |
| `human last` | the trimmed list starts on a human message and ends on id `last` |
| `True` | trimming did not change the saved list |

### Result

TODO 4 passed Scenario A and Scenario B.

## TODO 5. Summary

**Goal.** Trim only changes what is sent. Summary also shrinks what is saved. Older messages are folded into notes, then deleted from the thread. The next turn still has those facts in the summary.

**File.** `elfdesk/context.py`  
**When.** After a finished turn, if the thread has more than `SUMMARY_AFTER` = 12 messages. Keep the last `KEEP_LAST` = 6 word for word. Reason: [DESIGN.md](../DESIGN.md)

**Given.** `cut_point` walks back to a human message so a tool call and its result stay together. `as_text` writes the old messages. The model writes the notes. A short thread returns `{}`.

**Code.**

```python
return {"summary": summary, "messages": [RemoveMessage(id=m.id) for m in old]}
```

The update stores the new summary and deletes every message in `old` by id.

### Scenario A. Automated test

```text
C:/Users/Owner/.venvs/elfdesk/Scripts/python.exe -m pytest tests/test_task05_summarise.py -q
```

Observed:

```text
...                                                                      [100%]
3 passed in 2.11s
```

These tests use a fake model. They do not call OpenRouter.

| Check | Expected |
| --- | --- |
| Long thread | returns the summary and `RemoveMessage` for every message before the cut |
| Second run | the new summary replaces the old one |
| Short thread | `{}` |
| Reducer | `add_messages` really deletes the old messages |

### Scenario B. Local look

Start Python, summarise a 20-message thread with a fake model:

```text
C:/Users/Owner/.venvs/elfdesk/Scripts/python.exe
```

```python
from langchain_core.messages import AIMessage, HumanMessage, RemoveMessage
from langgraph.graph.message import add_messages
import elfdesk.context as context

class FakeLLM:
    def invoke(self, messages):
        return AIMessage("- Maya, 7, likes dinosaurs")

context.llm = FakeLLM()

msgs = []
for i in range(10):
    msgs += [HumanMessage(f"q{i}", id=f"h{i}"), AIMessage(f"a{i}", id=f"a{i}")]

print("short:", context.summarise({"messages": msgs[:2]}))
cut = context.cut_point(msgs)
update = context.summarise({"messages": msgs})
print("cut:", cut)
print("summary:", update["summary"])
print("removed:", len(update["messages"]), "all RemoveMessage:", all(isinstance(m, RemoveMessage) for m in update["messages"]))
kept = add_messages(msgs, update["messages"])
print("kept:", len(kept), "ids:", [m.id for m in kept])
```

Observed:

```text
short: {}
cut: 14
summary: - Maya, 7, likes dinosaurs
removed: 14 all RemoveMessage: True
kept: 6 ids: ['h7', 'a7', 'h8', 'a8', 'h9', 'a9']
```

| Printed line | Meaning |
| --- | --- |
| `short: {}` | a short thread is left alone |
| `cut: 14` | the first 14 messages are folded away |
| `summary: - Maya, 7, likes dinosaurs` | the notes from the fake model |
| `removed: 14 all RemoveMessage: True` | those 14 messages are marked for deletion |
| `kept: 6 ids: ['h7', 'a7', 'h8', 'a8', 'h9', 'a9']` | the last 6 messages stay word for word |

### Result

TODO 5 passed Scenario A and Scenario B.

## TODO 6. Postgres store

**Goal.** Remember the user across chats. A new chat starts with empty checkpoints. The store holds people and preferences so the next chat can still know Maya.

**File.** `elfdesk/store.py`  
**Store.** Postgres `PostgresStore` on the shared pool  
**Shape.** namespace + key → JSON, for example `("user_noel", "people")` / `"maya"`

**Given.** `pool` from `db.py`. `api.py` calls `make_store()` at startup.

**Code.**

```python
store = PostgresStore(
    conn=pool,
    ttl={"refresh_on_read": True, "sweep_interval_minutes": 5},
)
store.setup()
store.start_ttl_sweeper()
return store
```

There is no `default_ttl`. A person written without `ttl=` never expires. A preference written with `ttl=` gets an expiry. The sweeper deletes expired rows every 5 minutes.

### Scenario A. Automated test

```text
C:/Users/Owner/.venvs/elfdesk/Scripts/python.exe -m pytest tests/test_task06_store.py -q
```

Observed:

```text
...                                                                      [100%]
3 passed in 3.55s
```

| Check | Expected |
| --- | --- |
| `make_store()` | a `PostgresStore` with `refresh_on_read` True, sweep every 5 minutes, no default TTL |
| `setup()` and sweeper | the `store` table exists; the sweeper thread is alive |
| put / get | a person without `ttl` has `expires_at` empty; a preference with `ttl=` has `expires_at` set |

### Scenario B. Postgres look

```text
C:/Users/Owner/.venvs/elfdesk/Scripts/python.exe
```

```python
from elfdesk.store import make_store
from elfdesk.db import pool

store = make_store()
print(type(store).__name__)
print(store.ttl_config)

store.put(("user_todo6", "people"), "maya", {"name": "Maya"})
store.put(("user_todo6", "preferences"), "budget", {"value": "under 1500"}, ttl=60)
print(store.get(("user_todo6", "people"), "maya").value)
print(store.get(("user_todo6", "preferences"), "budget").value)

with pool.connection() as conn:
    rows = conn.execute(
        "SELECT key, expires_at FROM store WHERE prefix LIKE %s ORDER BY key",
        ("user_todo6.%",),
    ).fetchall()
for row in rows:
    print(row["key"], row["expires_at"])

store.delete(("user_todo6", "people"), "maya")
store.delete(("user_todo6", "preferences"), "budget")
store.stop_ttl_sweeper()
```

Observed:

```text
PostgresStore
{'refresh_on_read': True, 'sweep_interval_minutes': 5}
{'name': 'Maya'}
{'value': 'under 1500'}
budget 2026-12-30 19:53:02.234591+05:30
maya None
True
```

| Printed line | Meaning |
| --- | --- |
| `PostgresStore` | TODO 6 returned the Postgres store |
| `refresh_on_read` True, sweep 5 | reads restart the clock; expired rows are swept every 5 minutes |
| `{'name': 'Maya'}` | the person was saved and read back |
| `{'value': 'under 1500'}` | the preference was saved and read back |
| `budget` with a timestamp | the preference has an expiry |
| `maya None` | the person has no expiry |
| `True` | the sweeper stopped |

### Scenario C. Seed Holly

```text
C:/Users/Owner/.venvs/elfdesk/Scripts/python.exe -m scripts.seed_memories
```

Observed:

```text
user_holly: 4 memories saved
```

### Result

TODO 6 passed Scenario A, Scenario B, and Scenario C.

## TODO 7. Load and delete memories

**Goal.** Read one user's memories for the prompt, and delete all of them for Forget me. People come first, sorted by key. A person must not disappear behind many newer preferences.

**File.** `elfdesk/memories.py`  
**Limit.** `MEMORY_LIMIT` = 20 per namespace  
**Namespaces.** `(user_id, "people")` and `(user_id, "preferences")`

**Given.** `people_ns`, `preferences_ns`, and `memory_text`. The prompt lines are built from `{"kind", "key", "value"}` dicts.

**Code.**

```python
people = store.search(people_ns(user_id), limit=MEMORY_LIMIT)
preferences = store.search(preferences_ns(user_id), limit=MEMORY_LIMIT)
people.sort(key=lambda item: item.key)
return [{"kind": item.namespace[1], "key": item.key, "value": item.value} for item in people + preferences]
```

The two namespaces are searched separately. One search over `(user_id,)` with a limit can drop a person if there are many preferences.

```python
deleted = 0
for ns in (people_ns(user_id), preferences_ns(user_id)):
    while items := store.search(ns, limit=100):
        for item in items:
            store.delete(item.namespace, item.key)
            deleted += 1
return deleted
```

`search()` returns at most `limit` items, so each namespace is searched again until it is empty. Only this user's two namespaces are deleted.

### Scenario A. Automated test

```text
C:/Users/Owner/.venvs/elfdesk/Scripts/python.exe -m pytest tests/test_task07_memories.py -q
```

Observed:

```text
....                                                                     [100%]
4 passed in 1.58s
```

| Check | Expected |
| --- | --- |
| people first, sorted | Maya then Zara, then the preference |
| many preferences | both people still appear; preferences stay at `MEMORY_LIMIT` |
| isolation | another user's person is the only row for that user; unknown user is `[]` |
| forget | 133 items deleted across more than one search page; the other user is untouched |

### Scenario B. Postgres look

```text
C:/Users/Owner/.venvs/elfdesk/Scripts/python.exe
```

```python
from elfdesk.store import make_store
from elfdesk.memories import load_memories, memory_text, forget_user

store = make_store()
holly = load_memories(store, "user_holly")
print([(m["kind"], m["key"]) for m in holly])
print(memory_text(holly))
print("nobody:", load_memories(store, "user_nobody"))

# Use a throwaway user so Holly stays for later demos.
store.put(("user_todo7", "people"), "maya", {"name": "Maya"})
store.put(("user_todo7", "preferences"), "budget", {"value": "under 1500"})
print("before forget:", [(m["kind"], m["key"]) for m in load_memories(store, "user_todo7")])
print("deleted:", forget_user(store, "user_todo7"))
print("after forget:", load_memories(store, "user_todo7"))
print("holly still:", [(m["kind"], m["key"]) for m in load_memories(store, "user_holly")])
store.stop_ttl_sweeper()
```

Observed:

```text
[('people', 'arjun'), ('people', 'priya'), ('preferences', 'avoid'), ('preferences', 'budget')]
- Person on the gift list: Arjun (relation: son, age: 10, likes: space and science)
- Person on the gift list: Priya (relation: sister, age: 29, likes: coffee and fairy lights)
- Preference (avoid): no plastic toys
- Preference (budget): under 2,000 per gift
nobody: []
before forget: [('people', 'maya'), ('preferences', 'budget')]
deleted: 2
after forget: []
holly still: [('people', 'arjun'), ('people', 'priya'), ('preferences', 'avoid'), ('preferences', 'budget')]
True
```

| Printed line | Meaning |
| --- | --- |
| people `arjun`, `priya` then preferences | Holly's people come first and are sorted by key |
| the four prompt lines | `memory_text` wrote people and preferences |
| `nobody: []` | an unknown user has no memories |
| `before forget` Maya and budget | the throwaway user loaded both kinds |
| `deleted: 2` | Forget me counted both rows |
| `after forget: []` | that user has no memories left |
| `holly still:` the same four keys | Forget me deleted only the throwaway user |
| `True` | the sweeper stopped |

### Result

TODO 7 passed Scenario A and Scenario B.

Next: TODO 8, memory tools, in `elfdesk/tools.py`.
