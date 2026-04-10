from aiogram.fsm.state import State, StatesGroup


class BookingStates(StatesGroup):
    waiting_destination = State()  # Куда поедем?
    selecting_destination = State()  # Выбор из вариантов адресов назначения
    waiting_pickup = State()  # Откуда забрать?
    selecting_pickup = State()  # Выбор из вариантов адресов посадки
    waiting_datetime = State()  # Дата и время
    waiting_passengers = State()  # Количество пассажиров
    selecting_vehicle = State()  # Выбор машины
    waiting_tariff = State()  # Выбор тарифа
    waiting_phone = State()  # Номер телефона
    confirm_phone = State()  # Подтверждение номера
    waiting_comments = State()  # Комментарии
    confirm_booking = State()  # Финальное подтверждение
