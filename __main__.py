import re
from aiogram import Bot, Dispatcher
from aiogram.types import Message

bot = Bot(token="7445826371:AAErzJTAK16P0v2UHcf_JP6KBNp0hsRQpek")
dp = Dispatcher(disable_fsm=True)

words = ['доход', 'дохода', 'доходу', 'доходом', 'доходе', 'доходы', 'доходов', 'доходам', 'доходами', 'доходах',
         'прибыль', 'прибыли', 'прибылью', 'прибылей', 'прибылям', 'прибылями', 'прибылях', 'дистанционный',
         'дистанционного', 'дистанционному', 'дистанционным', 'дистанционном', 'дистанционная', 'дистанционной',
         'дистанционную', 'дистанционною', 'дистанционное', 'дистанционные', 'дистанционных', 'дистанционными',
         'дистанционен', 'дистанционна', 'дистанционно', 'дистанционны', 'дистанционнее', 'дистанционней',
         'подистанционнее', 'подистанционней', 'удаленный', 'удаленного', 'удаленному', 'удаленным', 'удаленном',
         'удаленная', 'удаленной', 'удаленную', 'удаленною', 'удаленное', 'удаленные', 'удаленных', 'удаленными',
         'удаленен', 'удаленна', 'удаленно', 'удаленны', 'удаленнее', 'удаленней', 'поудаленнее', 'поудаленней',
         'партнëр', 'партнер', 'партнера', 'партнеру', 'партнером', 'партнере', 'партнеры', 'партнеров', 'партнерам',
         'партнерами', 'партнерах', 'пассивный', 'пассивного', 'пассивному', 'пассивным', 'пассивном', 'пассивная',
         'пассивной', 'пассивную', 'пассивною', 'пассивное', 'пассивные', 'пассивных', 'пассивными', 'пассивен',
         'пассивна', 'пассивно', 'пассивны', 'пассивнее', 'пассивней', 'попассивнее', 'попассивней', 'перспектива',
         'перспективы', 'перспективе', 'перспективу', 'перспективой', 'перспективою', 'перспектив', 'перспективам',
         'перспективами', 'перспективах', 'оплата', 'оплаты', 'оплате', 'оплату', 'оплатой', 'оплатою', 'оплат',
         'оплатам', 'оплатами', 'оплатах', 'сотрудничества', 'сотрудничество', '$', '₽', 'выгодно', 'подробнее',
         'зарабатывать', 'рублей', 'зарабатывать', 'лс', 'заработка', 'работа', 'долларов']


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
        if 13 <= len(number) <= 19 and validate_credit_card(number):
            return True
    if any(x in text for x in words):
        return True
    return False


@dp.message()
async def spam(message: Message):
    if message.text:
        if is_spam(message.text.lower()):
            await message.delete()


def main():
    dp.run_polling(bot, allowed_updates=dp.resolve_used_update_types())


if __name__ == '__main__':
    main()
