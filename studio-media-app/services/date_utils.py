from datetime import datetime


def parse_timestamp(raw_value: str | None) -> datetime | None:
    if not raw_value:
        return None
    cleaned = raw_value.strip().replace("T", " ")
    if not cleaned:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(cleaned, fmt)
        except ValueError:
            continue
    raise ValueError(f"Format dată/oră invalid: '{cleaned}'. Folosește YYYY-MM-DD HH:MM.")


def format_timestamp(value) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        # Editarea unui status nu trebuie să trunchieze ora înregistrată în Oracle.
        if value.microsecond:
            return value.strftime("%Y-%m-%d %H:%M:%S.%f")
        return value.strftime("%Y-%m-%d %H:%M:%S" if value.second else "%Y-%m-%d %H:%M")
    return str(value)
