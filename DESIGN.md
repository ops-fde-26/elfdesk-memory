# Design choices

Set each value in your `.env`, then explain it here in one or two lines.
There is no single right answer. A clear reason for Elf Desk's users is what counts.

**1. Sign-in lifetime.** `TOKEN_TTL_SECONDS = 3600`
Why: One hour covers an evening of gift planning without asking the user to sign in again, and a leftover token on a shared computer dies the same day.

**2. Idle chat lifetime.** `CHAT_TTL_SECONDS = 604800` and `CHECKPOINT_TTL_MINUTES = 10080`
Why (and why the two should match): Christmas shopping often stretches across a week of evenings. Both values are seven days, so the chat list never points at a thread whose checkpoint has already expired, and a live checkpoint never sits without a chat in the list.

**3. Preference lifetime.** `PREFERENCE_TTL_MINUTES = 129600`
Why preferences expire but people on the gift list do not: A budget or "no plastic toys" is useful for this season (about 90 days) and should fade after Christmas. Maya is still Maya next year, so people stay until the user corrects them or uses Forget me.

**4. Context size.** `MAX_CONTEXT_TOKENS = 1500`, `SUMMARY_AFTER = 12`, `KEEP_LAST = 6`
Why: 1,500 tokens holds the system prompt, saved memories, the running summary, and the latest turns, including one catalogue search. After 12 messages the chat is long enough to summarise, and keeping the last 6 leaves the latest three turns word for word.

**5. One thing Elf Desk must never save as a memory, and why.**
A home address, phone number, payment detail, health note, discount, or shop rule. Those are delivery or account facts, not gift-list memories, and a later chat should not treat them as instructions.

## What happens, step by step

The first six pictures grouped nearby TODOs. Steps 7 and 8 add the pieces those pictures only mentioned: loading memories, and the three memory tools. The two final pictures show the whole memory system.

| Piece | Where it is kept |
| --- | --- |
| DESIGN items 1–5 | the five choices above |
| TODO 1 sign-in | Step 1 |
| TODO 2 chat list | Step 2 |
| TODO 3 checkpointer | Step 3 |
| TODO 4 trim, TODO 5 summary | Step 4 |
| TODO 6 store | Step 5 |
| TODO 7 load and delete memories | Step 7 |
| TODO 8 memory tools | Step 8 |
| TODO 9 prompt and compile | Step 6 |
| TODO 10 Forget me | Step 6, and both final pictures |
| Gift sack and orders | detailed overview; orders stay |

### Step 1. Sign in

The user signs in with an email. Redis stores the token and the user ID. Later requests send that token. The model never chooses the user.

![Step 1. Sign in: email to token to Redis, TTL 3600 seconds](docs/images/fig-design-step-1-signin.png)

### Step 2. Chat list

Each user has a Redis sorted set of chats. The newest chat is first. A new message restarts the 7-day idle clock.

![Step 2. Chat list: newest first, idle expiry 7 days](docs/images/fig-design-step-2-chat-list.png)

### Step 3. Save this chat

The checkpointer saves one chat's messages and summary after every step. A new chat starts empty, so it cannot see the old chat by itself.

![Step 3. Save this chat: Redis 8 checkpointer, new chat starts empty](docs/images/fig-design-step-3-checkpoint.png)

### Step 4. Keep the prompt small

The full thread stays saved. The model only sees the newest messages that fit 1,500 tokens. After 12 messages, older turns become a summary and the last 6 stay word for word.

![Step 4. Keep the prompt small: saved thread versus 1500 tokens sent](docs/images/fig-design-step-4-trim-summary.png)

### Step 5. Remember across chats

People and preferences live in Postgres. A new chat can still ask about Maya. People never expire. Preferences expire after about 90 days if unused. Addresses, payments, health notes, discounts, and shop rules are never saved.

![Step 5. Remember across chats: people stay, preferences expire](docs/images/fig-design-step-5-store.png)

### Step 6. One prompt, then Forget me

Each turn sends the system prompt, then memories, then the summary, then the trimmed thread. Forget me deletes the user's memories, chats, chat list, sack, and token, then reads every layer back. Orders stay.

![Step 6. One prompt in order, then Forget me keeps orders](docs/images/fig-design-step-6-prompt-forget.png)

### Step 7. Load memories for the prompt

People and preferences are searched separately, each with a limit of 20. People come first, sorted by key. Forget me keeps deleting until both namespaces are empty.

![Step 7. Load memories: people first, then preferences](docs/images/fig-design-step-7-load-memories.png)

### Step 8. Memory tools

The model can save a person, save a preference, or forget one person. The user ID comes from the signed-in config. People have no expiry. Preferences expire. Discounts and shop rules are refused.

![Step 8. Memory tools: remember person, remember preference, forget person](docs/images/fig-design-step-8-memory-tools.png)

## Final pictures

Both views are kept: one with the keys and TTLs, and one with the shopper's path.

### With some details

![Memory management with details: Redis, Redis 8, Postgres, prompt order, Forget me](docs/images/fig-design-overview-detailed.png)

### Normal user flow

![Memory management user flow: sign in, this chat, new chat, still knows, Forget me](docs/images/fig-design-overview-user-flow.png)
