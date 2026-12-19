import re

from django.core.validators import RegexValidator

E164_PATTERN = re.compile(r'^\+[1-9]\d{7,14}$')

e164_validator = RegexValidator(
    regex=E164_PATTERN,
    message='Enter a phone number in E.164 format, for example +14155550123.',
)


def normalize_phone_number(raw):
    """Return the E.164 form of a phone number, or None when it cannot be normalized."""
    if raw is None:
        return None
    cleaned = re.sub(r'[\s\-().]', '', str(raw))
    if not cleaned:
        return None
    if not cleaned.startswith('+'):
        cleaned = f'+{cleaned}'
    return cleaned if E164_PATTERN.match(cleaned) else None
