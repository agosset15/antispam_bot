"""Anti-spam: the rules, newcomer trust, strikes and the ban, /spam, the decisions API."""
import unittest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import aiohttp
from aiogram import Dispatcher
from aiogram.types import Message, Update
from aiohttp import web
from aiohttp.test_utils import TestServer

import antispam
import storage

CHAT = -100500
ADMIN = 1
NEWBIE = 42


def msg(text=None, *, user=NEWBIE, mid=10, **extra) -> Message:
    data = {"message_id": mid, "date": datetime.now(timezone.utc),
            "chat": {"id": CHAT, "type": "supergroup", "title": "Chat"},
            "from": {"id": user, "is_bot": False, "first_name": "U"}, **extra}
    if text is not None:
        data["text"] = text
    return Message.model_validate(data)


def url_entities(text, url):
    return [{"type": "url", "offset": text.index(url), "length": len(url)}]


class RulesTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(antispam, "_stop_words", ("vpnbot", "пиши мне")))
        self.enterContext(patch.object(antispam, "_allowed_domains", ("example.org",)))

    def rule(self, m):
        hit = antispam.check_rules(m)
        return hit and hit.rule

    def test_clean_messages_pass(self):
        for text in ("Привет всем", "кто знает, как настроить роутер?", "спасибо!", "👍 спасибо"):
            self.assertIsNone(self.rule(msg(text)), text)

    def test_spam_rules(self):
        self.assertEqual(self.rule(msg("лучший @super_VPNbot тут")), "stop_word")
        self.assertEqual(self.rule(msg("Пиши мне, расскажу")), "stop_word")
        self.assertEqual(self.rule(msg("加我微信")), "chinese")
        self.assertEqual(self.rule(msg("зараㅤботок")), "invisible_spacing")
        self.assertEqual(self.rule(msg("на пробу")), "drug_bait")
        self.assertEqual(self.rule(msg("1,5 гр 🔥")), "drug_bait")
        hit = antispam.check_rules(msg("🔥"))
        self.assertEqual((hit.rule, hit.strike), ("single_emoji", False))
        self.assertEqual(self.rule(msg("🇷🇺")), "single_emoji")

    def test_original_rules_only_delete(self):
        hit = antispam.check_rules(msg("пассивный доход от 100$"))
        self.assertEqual((hit.rule, hit.strike), ("keyword", False))
        hit = antispam.check_rules(msg("кидай на 4111111111111111"))
        self.assertEqual((hit.rule, hit.strike), ("card_number", False))
        self.assertIsNone(self.rule(msg("номер заказа 1234567890123")))  # not a Luhn number

    def test_links(self):
        t = "заходи https://t.me/+abcdef"
        self.assertEqual(self.rule(msg(t, entities=url_entities(t, "https://t.me/+abcdef"))), "link")
        t = "вот https://docs.example.org/x"
        self.assertIsNone(self.rule(msg(t, entities=url_entities(t, "https://docs.example.org/x"))))
        hidden = [{"type": "text_link", "offset": 0, "length": 3, "url": "https://scam.example"}]
        self.assertEqual(self.rule(msg("жми тут", entities=hidden)), "link")

    def test_forwards(self):
        date = int(datetime.now(timezone.utc).timestamp())
        channel = {"type": "channel", "date": date, "message_id": 5,
                   "chat": {"id": -1009, "type": "channel", "title": "Ads"}}
        self.assertEqual(self.rule(msg("акция", forward_origin=channel)), "forward")
        person = {"type": "user", "date": date,
                  "sender_user": {"id": 777, "is_bot": False, "first_name": "Friend"}}
        self.assertIsNone(self.rule(msg("смотри что пишет", forward_origin=person)))

    def test_custom_emoji_and_cross_chat_reply(self):
        ce = [{"type": "custom_emoji", "offset": 0, "length": 2, "custom_emoji_id": "1"}]
        self.assertEqual(self.rule(msg("🙂", entities=ce)), "custom_emoji")
        ext = {"origin": {"type": "hidden_user", "date": 0, "sender_user_name": "x"}}
        self.assertEqual(self.rule(msg("смотри", external_reply=ext)), "cross_chat_reply")


class StoredTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        storage.connect(":memory:")
        self.addCleanup(storage.close)
        self.bot = AsyncMock()
        self.classify = AsyncMock(return_value=0.05)
        for p in (patch.object(antispam, "_trust_after", 3),
                  patch.object(antispam, "_ban_after", 2),
                  patch.object(antispam, "_use_model", True),
                  patch.object(antispam, "_stop_words", ("vpnbot",)),
                  patch.object(antispam, "_log_chat", 999),
                  patch.object(antispam, "_ask", self.classify),
                  patch.object(storage, "is_admin",
                               AsyncMock(side_effect=lambda bot, chat, uid: uid == ADMIN))):
            self.enterContext(p)


class JudgeTest(StoredTest):
    async def test_clean_messages_earn_trust(self):
        for i in range(3):
            self.assertFalse(await antispam.judge(self.bot, msg("вопрос", mid=i), edited=False))
        self.assertEqual(self.classify.await_count, 3)
        # Trusted now: neither the rules nor the model look again.
        self.assertFalse(await antispam.judge(self.bot, msg("加我微信"), edited=False))
        self.assertEqual(self.classify.await_count, 3)
        self.bot.delete_message.assert_not_awaited()

    async def test_edits_do_not_earn_trust(self):
        for i in range(5):
            await antispam.judge(self.bot, msg("вопрос", mid=i), edited=True)
        self.assertTrue(await antispam.judge(self.bot, msg("vpnbot"), edited=True))

    async def test_admins_and_bots_are_never_checked(self):
        self.assertFalse(await antispam.judge(self.bot, msg("vpnbot", user=ADMIN), edited=False))
        bot_msg = Message.model_validate({**msg("vpnbot").model_dump(exclude_none=True),
                                          "from": {"id": 5, "is_bot": True, "first_name": "B"}})
        self.assertFalse(await antispam.judge(self.bot, bot_msg, edited=False))
        self.bot.delete_message.assert_not_awaited()

    async def test_strikes_then_ban_with_wipe(self):
        self.assertTrue(await antispam.judge(self.bot, msg("vpnbot", mid=1), edited=False))
        self.bot.delete_message.assert_awaited_with(CHAT, 1)
        self.bot.ban_chat_member.assert_not_awaited()
        self.assertTrue(await antispam.judge(self.bot, msg("加我微信", mid=2), edited=False))
        self.bot.ban_chat_member.assert_awaited_once_with(CHAT, NEWBIE, revoke_messages=True)
        self.assertEqual(self.bot.send_message.await_args_list[-1].args[0], 999)
        self.assertEqual(storage.get(CHAT, NEWBIE, storage.STRIKES), 0)  # forgotten after the ban

    async def test_weak_hits_delete_without_strike(self):
        for i, text in enumerate(("🔥", "работаем", "пассивный доход")):
            self.assertTrue(await antispam.judge(self.bot, msg(text, mid=i), edited=False))
        self.bot.ban_chat_member.assert_not_awaited()

    async def test_model_verdict_and_fail_open(self):
        self.classify.return_value = {"probability": 0.97}
        self.assertTrue(await antispam.judge(self.bot, msg("Ищу людей в команду, от 500 в день"),
                                             edited=False))
        self.classify.return_value = 0.79  # under the 0.8 threshold
        self.assertFalse(await antispam.judge(self.bot, msg("кто был на встрече?", mid=11),
                                              edited=False))
        self.classify.return_value = "yes"  # a shape we cannot read: let it through
        self.assertFalse(await antispam.judge(self.bot, msg("кто был на встрече?", mid=12),
                                              edited=False))
        self.classify.side_effect = aiohttp.ClientConnectionError("down")
        self.assertFalse(await antispam.judge(self.bot, msg("всем привет", mid=13),
                                              edited=False))

    async def test_spam_command_bans_replied_author(self):
        target = msg("купи у меня", mid=7).model_dump(exclude_none=True)
        cmd = msg("/spam", user=ADMIN, mid=8, reply_to_message=target)
        await antispam.on_spam_command(cmd, self.bot)
        deleted = [c.args for c in self.bot.delete_message.await_args_list]
        self.assertEqual(deleted, [(CHAT, 8), (CHAT, 7)])
        self.bot.ban_chat_member.assert_awaited_once_with(CHAT, NEWBIE, revoke_messages=True)

    async def test_spam_command_ignores_non_admins(self):
        target = msg("x", user=ADMIN, mid=7).model_dump(exclude_none=True)
        await antispam.on_spam_command(msg("/spam", mid=8, reply_to_message=target), self.bot)
        self.bot.delete_message.assert_not_awaited()
        self.bot.ban_chat_member.assert_not_awaited()


class DispatcherTest(StoredTest):
    async def test_spam_is_stopped_for_any_message_kind(self):
        dp = Dispatcher(disable_fsm=True)
        antispam.install(dp)
        seen = []
        dp.message.register(lambda m: seen.append(m.message_id))
        base = {"date": datetime.now(timezone.utc), "chat": {"id": CHAT, "type": "supergroup"},
                "from": {"id": NEWBIE, "is_bot": False, "first_name": "U"}}
        photo = {**base, "message_id": 5, "caption": "加我微信",
                 "photo": [{"file_id": "f", "file_unique_id": "u", "width": 1, "height": 1}]}
        await dp.feed_update(self.bot, Update(update_id=1, message=photo))
        await dp.feed_update(self.bot, Update(update_id=2, message={**base, "message_id": 6,
                                                                    "text": "всем привет"}))
        self.bot.delete_message.assert_awaited_once_with(CHAT, 5)
        self.assertEqual(seen, [6])


class ProbabilityTest(unittest.TestCase):
    def test_shapes(self):
        p = antispam.spam_probability
        self.assertEqual(p(0.9), 0.9)
        self.assertEqual(p(1), 1.0)
        self.assertEqual(p({"type": "noul", "noul": 0.06918589436161192}), 0.06918589436161192)
        self.assertEqual(p({"probability": 0.3, "confidence": 0.9}), 0.3)
        self.assertEqual(p({"yes": 0.6}), 0.6)
        for bad in (None, True, "spam", 1.5, -0.1, {"answer": "yes"}, [0.9]):
            self.assertIsNone(p(bad), bad)


class DecisionsApiTest(unittest.IsolatedAsyncioTestCase):
    async def serve(self, handler):
        app = web.Application()
        app.router.add_post("/v1/decisions", handler)
        server = TestServer(app)
        await server.start_server()
        self.addAsyncCleanup(server.close)
        for p in (patch.object(antispam, "_api_url", str(server.make_url("/v1/decisions"))),
                  patch.object(antispam, "_api_key", "s3cret"),
                  patch.object(antispam, "_use_model", True),
                  patch.object(antispam, "_http", None)):
            self.enterContext(p)
        # Cleanups run last-in first-out: close the session before the patches lift.
        self.addAsyncCleanup(antispam.close)

    async def test_request_and_answer(self):
        seen = {}

        async def decisions(request):
            seen["auth"] = request.headers.get("Authorization")
            seen["body"] = await request.json()
            return web.json_response({"answers": {"spam": {"type": "noul", "noul": 0.91}}})

        await self.serve(decisions)
        self.assertTrue(await antispam._model_says_spam("Заработок 500$ в день"))
        self.assertEqual(seen["auth"], "Bearer s3cret")
        body = seen["body"]
        self.assertEqual(body["model"], "gemini-decision-1")
        self.assertIn("Заработок 500$ в день", body["state"])
        self.assertEqual(body["questions"]["spam"]["type"], "noul")

    async def test_http_error_fails_open_without_leaking_the_key(self):
        async def broken(request):
            return web.Response(status=500)

        await self.serve(broken)
        with self.assertLogs(antispam.log, "WARNING") as logs:
            self.assertFalse(await antispam._model_says_spam("Заработок 500$ в день"))
        self.assertNotIn("s3cret", "\n".join(logs.output))


class StorageTest(unittest.TestCase):
    def test_counters_expire_and_forget(self):
        storage.connect(":memory:")
        self.addCleanup(storage.close)
        self.assertEqual(storage.incr(1, 2, storage.CLEAN, 60), 1)
        self.assertEqual(storage.incr(1, 2, storage.CLEAN, 60), 2)
        self.assertEqual(storage.incr(1, 2, storage.STRIKES, -1), 1)  # already expired
        self.assertEqual(storage.get(1, 2, storage.STRIKES), 0)
        storage.forget(1, 2)
        self.assertEqual(storage.get(1, 2, storage.CLEAN), 0)


if __name__ == "__main__":
    unittest.main()
