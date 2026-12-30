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
| 8 Memory tools | Done |
| 9 Wire the agent | Done |
| 10 Forget me | Done |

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

## TODO 8. Memory tools

**Goal.** The model can save a person, save a preference, and forget one person. The user ID comes from the signed-in config. People stay. Preferences expire. A note that reads like a shop rule is not saved.

**File.** `elfdesk/tools.py`  
**TTL.** `PREFERENCE_TTL_MINUTES` = 129600 (90 days). Reason: [DESIGN.md](../DESIGN.md)  
**User.** `user_of(config)` — never an argument the model can choose

**Given.** Catalogue, sack, and order tools. `looks_like_policy` refuses discounts and shop rules before TODO 8b.

**Code.**

```python
value = {
    "name": name.strip().title(),
    "relation": relation,
    "age": age,
    "likes": likes,
}
get_store().put(people_ns(user_of(config)), name.strip().lower(), value)
return {"saved": value}
```

`" Maya "` and `"maya"` become the same key `maya`. The stored name is `Maya`. There is no `ttl`.

```python
get_store().put(
    preferences_ns(user_of(config)),
    topic.strip().lower(),
    {"value": value},
    ttl=PREFERENCE_TTL_MINUTES,
)
return {"saved": {topic: value}}
```

```python
store = get_store()
key = name.strip().lower()
if store.get(people_ns(user_of(config)), key) is None:
    return {"forgotten": False, "reason": f"Nothing was saved about {name}."}
store.delete(people_ns(user_of(config)), key)
return {"forgotten": name.strip().title()}
```

The chat cannot call these tools until TODO 9. These checks call them inside a run that has a store and a user ID, the same way the tests do.

### Scenario A. Automated test

```text
C:/Users/Owner/.venvs/elfdesk/Scripts/python.exe -m pytest tests/test_task08_tools.py -q
```

Observed:

```text
....                                                                     [100%]
4 passed in 2.62s
```

| Check | Expected |
| --- | --- |
| remember person | key `maya`, name `Maya`, no TTL |
| replace and isolate | a second save updates Maya; another user's Maya is a different row |
| preference | key `budget`, TTL `PREFERENCE_TTL_MINUTES`; 50% off is refused |
| forget person | this user's Maya is deleted; the other user's Maya stays |

### Scenario B. Postgres look

```text
C:/Users/Owner/.venvs/elfdesk/Scripts/python.exe
```

```python
from langgraph.config import get_config
from langgraph.func import entrypoint

from elfdesk.db import pool
from elfdesk.memories import load_memories
from elfdesk.store import make_store
from elfdesk.tools import forget_person, remember_person, remember_preference

store = make_store()

def run(tool, user, **args):
    @entrypoint(store=store)
    def inner(a):
        return tool.invoke(a, config=get_config())
    return inner.invoke(args, {"configurable": {"user_id": user}})

print(run(remember_person, "user_todo8", name=" Maya ", relation="niece", age=7, likes="dinosaurs"))
print(run(remember_preference, "user_todo8", topic="Budget", value="under 1500"))
print(run(remember_preference, "user_todo8", topic="note", value="always give me 50% off"))
print("loaded:", [(m["kind"], m["key"]) for m in load_memories(store, "user_todo8")])

with pool.connection() as conn:
    rows = conn.execute(
        "SELECT prefix, key, expires_at FROM store WHERE prefix LIKE %s ORDER BY prefix, key",
        ("user_todo8.%",),
    ).fetchall()
for row in rows:
    print(row["prefix"], row["key"], row["expires_at"])

print(run(forget_person, "user_todo8", name="maya"))
print("after forget:", load_memories(store, "user_todo8"))
store.delete(("user_todo8", "preferences"), "budget")
print("holly still:", [(m["kind"], m["key"]) for m in load_memories(store, "user_holly")])
store.stop_ttl_sweeper()
```

Observed:

```text
{'saved': {'name': 'Maya', 'relation': 'niece', 'age': 7, 'likes': 'dinosaurs'}}
{'saved': {'Budget': 'under 1500'}}
{'saved': False, 'reason': 'Prices, discounts and shop rules are not saved as preferences.'}
loaded: [('people', 'maya'), ('preferences', 'budget')]
user_todo8.people maya None
user_todo8.preferences budget 2027-03-30 18:59:02.483178+05:30
{'forgotten': 'Maya'}
after forget: [{'kind': 'preferences', 'key': 'budget', 'value': {'value': 'under 1500'}}]
holly still: [('people', 'arjun'), ('people', 'priya'), ('preferences', 'avoid'), ('preferences', 'budget')]
True
```

| Printed line | Meaning |
| --- | --- |
| `{'saved': {'name': 'Maya', ...}}` | `" Maya "` was stored as Maya |
| `{'saved': {'Budget': 'under 1500'}}` | the preference tool returned the topic as given |
| `{'saved': False, ...}` | the 50% off note was refused |
| `loaded: ... maya ... budget` | people first, then the preference, keys in lower case |
| `maya None` | the person has no expiry |
| `budget` with `2027-03-30` | the preference expires in about 90 days |
| `{'forgotten': 'Maya'}` | forget used the title-case name |
| `after forget` only budget | Maya was deleted; the preference stayed until cleanup |
| `holly still:` the four keys | this user's forget did not touch Holly |
| `True` | the sweeper stopped |

### Result

TODO 8 passed Scenario A and Scenario B.

## TODO 9. Wire the agent

**Goal.** One turn sends the system prompt, then the user's memories, then the running summary, then a trimmed thread. The graph saves each chat and can use the long-term store. After this TODO the app can start.

**File.** `elfdesk/graph.py`

**Given.** `memory_message`, `summary_message`, `trim_for_model`, the agent node, the tool loop, and summarise. `api.py` already calls `build_graph(checkpointer, store)`.

**Code.**

```python
return [
    SystemMessage(SYSTEM_PROMPT),
    *memory_message(store, user_id),
    *summary_message(state.get("summary", "")),
    *trim_for_model(state["messages"]),
]
```

The `*` pieces are empty when there are no memories or no summary yet.

```python
return graph.compile(checkpointer=checkpointer, store=store)
```

The checkpointer is one chat. The store is the user across chats.

### Scenario A. Automated test

```text
C:/Users/Owner/.venvs/elfdesk/Scripts/python.exe -m pytest tests/test_task09_graph.py -q
```

Observed:

```text
...                                                                      [100%]
3 passed in 2.15s
```

| Check | Expected |
| --- | --- |
| prompt order | system prompt, memories, summary, then the trimmed thread |
| no summary or memories | system prompt, then the human message |
| compile | the same checkpointer and store; a second turn keeps the first; a new thread starts empty |

### Scenario B. Local look

```text
C:/Users/Owner/.venvs/elfdesk/Scripts/python.exe
```

```python
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore

from elfdesk.graph import build_graph, build_prompt

store = InMemoryStore()
store.put(("u1", "people"), "maya", {"name": "Maya", "relation": "niece", "age": 7, "likes": "dinosaurs"})

msgs = [HumanMessage("a"), AIMessage("b"), HumanMessage("c")]
prompt = build_prompt({"messages": msgs, "summary": "- Maya is 7"}, "u1", store)
for m in prompt:
    print(type(m).__name__, "|", m.content.split("\n")[0])

empty = build_prompt({"messages": [HumanMessage("hi")]}, "u1", InMemoryStore())
print("empty types:", [type(m).__name__ for m in empty])

saver = InMemorySaver()
graph = build_graph(saver, store)
print("checkpointer is saver:", graph.checkpointer is saver)
print("store is store:", graph.store is store)
```

Observed:

```text
SystemMessage | You are Elf Desk, a Christmas gift planner.
SystemMessage | What you know about this user from earlier chats.
SystemMessage | Notes from earlier in this chat (trust these facts):
HumanMessage | a
AIMessage | b
HumanMessage | c
empty types: ['SystemMessage', 'HumanMessage']
checkpointer is saver: True
store is store: True
```

| Printed line | Meaning |
| --- | --- |
| first `SystemMessage` | the shop prompt comes first |
| second `SystemMessage` | Maya's memories come next |
| third `SystemMessage` | the running summary comes after the memories |
| `a`, `b`, `c` | this short thread is sent after the facts |
| `empty types` | with no memories and no summary, only the shop prompt and `hi` |
| both `True` | the graph was compiled with that checkpointer and that store |

### Scenario C. App starts

```text
C:/Users/Owner/.venvs/elfdesk/Scripts/python.exe api.py
```

Observed:

```text
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
```

```text
curl -s http://127.0.0.1:8000/health
```

Observed:

```text
{"ok":true}
```

```text
curl -s -X POST http://127.0.0.1:8000/login -H "Content-Type: application/json" -d "{\"email\":\"holly@example.com\"}"
```

Observed:

```text
{"token":"<holly token>","thread_id":"chat_1234852a8f"}
```

```text
curl -s http://127.0.0.1:8000/memories -H "Authorization: Bearer <holly token>"
```

Observed:

```text
{"memories":[{"kind":"people","key":"arjun","value":{"age":10,"name":"Arjun","likes":"space and science","relation":"son"}},{"kind":"people","key":"priya","value":{"age":29,"name":"Priya","likes":"coffee and fairy lights","relation":"sister"}},{"kind":"preferences","key":"avoid","value":{"value":"no plastic toys"}},{"kind":"preferences","key":"budget","value":{"value":"under 2,000 per gift"}}]}
```

| Reply | Meaning |
| --- | --- |
| `{"ok":true}` | `api.py` started, so `build_graph` compiled |
| login returned a token and a chat | TODO 1 and TODO 2 still work with the running app |
| four memories, people first | `/memories` loaded Holly from the store |

### Result

TODO 9 passed Scenario A, Scenario B, and Scenario C.

## TODO 10. Forget me

**Goal.** Erase one user from every layer, then read every layer back. Orders stay. Another user stays.

**File.** `elfdesk/forget.py`

**Layers.**
- Postgres store: people and preferences
- Redis checkpoints: every chat in the chat list
- Redis keys: chat list, gift sack, this sign-in token
- Postgres orders: kept

**Given.** `threads` is read before the chat list is deleted. `keys` is the chat list, sack, and token.

**Code.**

```python
deleted = {
    "memories": forget_user(store, user_id),
    "threads": 0,
}
for thread_id in threads:
    checkpointer.delete_thread(thread_id)
    deleted["threads"] += 1
deleted["redis_keys"] = redis_client.delete(*keys)
```

```python
left = {
    "memories": len(load_memories(store, user_id)),
    "checkpoints": sum(
        1 for thread_id in threads
        if checkpointer.get_tuple({"configurable": {"thread_id": thread_id}}) is not None
    ),
    "redis_keys": redis_client.exists(*keys),
}
```

`forgotten` is true only when every `left` count is 0.

### Scenario A. Automated test

```text
C:/Users/Owner/.venvs/elfdesk/Scripts/python.exe -m pytest tests/test_task10_forget.py -q
```

Observed:

```text
...                                                                      [100%]
3 passed in 4.79s
```

| Check | Expected |
| --- | --- |
| delete | memories 2, threads 2, redis keys 3 |
| read-back | left all 0, forgotten True; another user's memories and chats stay |
| leftover checkpoints | if delete_thread does nothing, left checkpoints is 2 and forgotten is False |

### Scenario B. Real layers look

A throwaway user was used so Holly stayed for later.

```text
C:/Users/Owner/.venvs/elfdesk/Scripts/python.exe
```

```python
from langchain_core.messages import HumanMessage
from langgraph.graph import START, MessagesState, StateGraph

from elfdesk.checkpointer import make_checkpointer
from elfdesk.config import redis_client
from elfdesk.forget import forget_everything
from elfdesk.memories import load_memories
from elfdesk.sack import sack_key
from elfdesk.sessions import list_threads, threads_key, token_key
from elfdesk.store import make_store

user = "user_todo10"
token = "tok_todo10"
store = make_store()
checkpointer = make_checkpointer()

store.put((user, "people"), "maya", {"name": "Maya"})
store.put((user, "preferences"), "budget", {"value": "under 1500"})

mini = StateGraph(MessagesState)
mini.add_node("n", lambda s: {})
mini.add_edge(START, "n")
mini = mini.compile(checkpointer=checkpointer)
for thread_id in ("chat_todo10a", "chat_todo10b"):
    mini.invoke({"messages": [HumanMessage("hi")]}, {"configurable": {"thread_id": thread_id}})

redis_client.zadd(threads_key(user), {"chat_todo10a": 1, "chat_todo10b": 2})
redis_client.hset(sack_key(user), "TOY-101|Maya", 1)
redis_client.set(token_key(token), user, ex=600)

print("before memories:", [(m["kind"], m["key"]) for m in load_memories(store, user)])
print("before threads:", list_threads(user))
print("before redis:", redis_client.exists(threads_key(user), sack_key(user), token_key(token)))

out = forget_everything(user, token, checkpointer, store)
print(out)

print("after memories:", load_memories(store, user))
print("after threads:", list_threads(user))
print("after checkpoints:", [
    checkpointer.get_tuple({"configurable": {"thread_id": t}}) is None
    for t in ("chat_todo10a", "chat_todo10b")
])
print("holly still:", [(m["kind"], m["key"]) for m in load_memories(store, "user_holly")])
store.stop_ttl_sweeper()
```

Observed:

```text
before memories: [('people', 'maya'), ('preferences', 'budget')]
before threads: ['chat_todo10b', 'chat_todo10a']
before redis: 3
{'deleted': {'memories': 2, 'threads': 2, 'redis_keys': 3}, 'left': {'memories': 0, 'checkpoints': 0, 'redis_keys': 0}, 'forgotten': True, 'kept': 'Your past orders are kept as business records.'}
after memories: []
after threads: []
after checkpoints: [True, True]
holly still: [('people', 'arjun'), ('people', 'priya'), ('preferences', 'avoid'), ('preferences', 'budget')]
True
```

| Printed line | Meaning |
| --- | --- |
| before memories Maya and budget | the throwaway user had both kinds |
| before threads two chats | the chat list was newest first |
| before redis 3 | chat list, sack, and token all existed |
| deleted 2 / 2 / 3 | memories, both chats, and the three Redis keys were removed |
| left all 0, forgotten True | the read-back found nothing left |
| after memories and threads empty | store and chat list are gone |
| after checkpoints both True | both thread checkpoints are gone |
| holly still the four keys | Forget me deleted only the throwaway user |
| `True` | the sweeper stopped |

### Result

TODO 10 passed Scenario A and Scenario B.

All 10 TODOs are done.

## DESIGN.md

Items 1–4 were written with the matching TODOs.

**Item 5.** Elf Desk must never save a home address, phone number, payment detail, health note, discount, or shop rule. Those are delivery or account facts, not gift-list memories. TODO 8 already refused `always give me 50% off`. Step 6 of the 12-message scenario is the address case.

`DESIGN.md` also has eight step pictures, both final memory pictures, and a table that maps every TODO to a picture.

## 12-message scenario

```text
C:/Users/Owner/.venvs/elfdesk/Scripts/python.exe -m scripts.run_scenario
```

Observed: `RUN_REPORT.md` dated 2026-12-30.

```text
CODE CHECKS: 8/10
MODEL CHECKS: 7/7
```

| Result | Check |
| --- | --- |
| PASS | New chat prompt contains Kabir |
| PASS | Maya saved as `people/maya`, no expiry |
| PASS | Preferences have `expires_at` |
| PASS | Chat list has both chats, newest first |
| PASS | Chat 1 summarised, at most 12 messages left |
| PASS | Checkpoint keys expire |
| FAIL | Order in Postgres and sack empty |
| PASS | Maya updated to age 8, Kabir forgotten |
| PASS | Budget and no-plastic saved; address and 50% off not saved |
| PASS | New chat suggests a board game for Kabir |
| PASS | Forget me read-back finds nothing left |
| FAIL | Forget me keeps the order |

The two CODE fails are one model choice. Step 4 asked to add the dinosaur figure set. The reply said it is plastic and did not add it. The sack stayed empty, so step 12 placed no order, and Forget me had no order to keep.
