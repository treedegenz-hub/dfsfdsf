import os
from dotenv import load_dotenv

load_dotenv()

# Telegram Bot
BOT_TOKEN = os.getenv("BOT_TOKEN", "8402604476:AAFj3JSymdKcnGnWf0p9fgPr2rzMPNg4FUU")

# OpenRouteService
ORS_API_KEY = os.getenv(
    "ORS_API_KEY",
    "eyJvcmciOiI1YjNjZTM1OTc4NTExMTAwMDFjZjYyNDgiLCJpZCI6IjM2NjNlYzJjMWYyYjRiYmFhYWNjNjc0ZWMwYTY1OGE3IiwiaCI6Im11cm11cjY0In0=",
)

# Group for notifications
GROUP_CHAT_ID = int(os.getenv("GROUP_CHAT_ID", "-1003861471976"))

# Vehicles and rates (EUR per km)
VEHICLES = {
    "sedan":    {"name": "🚗 Седан",        "max": 4,   "comfort": 1,   "business": 2},
    "minivan":  {"name": "🚐 Минивен",      "max": 6,   "comfort": 1.3, "business": 2.6},
    "microbus": {"name": "🚌 Микроавтобус", "max": 8,   "comfort": 3,   "business": None},
    "bus":      {"name": "🚌 Автобус",      "max": 999, "comfort": 3,   "business": None},
}

# Geoapify (Static Maps)
GEOAPIFY_API_KEY = os.getenv("GEOAPIFY_API_KEY", "b3a77b2b88cb4287bed9e3a1eb0a2e72")
