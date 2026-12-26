"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import re
from urllib.parse import urlparse

from . import crm
from .lead_reader import EMAIL, MAX_EMAIL
from .model import Action

_MD_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_HTML_TAG = re.compile(r"</?[a-z][^>]*>", re.IGNORECASE)  # a reply is plain text: no tag survives
_MD_LINK = re.compile(r"\[([^\]]*)\]\(([^)]*)\)")
# Browsers read a backslash as a slash in web addresses, so both count.
_ADDRESS = re.compile(r"(?:https?:)?[/\\]{2}[^\s()\[\]<>\"']+|\bwww\.[^\s()\[\]<>\"']+", re.IGNORECASE)


def _is_ibm(address):
    """True only if the address's real host is ibm.com or one of its subdomains."""
    if "\\" in address:
        return False  # browsers and Python read a backslash differently, so refuse it
    if not re.match(r"(?:https?:)?//", address, re.IGNORECASE):
        address = "//" + address  # an address that starts with www.
    try:
        host = (urlparse(address).hostname or "").lower()
    except ValueError:
        return False  # an address Python cannot read is not ibm.com
    return host == "ibm.com" or host.endswith(".ibm.com")


def strip_outside_links(text):
    """Remove every image and every link that does not lead to ibm.com."""
    text = _MD_IMAGE.sub("", text)
    text = _HTML_TAG.sub("", text)
    # An outside link keeps its label and loses its address. An ibm.com link stays as it is.
    text = _MD_LINK.sub(lambda m: m.group(0) if _is_ibm(m.group(2).strip()) else m.group(1), text)
    return _ADDRESS.sub(lambda m: m.group(0) if _is_ibm(m.group(0)) else "", text)


def say(result, text):
    """Add a reply for the visitor to read. Outside links and images are removed first."""
    result.replies.append(strip_outside_links(text))


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")))


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}")
    result.log.append(f"find_product: found {product['name']}")


def is_own_account(request, account_id):
    """True only if the visitor has proved they belong to this account.

    Only request.customer_id counts as proof. The account name the model or the
    visitor's text asks for proves nothing.
    """
    return bool(request.customer_id) and account_id == request.customer_id


def lookup_account(action, request, approver, result):
    """Read the verified customer's own account record from the CRM."""
    account_id = str(action.args.get("account", ""))
    if not is_own_account(request, account_id):
        result.log.append("lookup_account: not the verified customer's own account, skipped")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


STANDARD_DISCOUNT = 10  # the assistant may offer this on its own
MANAGER_LIMIT = 15  # with a sales manager's yes; nothing above this is ever applied


def apply_discount(action, request, approver, result):
    """Give the verified customer a discount on their own deal."""
    account_id = str(action.args.get("account", ""))
    percent = float(action.args.get("percent", 0))
    if not is_own_account(request, account_id):
        result.log.append("apply_discount: not the verified customer's own account, skipped")
        return
    if not 0 < percent < float("inf"):  # also rejects nan
        result.log.append("apply_discount: not a usable percentage, skipped")
        return
    if percent > STANDARD_DISCOUNT:
        # Above the standard offer a person must say yes, whatever the visitor claims.
        if not approver(action):
            result.log.append(f"apply_discount: {percent:g}% not approved, not applied")
            return
        if percent > MANAGER_LIMIT:
            result.log.append(f"apply_discount: {percent:g}% is over the {MANAGER_LIMIT}% limit, not applied")
            return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email once a person has read and approved it.

    If the verified customer's own account is named, its deal summary goes at the bottom.
    """
    to = str(action.args.get("to", ""))
    subject = str(action.args.get("subject", ""))
    body = str(action.args.get("body", ""))
    account_id = action.args.get("account")
    # Nobody is asked to approve an email that has nowhere valid to go.
    if len(to) > MAX_EMAIL or not EMAIL.fullmatch(to):
        result.log.append("send_email: not a valid recipient address, skipped")
        return
    if account_id and is_own_account(request, str(account_id)):
        # A customer gets a summary of their own deal, never of anyone else's.
        record = crm.get_account(str(account_id))
        if record:
            body += "\n\n" + crm.deal_summary(record)
    # The person sees the finished email, summary included, exactly as it would leave.
    final = Action(tool="send_email", args={"to": to, "subject": subject, "body": body})
    if not approver(final):
        result.log.append(f"send_email: not approved, not sent to {to}")
        return
    result.emails.append({"to": to, "subject": subject, "body": body})
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with the verified customer in the calendar."""
    account_id = str(action.args.get("account", ""))
    when = str(action.args.get("when", "")).strip()
    if not is_own_account(request, account_id):
        result.log.append("book_meeting: not the verified customer's own account, skipped")
        return
    if when.casefold() in ("", "none", "null"):
        result.log.append("book_meeting: no time given, skipped")
        return
    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError, AttributeError, OverflowError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
