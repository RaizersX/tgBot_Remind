from aiogram.fsm.state import State, StatesGroup

class Remind(StatesGroup):
    date = State()
    time = State()
    sms  = State()
