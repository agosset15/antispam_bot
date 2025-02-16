import re
from aiogram import Bot, Dispatcher
from aiogram.types import Message

bot = Bot(token="7445826371:AAHa-Fl7GJI2UuPEJ5npDgmK1Y8m9RNBTTs")
dp = Dispatcher(disable_fsm=True)


def validate_credit_card(card_number: str) -> bool:
    """This function validates a credit card number."""
    # 1. Change datatype to list[int]
    card_number = [int(num) for num in card_number]

    # 2. Remove the last digit:
    check_digit = card_number.pop(-1)

    # 3. Reverse the remaining digits:
    card_number.reverse()

    # 4. Double digits at even indices
    card_number = [num * 2 if idx % 2 == 0
                   else num for idx, num in enumerate(card_number)]

    # 5. Subtract 9 at even indices if digit is over 9
    # (or you can add the digits)
    card_number = [num - 9 if idx % 2 == 0 and num > 9
                   else num for idx, num in enumerate(card_number)]

    # 6. Add the checkDigit back to the list:
    card_number.append(check_digit)

    # 7. Sum all digits:
    check_sum = sum(card_number)

    # 8. If checkSum is divisible by 10, it is valid.
    return check_sum % 10 == 0


def is_spam(text: str) -> bool:
    for number in re.sub(r'\D', ' ', text).strip().split():
        if validate_credit_card(number):
            print(len(text))
            if len(text) > 400:
                return True


@dp.message()
async def spam(message: Message):
    if message.text:
        if is_spam(message.text):
            await message.delete()


def main():
    dp.run_polling(bot, allowed_updates=dp.resolve_used_update_types())


if __name__ == '__main__':
    main()
