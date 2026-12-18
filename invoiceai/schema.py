"""The shape of the data we extract from one invoice.

Every field is Optional. If the invoice does not show a value, the model must
return null (None in Python) instead of guessing. A missing value is later
caught by the checks and the invoice is flagged for a human to look at.
"""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class LineItem(BaseModel):
    description: Optional[str] = Field(
        default=None, description="Item or service description exactly as printed."
    )
    quantity: Optional[float] = Field(default=None, description="Quantity, if printed.")
    unit_price: Optional[float] = Field(default=None, description="Price per unit, if printed.")
    amount: Optional[float] = Field(default=None, description="Line total as printed.")


class InvoiceData(BaseModel):
    vendor: Optional[str] = Field(
        default=None, description="Name of the company that ISSUED the invoice (the seller)."
    )
    invoice_number: Optional[str] = Field(
        default=None, description="Invoice number or ID exactly as printed."
    )
    invoice_date: Optional[str] = Field(
        default=None,
        description="Invoice issue date in ISO format YYYY-MM-DD. Null if no date is printed.",
    )
    currency: Optional[str] = Field(
        default=None, description="3-letter currency code such as INR or USD, if clear."
    )
    subtotal: Optional[float] = Field(
        default=None, description="Amount before discount, tax and other charges."
    )
    discount: Optional[float] = Field(
        default=None, description="Total discount as a positive number. Null if none is printed."
    )
    tax: Optional[float] = Field(
        default=None, description="Total tax (GST/VAT/sales tax) as a positive number."
    )
    other_charges: Optional[float] = Field(
        default=None,
        description="Shipping, handling, round-off or other extra charges. Null if none printed.",
    )
    total: Optional[float] = Field(
        default=None, description="Final amount payable, as printed on the invoice."
    )
    line_items: list[LineItem] = Field(
        default_factory=list, description="All line items. Empty list if none are visible."
    )


# Names of the simple fields, in the default export order.
KEY_FIELDS = ["vendor", "invoice_number", "invoice_date", "total"]
MONEY_FIELDS = ["subtotal", "discount", "tax", "other_charges", "total"]
