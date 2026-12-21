from decimal import ROUND_HALF_UP, Decimal

SYMBOLS = {"USD": "$", "EUR": "€", "GBP": "£", "INR": "₹", "JPY": "¥"}


def format_amount(amount, currency: str, precision: int = 2) -> str:
    value = Decimal(str(amount)).quantize(Decimal(1).scaleb(-precision), ROUND_HALF_UP)
    symbol = SYMBOLS.get(currency)
    return f"{symbol}{value:,}" if symbol else f"{value:,} {currency}"
