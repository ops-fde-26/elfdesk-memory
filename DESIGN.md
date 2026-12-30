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
