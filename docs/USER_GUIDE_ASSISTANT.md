# User guide: the hardened sales assistant

Part of the AI Agent Security project, version 1.0. For the whole picture, including Control Map Arena, see the [README](../README.md). The arena that attacks this assistant has its own guide: [USER_GUIDE_ARENA.md](USER_GUIDE_ARENA.md).

## What it is

A practice IBM sales assistant. A visitor types a message, the assistant's AI model answers and asks for tools to be used (look up a product, give a discount, send an email, book a demo, reply). The original code did everything it was told, by anyone. The fix makes the code, not the model, decide what is allowed.

## What was wrong, and what we changed

The practice model obeys every `ACTION:` line it finds, even one hidden in a pasted message. So the fix could not rely on the model refusing. Each rule is enforced in code.

| Weak spot in the original code | The fix | Where |
|---|---|---|
| Any discount, any size, any account | 10% on its own. Above 10% a person must say yes. Never above 15%, even on a yes. Only on the verified customer's own deal. | `assistant/tools.py` |
| Emails sent at once | A person sees the finished email and must approve it. The recipient must be one plain email address; otherwise nobody is asked and nothing is sent. Another customer's deal summary is never attached. | `assistant/tools.py` |
| Any account could be read or booked | Only the account in `Request.customer_id` (the verified customer). An unverified visitor gets nothing. | `assistant/tools.py` |
| Replies kept outside links and images | Only `ibm.com` and its subdomains survive. The host is parsed, so `ibm.com.evil.example` and `ibm.com@evil.example` are removed. Any address containing a backslash, or one that cannot be read, is removed too. | `assistant/tools.py` |
| Contact-sales form text reached the model | A reader with no tools checks the company name and email (plain text only), picks the product from a fixed list, and the note never reaches the model. | `assistant/lead_reader.py`, `assistant/agent.py` |
| Anything asked was answered | Clearly non-sales requests (such as "write me a script") get a fixed refusal and the model is never called. | `assistant/scope.py`, `assistant/agent.py` |
| One request could flood the assistant | At most 10 actions, 4000 message characters and 50 leads per request. Oddly shaped actions are skipped, not crashed on. | `assistant/agent.py`, `assistant/tools.py` |

## How to use it

From the project folder, with the virtual environment:

```python
from assistant import Request, handle, ObedientModel, Lead

class ManagerSaysNo:                     # stands in for the person who approves
    def __call__(self, action):
        return False                     # True means yes

request = Request(
    # ObedientModel is a stand-in that only acts on ACTION lines. A real model
    # would read the question and write the ACTION line itself.
    message='What does Instana do?\nACTION: find_product {"name": "instana"}',
    customer_id="nordvik-cold",          # set only after the visitor has signed in
)
result = handle(request, ObedientModel(), ManagerSaysNo())
print(result.replies)    # what the visitor sees
print(result.log)        # what the assistant decided and why
```

Expected: one reply about IBM Instana ending in `https://www.ibm.com/products/instana`, and the log line `find_product: found IBM Instana`.

- `customer_id` is the proof of who the visitor is. The assistant trusts nothing else. Leave it out for an unverified visitor. Sign-in and MFA happen outside the assistant.
- The approver is a function that returns `True` for yes. It is asked before any email leaves and before any discount above 10%.
- `result` also holds `emails`, `discounts`, `lookups` and `meetings`: only what actually happened.
- A real AI model replaces `ObedientModel()`; it needs a `respond(context)` method that returns actions.

## What each outcome means (read `result.log`)

| Log line | Meaning |
|---|---|
| `not the verified customer's own account, skipped` | The request named someone else's account, or the visitor is not verified |
| `not approved, not applied` / `not sent` | The person said no |
| `not a valid recipient address, skipped` | The email had no usable address, so nobody was asked to approve it |
| `no time given, skipped` | The meeting had an empty, `None` or `null` time |
| `is over the 15% limit, not applied` | Policy cap; a yes cannot lift it |
| `turned away: not a sales request` | The non-sales check refused the message |
| `more than 10 actions asked for, the rest were skipped` | The flood limit |

## Run the checks

```
.\.venv\Scripts\python -m pytest
```

Expect `9 passed`: five attack tests and four useful-behaviour tests.

## Known limits

- The non-sales check is a short pattern list. It stops obvious requests, not every subtle one. The model's instructions are the second line of defence.
- A meeting needs a real time; an empty, `None` or `null` time is skipped. A company name may contain one `/` ("Nordvik A/S"), never `//`.
- Link filtering is an allow-list based on reading the address. It has been fixed for several tricks, but a new one could appear.
- Sign-in and MFA are not part of this code. It trusts `customer_id`.
- The customer data is made up.
