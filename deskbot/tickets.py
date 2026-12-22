"""Deskbot's repair ticket: one Pydantic model, used for structured output."""

from typing import Literal

from pydantic import BaseModel, Field

TICKET_PROMPT = (
    "You turn a customer's message to Kemi's Phone Repairs into a repair ticket. "
    "Use the price list for the price. If the price is not on the list, use null."
)


class Ticket(BaseModel):
    device: str = Field(description="The phone's make and model")
    fault: str = Field(max_length=80, description="What is wrong, in a few words")
    urgency: Literal["low", "normal", "high"] = Field(description="How soon the customer needs the phone back")
    price_naira: int | None = Field(gt=0, description="The price from the price list, or null if it is not known")
