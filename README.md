# antispam_bot

A Telegram bot that deletes spam in groups. The spam filtering is ported from
[Priler/samurai](https://github.com/Priler/samurai) (none of its other features).

Make the bot an admin of the group with the **Delete messages** and **Ban users** rights,
copy `.env.example` to `.env`, fill in `BOT_TOKEN`, and run `uv run __main__.py` (uv installs Python 3.14 and the dependencies on first run).

## How it decides

- **Only newcomers are checked.** Each clean message counts; after `ANTISPAM_TRUST_AFTER` (10)
  a member is trusted and never checked again. Admins, bots and posts on behalf of channels
  are never checked. Edited messages are checked too, but don't earn trust.
- **Rules first:** known spam bots and `ANTISPAM_STOP_WORDS`, Chinese script, invisible Hangul
  filler between words, drug-shop bait («проба», «1 г»), links outside `ANTISPAM_ALLOWED_DOMAINS`,
  forwards from channels and groups, replies to messages in other chats, custom emoji.
- **Delete only, no strike:** the original word list, card numbers (Luhn), a lone emoji.
- **Then the model:** a newcomer's text the rules let through goes to the DSLab decisions API
  (`POST /v1/decisions`, a `noul` question). A «yes» probability of `ANTISPAM_SPAM_THRESHOLD`
  (0.8) or more is spam. Without `DSLAB_API_KEY`, or if the API is down or answers in an
  unexpected shape, the message passes.
- **A hit** deletes the message. Strikes count up; `ANTISPAM_BAN_AFTER` (2) of them ban the member
  with **all their messages wiped from the chat**. Deletions are reported to `ANTISPAM_LOG_CHAT_ID`.
- **`/spam`** as a reply, admins only: deletes that message and the command, bans the author and
  wipes their messages.

Trust and strike counters live in SQLite at `ANTISPAM_DB` (`data/antispam.sqlite3`); in Docker
mount a volume at `/app/data` so a restart keeps them.

## Tests

    python -m unittest discover -s tests -t .
