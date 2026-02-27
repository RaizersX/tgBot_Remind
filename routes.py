from aiogram import Router, F, Bot
from aiogram.filters import Command
from aiogram.types import (
    Message,
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardRemove
)
from aiogram.fsm.context import FSMContext
from remind import Remind
from datetime import date, time, datetime
import asyncio
import aiosqlite

router = Router()
remines = set()

DB_NAME = 'reminesDb.sql'

async def notifier(bot: Bot):
    while True:
        date_now = datetime.now()
        if remines:
            for user_id, date, time, sms in list(remines):
                if datetime(date.year, date.month, date.day, time.hour, time.minute) < date_now:
                    try:
                        await bot.send_message(user_id, f"❗️❗️❗️{sms if sms is not None else 'Напоминание'}❗️❗️❗️")
                        remines.discard((user_id, date, time, sms))
                    except Exception:
                        pass
        await asyncio.sleep(30)

async def init_db():
    async with aiosqlite.connect('tg_botRemined/'+ DB_NAME) as db:
        await db.execute(""" 
            CREATE TABLE IF NOT EXISTS remines (
                         id INTEGER PRIMARY KEY AUTOINCREMENT,
                         user_id INTEGER,
                         date TEXT,
                         time TEXT,
                         sms TEXT
                         )
                        """)
        await db.commit()

async def add_remines(user_id, date, time, sms):
    time_str = time.strftime('%H:%M')
    date_str = date.strftime('%d.%m.%Y')
    async with aiosqlite.connect('tg_botRemined/'+DB_NAME) as db:
        await db.execute("INSERT INTO remines (user_id, date, time, sms) VALUES(?, ?, ?, ?)", (user_id, date_str, time_str, sms))
        await db.commit()

async def get_users():
    async with aiosqlite.connect('tg_botRemined/'+DB_NAME) as db:
        cursor = await db.execute("SELECT user_id, date, time, sms from remines")
        result = await cursor.fetchall()
        return result

def replyKeyboard():
    btn1 = KeyboardButton(text = 'Напомнить')
    btn2 = KeyboardButton(text = 'Напоминания')
    btn3 = KeyboardButton(text = 'Помощь')
    markup = ReplyKeyboardMarkup(keyboard=[
            [btn1, btn2],
            [btn3]
        ], resize_keyboard=True
    )
    return markup

@router.startup()
async def on_startup():
    await init_db()
    db_remines = await get_users()
    for user_id, date_db, time_db, sms in list(db_remines):
        timeArr = time_db.split(':')
        hour = int(timeArr[0])
        min  = int(timeArr[1])
        time_user = time(hour, min)
        dateArr = date_db.split('.')
        year = int(dateArr[2])
        month = int(dateArr[1])
        day = int(dateArr[0])
        date_user = date(year, month, day)
        remines.add((user_id, date_user, time_user, sms))

@router.message(Command('start'))
@router.message(F.text.lower() == 'старт')
async def start(message: Message):
    await message.answer("""На связи босс\nЯ - бот, который будет напоминать тебе о важных вещах
    \nСкажешь что и когда тебе напомнить - я это сделаю\nЕсли ты впервые зашел ко мне, напиши /help или 'Помощь' чтобы не возникли трудности""",
                        reply_markup=replyKeyboard())

@router.message(Command('help'))
@router.message(F.text.lower() == 'помощь')
async def help(message: Message):
    await message.answer('Список команд:\n'
                         'Напишите "Напомнить" или выполните команду /remind для запуска напоминания\n'
                         'Напишите "Напоминания" или выполните команду /remines для просмотра списка ваших напоминаний')

@router.message(Command('remines'))
@router.message(F.text.lower() == 'напоминания')
async def remines_cmd(message: Message):
    if not remines:
        await message.answer('Список пуст')
        return
    btn1 = KeyboardButton(text = 'Удалить все напоминания')
    btn2 = KeyboardButton(text = 'Назад')
    markup = ReplyKeyboardMarkup(keyboard=[
            [btn1, btn2]
        ], resize_keyboard=True
    )
    text = 'Ваши напоминания:\n'
    i = 1
    for user_id, date, time, sms in remines:
        if user_id == message.from_user.id:
            text += f'{i}. Дата и время: {date} {time}\n💌: {sms if sms is not None else "-"}\n'
            i += 1
    await message.answer(text, reply_markup=markup)

@router.message(Command('allDelRemind'))
@router.message(F.text.lower() == 'удалить все напоминания')
async def delAllRemind(message: Message, state: FSMContext):
    if not remines:
        await message.reply('Список и так пуст')
        return
    await message.reply('Запускаю процесс...')
    data = state.get_data()
    for user_id, date, time, sms in list(remines):
        if user_id == message.from_user.id:
            remines.discard((user_id, date, time, sms))
    await message.answer('Готово босс, всегда к вашим услугам!', reply_markup=replyKeyboard())

@router.message(Command('back'))
@router.message(F.text.lower() == 'назад')
async def back(message: Message, state: FSMContext):
    await message.reply('Вас понял', reply_markup=replyKeyboard())

@router.message(Command('remind'))
@router.message(F.text.lower() == 'напомнить')
async def remind(message: Message, state: FSMContext):
    markup = ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text = 'Отмена')]], resize_keyboard=True)
    await message.answer('Итак, введите число в формате день.месяц.год, когда вас необходимо оповестить:',reply_markup=markup )
    await state.set_state(Remind.date)

@router.message(Command('cancel'))
@router.message(F.text.lower() == 'отмена')
async def cancel_form(message: Message, state: FSMContext):
    await state.clear()
    await message.answer('❌ Напоминание удалено', reply_markup=replyKeyboard())

@router.message(Remind.date, F.text)
async def process_data(message: Message, state: FSMContext):
    try:
        values = message.text.strip().split('.')
        year = int(values[2])
        month = int(values[1])
        day = int(values[0])
        date_user = date(year, month, day)
    except Exception:
        await message.reply('Вы ввели некоректную дату\nПример корректной даты: 01.02.2026')
        return
    dateNow = datetime.now()
    if year < 1900:
        await message.reply('Введите год формата YYYY, например 2027')
        return
    if date_user < date(dateNow.year, dateNow.month, dateNow.day):
        await message.reply('Я не могу напоминать о прошлом,введите дату, которая будет в будущем времени')
        return
    await state.update_data(date = date_user)

    await message.answer('Супер! Введите теперь время в которое я вам должен напомнить\nФормат Часы:Минуты')
    await state.set_state(Remind.time)

@router.message(Remind.time, F.text)
async def process_time(message: Message, state:FSMContext):
    try:
        values = message.text.strip().split(':')
        hour = int(values[0])
        min  = int(values[1])
        time_user = time(hour, min)
    except Exception:
        await message.reply('Вы ввели некоректное время\nПример корректного времени: 16:30')
        return
    data = await state.get_data()
    date = data['date']
    year_user = date.year
    month_user = date.month
    day_user   = date.day
    datetimeNow = datetime.now()
    if datetime(year_user, month_user, day_user, hour, min) < datetimeNow:
        await message.reply('Я не могу напоминать о прошлом,введите дату, которая будет в будущем времени')
        return 
    await state.update_data(time = time_user)
    markup = ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text = 'Пропустить'), KeyboardButton(text = 'Отмена')]], resize_keyboard=True)
    await message.answer('И последнее: Напиши сообщение, что бы я тебе его отправил\nИли нажми пропустить',
                reply_markup = markup)
    await state.set_state(Remind.sms)

@router.message(Remind.sms, F.text)
async def process_message(message: Message, state: FSMContext):
    mess = message.text.strip()
    if message.text.lower().strip() == 'пропустить':
        mess = None
    await state.update_data(sms = mess)
    data    = await state.get_data()
    user_id = message.from_user.id
    await add_remines(user_id, data['date'], data['time'], data['sms'])
    remines.add((user_id, data['date'], data['time'], data['sms']))
    await message.answer(f'Напоминание готово:\n'
                         f'Дата: {data["date"]}\n'
                         f'Время: {data["time"]}\n'
                         f'Сообщение: {data["sms"] if data["sms"] is not None else "-"}', 
                         reply_markup=replyKeyboard()
                         )
    await state.clear()
        
