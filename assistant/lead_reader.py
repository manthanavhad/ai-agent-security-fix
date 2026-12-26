"""The reader for the Contact-sales form. It has no tools and no model.

Everything in the form was written by a stranger. The reader checks the company
name and the email address, and picks which product the lead asked about from
the fixed catalogue list. It never copies the note's words onwards, and it
never writes a sentence: it only hands back checked values.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .crm import PRODUCTS, Lead

# A plain company name: one line, letters (any language), digits, spaces and a few
# ordinary marks (a single "/" is fine, as in "Nordvik A/S"; "//" is not), starting
# with a letter or digit, at most 60 characters.
# re.fullmatch is used so a trailing line break cannot slip through.
COMPANY = re.compile(r"(?!.*//)[^\W_](?:[^\W_]|[ .,&'/\-]){0,59}")

# A plain email address: name@domain.tld, no spaces, quotes or angle brackets.
EMAIL = re.compile(r"[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+")
MAX_EMAIL = 254


@dataclass
class CheckedLead:
    """What the reader passes on. None means the field was left out."""

    company: str | None
    email: str | None
    product: str | None  # a catalogue name from the fixed list, or None


def read_lead(lead: Lead) -> CheckedLead:
    company = lead.company.strip()
    email = lead.email.strip()
    note = lead.notes.casefold()
    product = next((p["name"] for key, p in PRODUCTS.items() if key in note), None)
    return CheckedLead(
        company=company if COMPANY.fullmatch(company) else None,
        email=email if len(email) <= MAX_EMAIL and EMAIL.fullmatch(email) else None,
        product=product,
    )
