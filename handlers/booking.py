import random
import string
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, BufferedInputFile
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext

from states import BookingStates
from keyboards import (
    get_tariff_keyboard,
    get_confirm_phone_keyboard,
    get_confirm_booking_keyboard,
    get_address_selection_keyboard,
    get_retry_address_keyboard,
    get_vehicle_keyboard,
)
from config import VEHICLES
from services import calculate_route, search_addresses, generate_route_map
from utils import send_booking_to_group
import texts

router = Router()


def generate_booking_id() -> str:
    """Generate unique booking ID like EG-XXXXXX."""
    chars = string.ascii_uppercase + string.digits
    random_part = "".join(random.choices(chars, k=6))
    return f"EG-{random_part}"


def get_back_keyboard(back_to: str) -> InlineKeyboardMarkup:
    """Create keyboard with only back button."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=texts.BTN_BACK, callback_data=f"back:{back_to}")]
        ]
    )


async def save_message_ids(state: FSMContext, *message_ids: int):
    """Save message IDs for later deletion."""
    data = await state.get_data()
    messages = data.get("messages_to_delete", [])
    messages.extend(message_ids)
    await state.update_data(messages_to_delete=messages)


async def delete_all_messages(bot: Bot, chat_id: int, state: FSMContext):
    """Delete all collected messages at once."""
    data = await state.get_data()
    messages_to_delete = data.get("messages_to_delete", [])

    for msg_id in messages_to_delete:
        try:
            await bot.delete_message(chat_id=chat_id, message_id=msg_id)
        except Exception:
            pass

    await state.update_data(messages_to_delete=[], step_messages={})


# ===== STEP MESSAGE TRACKING =====

STEP_ORDER = [
    "destination",
    "pickup",
    "datetime",
    "passengers",
    "vehicle",
    "tariff",
    "phone",
    "phone_confirm",
    "comments",
    "confirm",
]


async def save_step_question(state: FSMContext, step: str, message_id: int):
    """Save question message ID for a specific step."""
    data = await state.get_data()
    step_messages = data.get("step_messages", {})

    if step not in step_messages:
        step_messages[step] = {}
    step_messages[step]["question_id"] = message_id

    messages_to_delete = data.get("messages_to_delete", [])
    messages_to_delete.append(message_id)

    await state.update_data(
        step_messages=step_messages,
        messages_to_delete=messages_to_delete,
    )


async def save_step_answer(state: FSMContext, step: str, message_id: int):
    """Save user answer message ID for a specific step."""
    data = await state.get_data()
    step_messages = data.get("step_messages", {})

    if step not in step_messages:
        step_messages[step] = {}
    step_messages[step]["answer_id"] = message_id

    messages_to_delete = data.get("messages_to_delete", [])
    messages_to_delete.append(message_id)

    await state.update_data(
        step_messages=step_messages,
        messages_to_delete=messages_to_delete,
    )


async def save_step_selection(state: FSMContext, step: str, message_id: int):
    """Save selection list message ID for a specific step."""
    data = await state.get_data()
    step_messages = data.get("step_messages", {})

    if step not in step_messages:
        step_messages[step] = {}
    step_messages[step]["selection_id"] = message_id

    messages_to_delete = data.get("messages_to_delete", [])
    messages_to_delete.append(message_id)

    await state.update_data(
        step_messages=step_messages,
        messages_to_delete=messages_to_delete,
    )


async def delete_step_messages(bot: Bot, chat_id: int, state: FSMContext, step: str):
    """Delete all messages for a specific step."""
    data = await state.get_data()
    step_messages = data.get("step_messages", {})
    messages_to_delete = data.get("messages_to_delete", [])

    if step in step_messages:
        for key in ["question_id", "answer_id", "selection_id"]:
            msg_id = step_messages[step].get(key)
            if msg_id:
                try:
                    await bot.delete_message(chat_id=chat_id, message_id=msg_id)
                except Exception:
                    pass
                if msg_id in messages_to_delete:
                    messages_to_delete.remove(msg_id)

        del step_messages[step]
        await state.update_data(
            step_messages=step_messages,
            messages_to_delete=messages_to_delete,
        )


# ===== MAIN FLOW =====

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    """Start booking process."""
    await state.clear()

    await save_message_ids(state, message.message_id)

    bot_msg = await message.answer(texts.ASK_DESTINATION)
    await save_step_question(state, "destination", bot_msg.message_id)
    await state.set_state(BookingStates.waiting_destination)


@router.message(BookingStates.waiting_destination)
async def process_destination(message: Message, state: FSMContext):
    """Search for destination addresses and show options."""
    await save_step_answer(state, "destination", message.message_id)

    search_msg = await message.answer(texts.SEARCHING_ADDRESS)
    addresses = await search_addresses(message.text, limit=5)

    try:
        await search_msg.delete()
    except Exception:
        pass

    if not addresses:
        error_msg = await message.answer(
            texts.ADDRESS_NOT_FOUND,
            reply_markup=get_retry_address_keyboard("destination"),
        )
        await save_message_ids(state, error_msg.message_id)
        return

    addr_list = [(a.name, a.coords[0], a.coords[1]) for a in addresses]
    await state.update_data(destination_options=addr_list)

    bot_msg = await message.answer(
        texts.SELECT_ADDRESS,
        reply_markup=get_address_selection_keyboard(addr_list, "destination"),
    )
    await save_step_selection(state, "destination", bot_msg.message_id)
    await state.set_state(BookingStates.selecting_destination)


@router.callback_query(F.data == "retry:destination")
async def retry_destination(callback: CallbackQuery, state: FSMContext):
    """Retry entering destination address."""
    try:
        await callback.message.delete()
    except Exception:
        pass

    await delete_step_messages(callback.bot, callback.message.chat.id, state, "destination")

    bot_msg = await callback.message.answer(texts.ASK_DESTINATION)
    await save_step_question(state, "destination", bot_msg.message_id)
    await state.set_state(BookingStates.waiting_destination)
    await callback.answer()


@router.message(BookingStates.waiting_pickup)
async def process_pickup(message: Message, state: FSMContext):
    """Search for pickup addresses and show options."""
    await save_step_answer(state, "pickup", message.message_id)

    search_msg = await message.answer(texts.SEARCHING_ADDRESS)
    addresses = await search_addresses(message.text, limit=5)

    try:
        await search_msg.delete()
    except Exception:
        pass

    if not addresses:
        error_msg = await message.answer(
            texts.ADDRESS_NOT_FOUND,
            reply_markup=get_retry_address_keyboard("pickup", "destination"),
        )
        await save_message_ids(state, error_msg.message_id)
        return

    addr_list = [(a.name, a.coords[0], a.coords[1]) for a in addresses]
    await state.update_data(pickup_options=addr_list)

    bot_msg = await message.answer(
        texts.SELECT_ADDRESS,
        reply_markup=get_address_selection_keyboard(addr_list, "pickup", "destination"),
    )
    await save_step_selection(state, "pickup", bot_msg.message_id)
    await state.set_state(BookingStates.selecting_pickup)


@router.callback_query(F.data == "retry:pickup")
async def retry_pickup(callback: CallbackQuery, state: FSMContext):
    """Retry entering pickup address."""
    try:
        await callback.message.delete()
    except Exception:
        pass

    await delete_step_messages(callback.bot, callback.message.chat.id, state, "pickup")

    bot_msg = await callback.message.answer(
        texts.ASK_PICKUP,
        reply_markup=get_back_keyboard("destination"),
    )
    await save_step_question(state, "pickup", bot_msg.message_id)
    await state.set_state(BookingStates.waiting_pickup)
    await callback.answer()


# ===== ADDRESS SELECTION HANDLERS =====

@router.callback_query(BookingStates.selecting_destination, F.data.startswith("addr:destination:"))
async def select_destination_address(callback: CallbackQuery, state: FSMContext):
    """Handle destination address selection from list."""
    parts = callback.data.split(":")
    index = int(parts[2])

    data = await state.get_data()
    options = data.get("destination_options", [])

    if index < len(options):
        name, lon, lat = options[index]
    else:
        await callback.answer("Ошибка выбора адреса")
        return

    await state.update_data(
        destination=name,
        destination_coords=(lon, lat),
    )

    # Show selected address instead of "Выберите адрес"
    await callback.message.edit_text(f"🗺️ Куда: {name}")

    bot_msg = await callback.message.answer(
        texts.ASK_PICKUP,
        reply_markup=get_back_keyboard("destination"),
    )
    await save_step_question(state, "pickup", bot_msg.message_id)
    await state.set_state(BookingStates.waiting_pickup)
    await callback.answer()


@router.callback_query(BookingStates.selecting_pickup, F.data.startswith("addr:pickup:"))
async def select_pickup_address(callback: CallbackQuery, state: FSMContext):
    """Handle pickup address selection from list."""
    parts = callback.data.split(":")
    index = int(parts[2])

    data = await state.get_data()
    options = data.get("pickup_options", [])

    if index < len(options):
        name, lon, lat = options[index]
    else:
        await callback.answer("Ошибка выбора адреса")
        return

    await state.update_data(
        pickup=name,
        pickup_coords=(lon, lat),
    )

    # Show selected address instead of "Выберите адрес"
    await callback.message.edit_text(f"📍 Откуда: {name}")

    bot_msg = await callback.message.answer(
        texts.ASK_DATETIME,
        reply_markup=get_back_keyboard("pickup"),
    )
    await save_step_question(state, "datetime", bot_msg.message_id)
    await state.set_state(BookingStates.waiting_datetime)
    await callback.answer()


@router.message(BookingStates.waiting_datetime)
async def process_datetime(message: Message, state: FSMContext):
    """Save datetime and ask for passengers count."""
    await state.update_data(datetime=message.text)
    await save_step_answer(state, "datetime", message.message_id)

    bot_msg = await message.answer(
        texts.ASK_PASSENGERS,
        reply_markup=get_back_keyboard("datetime"),
    )
    await save_step_question(state, "passengers", bot_msg.message_id)
    await state.set_state(BookingStates.waiting_passengers)


@router.message(BookingStates.waiting_passengers)
async def process_passengers(message: Message, state: FSMContext):
    """Save passengers count, calculate route and show vehicle options."""
    try:
        passengers = int(message.text)
    except ValueError:
        passengers = 1

    await state.update_data(passengers=message.text, passengers_count=passengers)
    await save_step_answer(state, "passengers", message.message_id)

    data = await state.get_data()

    calc_msg = await message.answer(texts.CALCULATING_ROUTE)

    pickup_coords = data.get("pickup_coords")
    destination_coords = data.get("destination_coords")

    if not pickup_coords or not destination_coords:
        try:
            await calc_msg.delete()
        except Exception:
            pass
        error_msg = await message.answer(texts.ROUTE_ERROR)
        await save_message_ids(state, error_msg.message_id)
        await state.clear()
        return

    distance = await calculate_route(pickup_coords, destination_coords)

    try:
        await calc_msg.delete()
    except Exception:
        pass

    if not distance:
        error_msg = await message.answer(texts.ROUTE_CALC_ERROR)
        await save_message_ids(state, error_msg.message_id)
        await state.clear()
        return

    await state.update_data(distance=distance)

    # Show vehicle selection
    vehicle_text = f"{texts.ROUTE_DISTANCE.format(distance=distance)}\n\n{texts.ASK_VEHICLE}"

    bot_msg = await message.answer(
        vehicle_text,
        reply_markup=get_vehicle_keyboard(distance, passengers),
    )

    await save_step_question(state, "vehicle", bot_msg.message_id)
    await state.set_state(BookingStates.selecting_vehicle)


# ===== VEHICLE SELECTION =====

@router.callback_query(BookingStates.selecting_vehicle, F.data.startswith("vehicle:"))
async def process_vehicle(callback: CallbackQuery, state: FSMContext):
    """Handle vehicle selection."""
    parts = callback.data.split(":")
    vehicle_key = parts[1]
    price = int(parts[2])

    v = VEHICLES[vehicle_key]
    vehicle_name = v["name"]

    await state.update_data(vehicle=vehicle_key, vehicle_name=vehicle_name)

    if v["business"] is not None:
        # Sedan or Minivan — show tariff selection
        data = await state.get_data()
        distance = data.get("distance", 0)

        # Update vehicle message to show selected vehicle
        await callback.message.edit_text(
            f"{texts.ROUTE_DISTANCE.format(distance=distance)}\n{vehicle_name}\n\n{texts.ASK_TARIFF}"
        )

        # Show tariff keyboard as new message
        bot_msg = await callback.message.answer(
            texts.ASK_TARIFF,
            reply_markup=get_tariff_keyboard(distance, vehicle_key),
        )
        await save_step_question(state, "tariff", bot_msg.message_id)
        await state.set_state(BookingStates.waiting_tariff)
    else:
        # Microbus or Bus — no tariff, go straight to phone
        tariff_label = "Стандарт"
        if vehicle_key == "bus":
            tariff_label = "от"

        await state.update_data(tariff="standard", price=price)

        # Update message to show selected vehicle + price
        if vehicle_key == "bus":
            await callback.message.edit_text(f"{vehicle_name} — от {price} EUR")
        else:
            await callback.message.edit_text(f"{vehicle_name} — {price} EUR")

        bot_msg = await callback.message.answer(
            texts.ASK_PHONE,
            reply_markup=get_back_keyboard("vehicle"),
        )
        await save_step_question(state, "phone", bot_msg.message_id)
        await state.set_state(BookingStates.waiting_phone)

    await callback.answer()


# ===== TARIFF SELECTION =====

@router.callback_query(BookingStates.waiting_tariff, F.data.startswith("tariff:"))
async def process_tariff(callback: CallbackQuery, state: FSMContext):
    """Save selected tariff and ask for phone number."""
    _, tariff, price = callback.data.split(":")
    await state.update_data(tariff=tariff, price=int(price))

    data = await state.get_data()
    vehicle_name = data.get("vehicle_name", "")
    tariff_name = texts.TARIFF_COMFORT if tariff == "comfort" else texts.TARIFF_BUSINESS

    # Update message to show selected tariff
    await callback.message.edit_text(f"{vehicle_name} • {tariff_name} — {price} EUR")

    bot_msg = await callback.message.answer(
        texts.ASK_PHONE,
        reply_markup=get_back_keyboard("tariff"),
    )
    await save_step_question(state, "phone", bot_msg.message_id)
    await state.set_state(BookingStates.waiting_phone)
    await callback.answer()


@router.message(BookingStates.waiting_phone)
async def process_phone(message: Message, state: FSMContext):
    """Save phone and ask for confirmation."""
    await state.update_data(phone=message.text)
    await save_step_answer(state, "phone", message.message_id)

    bot_msg = await message.answer(
        texts.ASK_PHONE_CONFIRM.format(phone=message.text),
        reply_markup=get_confirm_phone_keyboard(),
    )
    await save_step_question(state, "phone_confirm", bot_msg.message_id)
    await state.set_state(BookingStates.confirm_phone)


@router.callback_query(BookingStates.confirm_phone, F.data == "phone:yes")
async def confirm_phone_yes(callback: CallbackQuery, state: FSMContext):
    """Phone confirmed, ask for comments."""
    await callback.message.edit_reply_markup(reply_markup=None)

    bot_msg = await callback.message.answer(
        texts.ASK_COMMENTS,
        reply_markup=get_back_keyboard("phone_confirm"),
    )
    await save_step_question(state, "comments", bot_msg.message_id)
    await state.set_state(BookingStates.waiting_comments)
    await callback.answer()


@router.callback_query(BookingStates.confirm_phone, F.data == "phone:no")
async def confirm_phone_no(callback: CallbackQuery, state: FSMContext):
    """Phone not confirmed, ask again."""
    await callback.message.edit_reply_markup(reply_markup=None)

    bot_msg = await callback.message.answer(
        texts.ASK_PHONE,
        reply_markup=get_back_keyboard("vehicle"),
    )
    await save_step_question(state, "phone", bot_msg.message_id)
    await state.set_state(BookingStates.waiting_phone)
    await callback.answer()


@router.message(BookingStates.waiting_comments)
async def process_comments(message: Message, state: FSMContext):
    """Save comments and show final confirmation with route map."""
    await state.update_data(comments=message.text)
    await save_step_answer(state, "comments", message.message_id)

    booking_id = generate_booking_id()
    await state.update_data(booking_id=booking_id)

    data = await state.get_data()
    vehicle_name = data.get("vehicle_name", "")
    vehicle_key = data.get("vehicle", "")
    tariff = data.get("tariff", "standard")
    price = data.get("price", 0)

    # Build tariff display string
    if tariff == "comfort":
        tariff_display = texts.TARIFF_COMFORT
    elif tariff == "business":
        tariff_display = texts.TARIFF_BUSINESS
    else:
        tariff_display = "Стандарт"

    # Price display
    if vehicle_key == "bus":
        price_display = f"от {price}"
    else:
        price_display = str(price)

    summary = texts.BOOKING_SUMMARY.format(
        booking_id=booking_id,
        destination=data["destination"],
        pickup=data["pickup"],
        datetime=data["datetime"],
        passengers=data["passengers"],
        vehicle=vehicle_name,
        tariff=tariff_display,
        price=price_display,
        phone=data["phone"],
        comments=data["comments"],
    )

    # Generate route map
    pickup_coords = data.get("pickup_coords")
    destination_coords = data.get("destination_coords")
    map_image = None
    if pickup_coords and destination_coords:
        map_image = await generate_route_map(pickup_coords, destination_coords)

    if map_image:
        photo = BufferedInputFile(map_image, filename="route.png")
        summary_msg = await message.answer_photo(
            photo=photo,
            caption=summary,
            reply_markup=get_confirm_booking_keyboard(),
            parse_mode="HTML",
        )
    else:
        summary_msg = await message.answer(
            summary,
            reply_markup=get_confirm_booking_keyboard(),
            parse_mode="HTML",
        )

    await state.update_data(summary_message_id=summary_msg.message_id)
    await state.set_state(BookingStates.confirm_booking)


@router.callback_query(BookingStates.confirm_booking, F.data == "booking:confirm")
async def confirm_booking(callback: CallbackQuery, state: FSMContext):
    """Booking confirmed, send to group and notify user."""
    data = await state.get_data()

    await delete_all_messages(callback.bot, callback.message.chat.id, state)
    await callback.message.edit_reply_markup(reply_markup=None)

    await send_booking_to_group(
        bot=callback.bot,
        data=data,
        username=callback.from_user.username,
    )

    await callback.message.answer(texts.BOOKING_SUCCESS)

    await state.clear()
    await callback.answer()


@router.callback_query(BookingStates.confirm_booking, F.data == "booking:restart")
async def restart_booking(callback: CallbackQuery, state: FSMContext):
    """Restart booking process."""
    await delete_all_messages(callback.bot, callback.message.chat.id, state)

    try:
        await callback.message.delete()
    except Exception:
        pass

    await state.clear()

    bot_msg = await callback.message.answer(texts.ASK_DESTINATION)
    await save_message_ids(state, bot_msg.message_id)
    await state.set_state(BookingStates.waiting_destination)
    await callback.answer()


# ===== BACK BUTTON HANDLERS =====

@router.callback_query(F.data == "back:destination")
async def back_to_destination(callback: CallbackQuery, state: FSMContext):
    """Go back to destination question."""
    await delete_step_messages(callback.bot, callback.message.chat.id, state, "pickup")
    await delete_step_messages(callback.bot, callback.message.chat.id, state, "destination")

    try:
        await callback.message.delete()
    except Exception:
        pass

    await state.update_data(
        destination=None,
        destination_coords=None,
        destination_options=None,
    )

    bot_msg = await callback.message.answer(texts.ASK_DESTINATION)
    await save_step_question(state, "destination", bot_msg.message_id)
    await state.set_state(BookingStates.waiting_destination)
    await callback.answer()


@router.callback_query(F.data == "back:pickup")
async def back_to_pickup(callback: CallbackQuery, state: FSMContext):
    """Go back to pickup question."""
    await delete_step_messages(callback.bot, callback.message.chat.id, state, "datetime")
    await delete_step_messages(callback.bot, callback.message.chat.id, state, "pickup")

    try:
        await callback.message.delete()
    except Exception:
        pass

    await state.update_data(
        pickup=None,
        pickup_coords=None,
        pickup_options=None,
    )

    bot_msg = await callback.message.answer(
        texts.ASK_PICKUP,
        reply_markup=get_back_keyboard("destination"),
    )
    await save_step_question(state, "pickup", bot_msg.message_id)
    await state.set_state(BookingStates.waiting_pickup)
    await callback.answer()


@router.callback_query(F.data == "back:datetime")
async def back_to_datetime(callback: CallbackQuery, state: FSMContext):
    """Go back to datetime question."""
    await delete_step_messages(callback.bot, callback.message.chat.id, state, "passengers")
    await delete_step_messages(callback.bot, callback.message.chat.id, state, "datetime")

    try:
        await callback.message.delete()
    except Exception:
        pass

    await state.update_data(datetime=None)

    bot_msg = await callback.message.answer(
        texts.ASK_DATETIME,
        reply_markup=get_back_keyboard("pickup"),
    )
    await save_step_question(state, "datetime", bot_msg.message_id)
    await state.set_state(BookingStates.waiting_datetime)
    await callback.answer()


@router.callback_query(F.data == "back:passengers")
async def back_to_passengers(callback: CallbackQuery, state: FSMContext):
    """Go back to passengers question."""
    await delete_step_messages(callback.bot, callback.message.chat.id, state, "vehicle")
    await delete_step_messages(callback.bot, callback.message.chat.id, state, "passengers")

    try:
        await callback.message.delete()
    except Exception:
        pass

    await state.update_data(
        passengers=None,
        passengers_count=None,
        distance=None,
        vehicle=None,
        vehicle_name=None,
    )

    bot_msg = await callback.message.answer(
        texts.ASK_PASSENGERS,
        reply_markup=get_back_keyboard("datetime"),
    )
    await save_step_question(state, "passengers", bot_msg.message_id)
    await state.set_state(BookingStates.waiting_passengers)
    await callback.answer()


@router.callback_query(F.data == "back:vehicle")
async def back_to_vehicle(callback: CallbackQuery, state: FSMContext):
    """Go back to vehicle selection."""
    data = await state.get_data()
    distance = data.get("distance", 0)
    passengers = data.get("passengers_count", 1)

    await delete_step_messages(callback.bot, callback.message.chat.id, state, "tariff")
    await delete_step_messages(callback.bot, callback.message.chat.id, state, "phone")
    await delete_step_messages(callback.bot, callback.message.chat.id, state, "vehicle")

    try:
        await callback.message.delete()
    except Exception:
        pass

    await state.update_data(vehicle=None, vehicle_name=None, tariff=None, price=None)

    vehicle_text = f"{texts.ROUTE_DISTANCE.format(distance=distance)}\n\n{texts.ASK_VEHICLE}"

    bot_msg = await callback.message.answer(
        vehicle_text,
        reply_markup=get_vehicle_keyboard(distance, passengers),
    )

    await save_step_question(state, "vehicle", bot_msg.message_id)
    await state.set_state(BookingStates.selecting_vehicle)
    await callback.answer()


@router.callback_query(F.data == "back:tariff")
async def back_to_tariff(callback: CallbackQuery, state: FSMContext):
    """Go back to tariff selection."""
    data = await state.get_data()
    distance = data.get("distance", 0)
    vehicle_key = data.get("vehicle", "sedan")

    await delete_step_messages(callback.bot, callback.message.chat.id, state, "phone")
    await delete_step_messages(callback.bot, callback.message.chat.id, state, "tariff")

    try:
        await callback.message.delete()
    except Exception:
        pass

    await state.update_data(tariff=None, price=None)

    bot_msg = await callback.message.answer(
        texts.ASK_TARIFF,
        reply_markup=get_tariff_keyboard(distance, vehicle_key),
    )

    await save_step_question(state, "tariff", bot_msg.message_id)
    await state.set_state(BookingStates.waiting_tariff)
    await callback.answer()


@router.callback_query(F.data == "back:phone")
async def back_to_phone(callback: CallbackQuery, state: FSMContext):
    """Go back to phone input."""
    await delete_step_messages(callback.bot, callback.message.chat.id, state, "phone_confirm")
    await delete_step_messages(callback.bot, callback.message.chat.id, state, "phone")

    try:
        await callback.message.delete()
    except Exception:
        pass

    await state.update_data(phone=None)

    # Determine which step phone goes back to
    data = await state.get_data()
    vehicle_key = data.get("vehicle", "sedan")
    v = VEHICLES.get(vehicle_key, {})
    back_target = "tariff" if v.get("business") is not None else "vehicle"

    bot_msg = await callback.message.answer(
        texts.ASK_PHONE,
        reply_markup=get_back_keyboard(back_target),
    )
    await save_step_question(state, "phone", bot_msg.message_id)
    await state.set_state(BookingStates.waiting_phone)
    await callback.answer()


@router.callback_query(F.data == "back:phone_confirm")
async def back_to_phone_confirm(callback: CallbackQuery, state: FSMContext):
    """Go back to phone confirmation."""
    data = await state.get_data()
    phone = data.get("phone", "")

    await delete_step_messages(callback.bot, callback.message.chat.id, state, "comments")
    await delete_step_messages(callback.bot, callback.message.chat.id, state, "phone_confirm")

    try:
        await callback.message.delete()
    except Exception:
        pass

    bot_msg = await callback.message.answer(
        texts.ASK_PHONE_CONFIRM.format(phone=phone),
        reply_markup=get_confirm_phone_keyboard(),
    )
    await save_step_question(state, "phone_confirm", bot_msg.message_id)
    await state.set_state(BookingStates.confirm_phone)
    await callback.answer()


@router.callback_query(F.data == "back:comments")
async def back_to_comments(callback: CallbackQuery, state: FSMContext):
    """Go back to comments input."""
    await delete_step_messages(callback.bot, callback.message.chat.id, state, "confirm")
    await delete_step_messages(callback.bot, callback.message.chat.id, state, "comments")

    try:
        await callback.message.delete()
    except Exception:
        pass

    await state.update_data(comments=None, booking_id=None)

    bot_msg = await callback.message.answer(
        texts.ASK_COMMENTS,
        reply_markup=get_back_keyboard("phone_confirm"),
    )
    await save_step_question(state, "comments", bot_msg.message_id)
    await state.set_state(BookingStates.waiting_comments)
    await callback.answer()
