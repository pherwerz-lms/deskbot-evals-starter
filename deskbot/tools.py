"""Deskbot's tools: the functions, their definitions, and the shop data they read.

The data here is a small stand-in for the shop's real records. This copy has more
tickets and prices than the one in AI engineering 2."""

import json

TICKETS = {
    "KR-1040": {"device": "iPhone 11", "status": "waiting for part", "ready": "Friday"},
    "KR-1041": {"device": "Samsung Galaxy A14", "status": "ready", "ready": "now"},
    "KR-1042": {"device": "Tecno Spark 10", "status": "in repair", "ready": "today after 4 pm"},
    "KR-1043": {"device": "itel A70", "status": "testing", "ready": "tomorrow"},
    "KR-1187": {"device": "Infinix Hot 30", "status": "ready", "ready": "now"},
    "KR-1188": {"device": "iPhone 13", "status": "waiting for part", "ready": "Tuesday"},
    "KR-1190": {"device": "Redmi Note 12", "status": "in repair", "ready": "tomorrow"},
    "KR-1203": {"device": "Tecno Camon 20", "status": "testing", "ready": "today after 2 pm"},
    "KR-1204": {"device": "Samsung Galaxy A54", "status": "waiting for part", "ready": "Thursday"},
    "KR-1211": {"device": "Infinix Note 30", "status": "received", "ready": "Wednesday"},
    "KR-1215": {"device": "Samsung Galaxy S23", "status": "in repair", "ready": "Monday"},
    "KR-1220": {"device": "Tecno Spark 10", "status": "ready", "ready": "now"},
}

# (price in naira, how long it takes), copied from documents/price-list.md
SCREENS = {
    "Tecno Spark 10": (45000, "same day"),
    "Tecno Camon 20": (60000, "same day"),
    "Infinix Hot 30": (42000, "same day"),
    "Infinix Note 30": (58000, "same day"),
    "itel A70": (28000, "same day"),
    "Samsung Galaxy A14": (55000, "1 day"),
    "Samsung Galaxy A54": (85000, "1 day"),
    "Samsung Galaxy S23": (190000, "2 days"),
    "iPhone 11": (95000, "1 day"),
    "iPhone 13": (160000, "2 days"),
    "Redmi Note 12": (52000, "1 day"),
}
BATTERIES = {
    "Tecno Spark 10": (18000, "2 hours"),
    "Tecno Camon 20": (18000, "2 hours"),
    "Infinix Hot 30": (18000, "2 hours"),
    "Infinix Note 30": (18000, "2 hours"),
    "itel A70": (18000, "2 hours"),
    "Samsung Galaxy A14": (25000, "same day"),
    "Samsung Galaxy A54": (25000, "same day"),
    "Samsung Galaxy S23": (45000, "1 day"),
    "iPhone 11": (38000, "same day"),
    "iPhone 13": (38000, "same day"),
    "Redmi Note 12": (22000, "same day"),
}
PRICES = {"screen": SCREENS, "battery": BATTERIES}

HOURS = {
    "monday": "8:30 am to 6:30 pm",
    "tuesday": "8:30 am to 6:30 pm",
    "wednesday": "8:30 am to 6:30 pm",
    "thursday": "8:30 am to 6:30 pm",
    "friday": "8:30 am to 6:30 pm",
    "saturday": "10:00 am to 4:00 pm",
    "sunday": "closed",
}


def get_repair_status(ticket_id):
    if ticket_id not in TICKETS:
        raise KeyError(f"No ticket {ticket_id}")
    return dict(TICKETS[ticket_id], ticket_id=ticket_id)


def get_price(device, repair):
    if device not in PRICES[repair]:
        return {"device": device, "repair": repair, "price_naira": None, "note": "Not on the price list; a free check is needed."}
    price, time = PRICES[repair][device]
    return {"device": device, "repair": repair, "price_naira": price, "time": time}


def get_opening_hours(day):
    return {"day": day, "hours": HOURS[day.lower()]}


FUNCTIONS = {
    "get_repair_status": get_repair_status,
    "get_price": get_price,
    "get_opening_hours": get_opening_hours,
}

TOOLS = [
    {
        "name": "get_repair_status",
        "description": (
            "Looks up a repair ticket at Kemi's Phone Repairs and returns the phone, the repair status "
            "and when it should be ready. Use it whenever a customer asks about a phone they have already "
            "left at the shop and gives a ticket number. Ticket numbers look like KR-1042. "
            "Do not use it for prices or opening hours, and do not guess a ticket number: ask the customer for it."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "ticket_id": {"type": "string", "description": "The ticket number from the receipt, such as KR-1042"},
            },
            "required": ["ticket_id"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "name": "get_price",
        "description": (
            "Looks up the price of one repair for one phone on the shop's price list, in naira, and how long it takes. "
            "Use it when a customer asks what a repair costs. Call it once for each repair. "
            "If the phone or repair is not on the list, the price comes back as null: say that a free check is needed."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "device": {"type": "string", "description": "The phone's make and model, such as Tecno Spark 10"},
                "repair": {"type": "string", "enum": ["screen", "battery"], "description": "The repair"},
            },
            "required": ["device", "repair"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "name": "get_opening_hours",
        "description": (
            "Returns the shop's opening hours for one day of the week. Use it when a customer asks "
            "whether the shop is open, or when they can come in."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "day": {
                    "type": "string",
                    "enum": ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"],
                    "description": "The day of the week, in lower case",
                },
            },
            "required": ["day"],
            "additionalProperties": False,
        },
        "strict": True,
    },
]


def run_tool(name, inputs, tool_use_id):
    """Runs one tool request and always returns a tool_result block (lesson 29)."""
    if name not in FUNCTIONS:
        return {"type": "tool_result", "tool_use_id": tool_use_id, "is_error": True,
                "content": f"There is no tool called {name}. Use one of: {', '.join(FUNCTIONS)}."}
    try:
        output = FUNCTIONS[name](**inputs)
    except KeyError:
        return {"type": "tool_result", "tool_use_id": tool_use_id, "is_error": True,
                "content": f"Nothing was found for {json.dumps(inputs)}. Ask the customer to check the number on their receipt."}
    except Exception as error:
        return {"type": "tool_result", "tool_use_id": tool_use_id, "is_error": True,
                "content": f"The tool failed: {type(error).__name__}. Tell the customer you cannot check right now."}
    return {"type": "tool_result", "tool_use_id": tool_use_id, "content": json.dumps(output)}
