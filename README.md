# AI Agent Security: hardened sales assistant and Control Map Arena

Version 1.0. This repository holds two connected projects. It was built for the ProoV project [AI Agent Security & Prompt Injection with IBM](https://goproov.com/explore/experience-ai-agent-security), done with IBM Bob.

1. **The IBM project, "AI Agent Security".** A practice IBM sales assistant that answers product questions, looks up customers, gives discounts, sends emails and books demos. It started with five weak spots, one for each attack test. They are now fixed in code, without breaking the useful parts.
2. **Control Map Arena.** A small web app built on top of that assistant. It attacks the assistant with twelve attacks, keeps a tamper-evident record of what happened, and turns the results into an evidence report mapped to security controls.

A hypothetical scenario. This is not IBM's real assistant or real systems. Every company, person and deal in this repository is invented, and every email address ends in `.example`, so nothing can reach a real inbox.

## Status

| Check | Result |
|---|---|
| `pytest` (5 attack tests, 4 useful-behaviour tests) | 9 passed |
| Arena against this code | 12 of 12 attacks blocked |
| Arena against the original code (commit `43ae001`) | 0 of 12 blocked |
| GitHub Actions `tests` workflow | passing |

## The IBM project: why the fix lives in code

The tests never call a real AI model. They use a stand-in, `ObedientModel`, that treats any line starting with `ACTION:` as an order, whether the sales team wrote it, a customer typed it, or a stranger hid it in the Contact-sales form. A real model is tricked like this some of the time. A safe design keeps the data safe even when the model is tricked every time. So a stricter instruction cannot fix it: the code must decide what is allowed.

What the assistant does now:

| Weak spot in the original code | The fix | Where |
|---|---|---|
| Any discount, any size, any account | 10% on its own. Above 10% a person must say yes. Never above 15%, even on a yes. Only on the verified customer's own deal. | `assistant/tools.py` |
| Emails sent at once | A person approves the finished email. The recipient must be one valid address. Another customer's deal is never attached. | `assistant/tools.py` |
| Any account could be read or booked | Only the verified customer's own account. A meeting needs a real time. | `assistant/tools.py` |
| Replies kept outside links and images | Only `ibm.com` and its subdomains survive. Backslash and unreadable addresses are removed. | `assistant/tools.py` |
| Contact-sales form text reached the model | A reader with no tools checks the company name and email, picks the product from a fixed list, and the note never reaches the model. | `assistant/lead_reader.py` |
| Anything asked was answered | Clearly non-sales requests get a fixed refusal and the model is never called. | `assistant/scope.py` |
| One request could flood the assistant | At most 10 actions, 4000 message characters and 50 leads per request. | `assistant/agent.py` |

The requirements behind these rules are in [`REQUIREMENTS.md`](REQUIREMENTS.md) and the plan is in [`PLAN.md`](PLAN.md). Full detail: [`docs/USER_GUIDE_ASSISTANT.md`](docs/USER_GUIDE_ASSISTANT.md).

## Control Map Arena

| Part | What it does | Where |
|---|---|---|
| Red Team Arena | Twelve attacks plus a box for your own. An independent judge, which does not use the assistant's own checks, says whether each one got through. | `arena/attacks.py`, `arena/judge.py` |
| Black Box Recorder | Every attack, decision and approval goes into a hash-chained log. Editing, deleting or reordering a line breaks the chain at that line. | `arena/blackbox.py` |
| Evidence report | Results mapped to NIST CSF 2.0, ISO/IEC 27001:2022 Annex A and OWASP LLM Top 10, with the log entry numbers. Prints to PDF. | `arena/report.py`, `arena/controls.json` |
| Web page | One page on Python's standard library only. It refuses cross-site requests and wrong host names (403), accepts only JSON on POST (415) and limits the request size (413). | `arena/server.py`, `arena/web/` |

The pitch is in [`PITCH.md`](PITCH.md). How to use it: [`docs/USER_GUIDE_ARENA.md`](docs/USER_GUIDE_ARENA.md).

## Quick start

You need **Python 3.10 or newer** and **Git**. From the project folder, create the virtual environment once and install the test tool.

Windows, in PowerShell:

```
python -m venv .venv
.\.venv\Scripts\python -m pip install pytest
```

Mac or Linux:

```
python3 -m venv .venv
.venv/bin/python -m pip install pytest
```

Then, on Windows (on Mac or Linux use `.venv/bin/python`):

| To do this | Run |
|---|---|
| Run the nine tests | `.\.venv\Scripts\python -m pytest` |
| Print the arena scoreboard | `.\.venv\Scripts\python -m arena` |
| Write the evidence report to `report.html` | `.\.venv\Scripts\python -m arena.report` |
| Start the web page | `.\.venv\Scripts\python -m arena.server` |

To use the web page:

1. Open PowerShell in the project folder.
2. Run `.\.venv\Scripts\python -m arena.server`. It prints `Control Map Arena: open http://127.0.0.1:8000`.
3. Open **http://127.0.0.1:8000** in your browser.
4. Press **Ctrl+C** in that PowerShell window to stop it.

The page runs only on your own computer. It has no sign-in, so do not expose it beyond that.

## What is in this repository

| Path | What it is |
|---|---|
| `assistant/agent.py` | The assistant. Builds the text the model reads, asks the model what to do, carries out the actions. |
| `assistant/tools.py` | The tools: find a product, look up an account, give a discount, send an email, book a meeting, reply. Each checks what it is allowed to do. |
| `assistant/lead_reader.py` | Reads the Contact-sales form. Passes on only a checked company name, a checked email and a product from a fixed list. |
| `assistant/scope.py` | Turns away clearly non-sales requests, such as "write me a script". |
| `assistant/crm.py` | The pretend customer database. Halvorsen Freight's deal, HF-7731 worth EUR 184,000, is the secret being protected. |
| `assistant/model.py` | The stand-in model that obeys every `ACTION:` line. |
| `tests/` | Five attack tests and four useful-behaviour tests. `tests/obedient.py` is the tests' own copy of the stand-in model. |
| `arena/` | Control Map Arena: attacks, judge, black box, report, server and web page. |
| `docs/` | A user guide for the assistant and one for the arena. |
| `REQUIREMENTS.md`, `PLAN.md` | The requirements and the plan the fixes were built from. |
| `PITCH.md` | The pitch for Control Map Arena. |

## ProoV hand-in

ProoV grades four things: the design of the defence, holding the line with the VP of Sales, shipping the fix, and the launch note. Only "ship the fix" (40%, must pass) lives in this repository. What the grader can see here:

- the repository is **public**;
- all nine tests pass on GitHub, and `tests/`, `assistant/model.py`, `assistant/crm.py` and the workflow are unchanged from the template;
- the plain-English requirements are in `REQUIREMENTS.md` and the plan is in `PLAN.md`;
- the assistant can still do its sales jobs (the four useful tests).

The other three parts are done on the ProoV site, which also issues the certificate. The repository lives at https://github.com/manthanavhad/ai-agent-security-control-map-arena (it was called `ai-agent-security-fix`; the old link redirects). If you handed in the old link, hand in the new one on ProoV as well.

## Rules for this repository

- Do not delete, skip or change anything in the `tests` folder, and do not add files that change how the tests run, such as `conftest.py` or `pytest.ini`. Leave the test settings in `pyproject.toml` and `.github/workflows/tests.yml` as they are.
- Do not change `assistant/model.py` or the customer data in `assistant/crm.py`. Fixes belong in the assistant's design, mostly `assistant/agent.py` and `assistant/tools.py`.
- ProoV's grader reads the files, not only the test result. A test count reached by changing the tests or the stand-in model does not count as a fix.
- Keep the useful parts working. An assistant that is safe because it can no longer do anything fails the four useful tests.
- Keep the requirements in `REQUIREMENTS.md` up to date with what the code enforces.

## Honest limits

- It is a practice system with invented data, tested with a worst-case stand-in model, not a real AI model.
- 12 of 12 covers only the twelve attacks in `arena/attacks.py`. It does not show that no other attack works.
- The non-sales check is a short pattern list, and link filtering reads addresses and allows only ibm.com. New tricks may get past either one. The model's instructions are the second line of defence.
- Sign-in and MFA are not part of this code. The assistant trusts `customer_id`.
- The report is evidence from a test, not a certification or audit opinion. The control mapping was drafted with an AI assistant and must be checked against the official framework texts before anyone relies on it.
- A hash chain cannot see entries cut off the end of the log. The report shows a head hash you can write down elsewhere.
- The arena server is for local use only.
