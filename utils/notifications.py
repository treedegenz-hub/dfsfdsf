from aiogram import Bot
from config import GROUP_CHAT_ID
import texts


def format_booking_message(data: dict, username: str | None = None) -> str:
    """Format booking data into a message for the group."""
    tariff = data.get("tariff", "standard")
    if tariff == "comfort":
        tariff_name = texts.TARIFF_COMFORT
    elif tariff == "business":
        tariff_name = texts.TARIFF_BUSINESS
    else:
        tariff_name = "Стандарт"

    vehicle_key = data.get("vehicle", "")
    price = data.get("price", 0)
    price_display = f"от {price}" if vehicle_key == "bus" else str(price)

    user_info = f"@{username}" if username else "Без username"

    return texts.GROUP_NOTIFICATION.format(
        booking_id=data.get("booking_id", "N/A"),
        destination=data["destination"],
        pickup=data["pickup"],
        datetime=data["datetime"],
        passengers=data["passengers"],
        vehicle=data.get("vehicle_name", ""),
        tariff=tariff_name,
        price=price_display,
        phone=data["phone"],
        comments=data["comments"],
        user_info=user_info,
    )


async def send_booking_to_group(bot: Bot, data: dict, username: str | None = None):
    """Send formatted booking to the group chat."""
    message = format_booking_message(data, username)
    await bot.send_message(chat_id=GROUP_CHAT_ID, text=message, parse_mode="HTML")
