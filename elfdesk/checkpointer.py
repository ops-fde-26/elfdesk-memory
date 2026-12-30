"""The checkpointer: saves each chat's state in Redis 8 after every graph step.

The checkpointer remembers ONE chat (a thread). The store (store.py) remembers
the user across ALL chats.
"""

from langgraph.checkpoint.redis import RedisSaver

from elfdesk.config import CHECKPOINT_TTL_MINUTES, REDIS_URL


def make_checkpointer() -> RedisSaver:
    """Create the Redis checkpointer, with idle threads expiring by themselves."""
    # TODO 3: create a RedisSaver on REDIS_URL whose checkpoints expire after
    #         CHECKPOINT_TTL_MINUTES, with the clock restarting whenever a thread is read.
    #         Then create its indexes and return it.
    # Hint: the ttl argument is a dict with two keys. The unit is MINUTES.
    # Hint: one method call creates the indexes. It is safe to call on every start.
    # ---- your code: TODO 3 ----
    saver = RedisSaver(
        redis_url=REDIS_URL,
        ttl={"default_ttl": CHECKPOINT_TTL_MINUTES, "refresh_on_read": True},
    )
    saver.setup()
    return saver
    # ---- end of TODO 3 ----
