"""UPI URI generation and payment reference helper services."""

import re
import secrets
import string
import urllib.parse


from typing import Optional


def canonicalize_reference_id(ref: Optional[str]) -> str:
    """Normalize any payment reference into its canonical, delimiter-agnostic representation.

    Strips all underscores, spaces, hyphens, and non-alphanumeric characters,
    and converts to uppercase.

    Examples:
        'ANAND_0830_4Z8R'       -> 'ANAND08304Z8R'
        'ANAND 0830 4Z8R'       -> 'ANAND08304Z8R'
        'anand-0830-4z8r'       -> 'ANAND08304Z8R'
        'ANAND0830K7M9Q2X6B'    -> 'ANAND0830K7M9Q2X6B'
    """
    if not ref:
        return ""
    return re.sub(r"[^A-Za-z0-9]", "", str(ref)).upper()


def generate_reference_id(full_name: str, phone: str) -> str:
    """Generate a readable, separator-free payment reference ID safe for all UPI clients.

    Format: <CLEAN_NAME_PREFIX><PHONE_SUFFIX><9_CHAR_RANDOM_TOKEN>
    Example: ANAND0830K7M9Q2X6B

    Components:
        1. Clean Name: 2-8 uppercase letters of first name (human readability).
        2. Phone Suffix: Last 4 digits of phone number (human readability).
        3. Random Token: 9-character cryptographically secure uppercase alphanumeric string
           (distinguishing identity: 36^9 ≈ 1.02 x 10^14 combinations).
    """
    # 1. Clean uppercase first name prefix (max 8 chars, alpha only)
    first_token = full_name.strip().split()[0] if full_name.strip() else "PAY"
    clean_name = re.sub(r"[^A-Z]", "", first_token.upper())[:8]
    if len(clean_name) < 2:
        clean_name = "PAY"

    # 2. Extract last 4 digits of phone
    clean_phone = re.sub(r"\D", "", phone)
    phone_suffix = clean_phone[-4:] if len(clean_phone) >= 4 else "0000"

    # 3. 9-character cryptographically secure uppercase alphanumeric random token
    chars = string.ascii_uppercase + string.digits
    random_suffix = "".join(secrets.choice(chars) for _ in range(9))

    # Separator-free: immune to UPI apps stripping '_' or replacing with ' '
    return f"{clean_name}{phone_suffix}{random_suffix}"


def build_upi_uri(
    upi_id: str,
    payee_name: str,
    amount_inr: int,
    reference_id: str,
) -> str:
    """Construct a standardized, URL-encoded UPI Intent URI for QR code and deep linking.

    Specification:
        upi://pay?pa={UPI_ID}&pn={PAYEE_NAME}&am={AMOUNT}&cu=INR&tn={REFERENCE_ID}&tr={REFERENCE_ID}
    """
    params = {
        "pa": upi_id.strip(),
        "pn": payee_name.strip(),
        "am": str(int(amount_inr)),
        "cu": "INR",
        "tn": reference_id.strip(),
        "tr": reference_id.strip(),
    }

    # Encode query parameters with %20 for spaces to maximize UPI app compatibility
    query_string = urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
    return f"upi://pay?{query_string}"
