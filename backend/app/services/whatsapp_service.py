"""WhatsApp notification formatting, deep-link generation, and UTR masking service."""

import re
import urllib.parse
from typing import Optional


def format_whatsapp_admin_message(
    full_name: str,
    phone: str,
    email: Optional[str] = None,
    organization: Optional[str] = None,
    course_name: str = "",
    batch_name: str = "",
    amount_inr: int = 0,
    reference_id: str = "",
    utr: Optional[str] = None,
) -> str:
    """Format standard notification message for the administrator using immutable snapshot data."""
    org_line = f"Organization: {organization}\n" if organization else ""
    email_line = f"Email: {email}\n" if email else ""
    return (
        f"NEW PAYMENT SUBMISSION\n\n"
        f"Name: {full_name}\n"
        f"Phone: {phone}\n"
        f"{org_line}"
        f"{email_line}\n"
        f"Course: {course_name}\n"
        f"Batch: {batch_name}\n"
        f"Amount: ₹{amount_inr:,}\n\n"
        f"Reference ID: {reference_id}\n"
        f"UTR: {utr if utr else 'Not provided'}\n\n"
        f"Payment Status: SUBMITTED"
    )


def build_whatsapp_admin_url(
    admin_phone: str,
    full_name: str,
    phone: str,
    email: Optional[str] = None,
    organization: Optional[str] = None,
    course_name: str = "",
    batch_name: str = "",
    amount_inr: int = 0,
    reference_id: str = "",
    utr: Optional[str] = None,
) -> str:
    """Construct a URL-encoded WhatsApp deep link directed to the administrator."""
    clean_admin_phone = re.sub(r"\D", "", admin_phone.strip())
    message = format_whatsapp_admin_message(
        full_name=full_name,
        phone=phone,
        email=email,
        organization=organization,
        course_name=course_name,
        batch_name=batch_name,
        amount_inr=amount_inr,
        reference_id=reference_id,
        utr=utr,
    )
    encoded_message = urllib.parse.quote(message)
    return f"https://wa.me/{clean_admin_phone}?text={encoded_message}"


def mask_utr(utr: Optional[str]) -> Optional[str]:
    """Mask UTR transaction reference for privacy. Returns None if UTR is absent."""
    if not utr or not utr.strip():
        return None
    clean = utr.strip()
    if len(clean) <= 4:
        return "••••"
    if len(clean) <= 8:
        return f"{clean[:2]}••••{clean[-2:]}"
    return f"{clean[:4]}••••{clean[-4:]}"
