# Elf Desk notes

[Assignment README](../README.md) · [GUIDE.md](../GUIDE.md)

Read these in order.

| File | What it is |
| --- | --- |
| [01-baseline.md](01-baseline.md) | Setup check before TODO 1 |
| [task-scenarios.md](task-scenarios.md) | One section per TODO: goal, code, and the checks we ran |
| [../DESIGN.md](../DESIGN.md) | TTL and context choices, with step-by-step pictures |
| [../GUIDE.md](../GUIDE.md) | The assignment's own short guide |
| [../TEST_SCENARIO.md](../TEST_SCENARIO.md) | The 12 messages, after every TODO is done |

## Progress

| TODO | Status | Checks |
| --- | --- | --- |
| 1 Sign-in tokens | Done | `pytest tests/test_task01_tokens.py` 4 passed; Redis look `user_noel`, TTL 3600 |
| 2 Chat list | Done | `pytest tests/test_task02_chat_list.py` 4 passed; Redis look `['chat_b', 'chat_a']`, `zset`, TTL 604800 |
| 3 Checkpointer | Done | `pytest tests/test_task03_checkpointer.py` 3 passed; Redis look `RedisSaver`, TTL 10080 minutes, messages kept |
| 4 Trim | Done | `pytest tests/test_task04_trim.py` 3 passed; local look 81 saved, 29 sent, 1450 tokens |
| 5 Summary | Done | `pytest tests/test_task05_summarise.py` 3 passed; local look cut 14, kept 6 |
| 6 Store | Done | `pytest tests/test_task06_store.py` 3 passed; Postgres look Maya `expires_at` None, budget expires; Holly 4 memories |
| 7 Load and delete memories | Done | `pytest tests/test_task07_memories.py` 4 passed; Postgres look Holly people first, throwaway user deleted 2, Holly still there |
| 8 Memory tools | Done | `pytest tests/test_task08_tools.py` 4 passed; Postgres look Maya `expires_at` None, budget expires 2027-03-30, 50% off refused, Maya forgotten |
| 9 Wire the agent | Done | `pytest tests/test_task09_graph.py` 3 passed; local look prompt order; `/health` ok; Holly login; `/memories` 4 items |
| 10 Forget me | Done | `pytest tests/test_task10_forget.py` 3 passed; real look deleted 2/2/3, left all 0, Holly still 4 memories |

`DESIGN.md` is filled, including item 5: never save an address, phone number, payment detail, health note, discount, or shop rule. It also has step pictures, both final memory pictures, and a table of where each TODO is kept.

`RUN_REPORT.md` is from `python -m scripts.run_scenario` on 2026-12-30: CODE 8/10, MODEL 7/7. The two CODE fails are the missing order, because step 4 did not add the dinosaur figure set.
