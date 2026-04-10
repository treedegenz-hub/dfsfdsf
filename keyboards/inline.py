from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from config import VEHICLES
from texts import (
    TARIFF_COMFORT,
    TARIFF_BUSINESS,
    BTN_YES,
    BTN_NO,
    BTN_CONFIRM,
    BTN_RESTART,
    BTN_BACK,
    BTN_RETRY_ADDRESS,
)


def get_back_button(back_to: str) -> list[InlineKeyboardButton]:
    """Create back button row."""
    return [InlineKeyboardButton(text=BTN_BACK, callback_data=f"back:{back_to}")]


def get_retry_address_keyboard(step: str, back_to: str | None = None) -> InlineKeyboardMarkup:
    """Create keyboard with retry button for address not found."""
    buttons = [
        [InlineKeyboardButton(text=BTN_RETRY_ADDRESS, callback_data=f"retry:{step}")]
    ]
    if back_to:
        buttons.append(get_back_button(back_to))
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_address_selection_keyboard(
    addresses: list[tuple[str, float, float]],
    step: str,
    back_to: str | None = None,
) -> InlineKeyboardMarkup:
    """Create keyboard for selecting from address options."""
    buttons = []
    for i, (name, _, _) in enumerate(addresses):
        display_name = name[:50] + "..." if len(name) > 50 else name
        callback_data = f"addr:{step}:{i}"
        buttons.append([InlineKeyboardButton(text=display_name, callback_data=callback_data)])

    # Always add retry button
    buttons.append([InlineKeyboardButton(text=BTN_RETRY_ADDRESS, callback_data=f"retry:{step}")])

    if back_to:
        buttons.append(get_back_button(back_to))

    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_vehicle_keyboard(distance_km: float, passengers: int) -> InlineKeyboardMarkup:
    """Create keyboard with vehicle options based on passenger count.

    Price = distance x rate (per vehicle, not per passenger).
    """
    buttons = []

    for key, v in VEHICLES.items():
        if key == "bus":
            if passengers >= 9:
                price = int(distance_km * v["comfort"])
                buttons.append([InlineKeyboardButton(
                    text=f"{v['name']} — от {price} EUR",
                    callback_data=f"vehicle:{key}:{price}",
                )])
        else:
            if passengers <= v["max"]:
                price = int(distance_km * v["comfort"])
                buttons.append([InlineKeyboardButton(
                    text=f"{v['name']} (до {v['max']} чел) — {price} EUR",
                    callback_data=f"vehicle:{key}:{price}",
                )])

    buttons.append(get_back_button("passengers"))
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_tariff_keyboard(distance_km: float, vehicle: str) -> InlineKeyboardMarkup:
    """Create tariff keyboard for vehicles with comfort/business options.

    Price = distance x rate (per vehicle).
    """
    v = VEHICLES[vehicle]
    comfort_price = int(distance_km * v["comfort"])
    business_price = int(distance_km * v["business"])

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"{TARIFF_COMFORT} — {comfort_price} EUR",
                    callback_data=f"tariff:comfort:{comfort_price}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"{TARIFF_BUSINESS} — {business_price} EUR",
                    callback_data=f"tariff:business:{business_price}",
                )
            ],
            get_back_button("vehicle"),
        ]
    )


def get_confirm_phone_keyboard() -> InlineKeyboardMarkup:
    """Create keyboard for phone confirmation."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=BTN_YES, callback_data="phone:yes"),
                InlineKeyboardButton(text=BTN_NO, callback_data="phone:no"),
            ],
            get_back_button("phone"),
        ]
    )


def get_confirm_booking_keyboard() -> InlineKeyboardMarkup:
    """Create keyboard for final booking confirmation."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=BTN_CONFIRM, callback_data="booking:confirm"),
                InlineKeyboardButton(text=BTN_RESTART, callback_data="booking:restart"),
            ],
            get_back_button("comments"),
        ]
    )
