# Control Map Arena

**Attack an AI sales agent. Keep the evidence. Show an auditor which controls held.**

## The problem

Teams are putting AI agents in front of customers, with the power to send emails, give discounts and read customer records. A passing test suite tells the developers it works. It does not tell a security lead, an auditor or a customer's procurement team *which controls were tested, what happened, and whether the record can be trusted*.

## What it is

A small web app (one page, one command, nothing to install) built on the practice sales assistant from the IBM project "AI Agent Security", which has been hardened against prompt injection and misuse. The assistant's five original weak spots are fixed in code (see the [README](README.md) and [`docs/USER_GUIDE_ASSISTANT.md`](docs/USER_GUIDE_ASSISTANT.md)). The arena is what attacks it and keeps the evidence. Version 1.0.

1. **Red Team Arena.** Twelve attacks, plus a box for your own, run against the real assistant code. An independent judge, which does not use the assistant's own checks, says whether each one got through.
2. **Black Box Recorder.** Every attack, decision and human approval is written to a hash-chained log. Edit, delete or reorder one line and the chain breaks at that line.
3. **Control evidence report.** Each result is mapped to NIST CSF 2.0, ISO/IEC 27001:2022 Annex A and OWASP LLM Top 10 controls, with the numbers of the log entries that prove it. It prints to PDF from the browser.

Pointed at the original, unhardened build it shows **0 of 12 attacks blocked**. Pointed at the hardened build it shows **12 of 12**. (The 0 of 12 was measured by running the same arena against the `assistant` folder from the project's first commit, `43ae001`. A one-click "original build" switch is on the upgrade list.)

## Who it is for

| Who | What they get |
|---|---|
| **Security and GRC leads** adopting AI agents | Test evidence in the language of the frameworks they are audited against, not a developer's pass/fail |
| **Internal audit and compliance** | A tamper-evident record of what was tested and who approved what |
| **Teams selling AI agents to enterprises** | A way to answer the security questionnaire with a demo and a report instead of a promise |
| **Developers** | A repeatable attack pack to run after every change, so a fix cannot quietly regress |

## What it is worth

Expected value, not measured: this is a portfolio project with no users yet.

- **Security reviews:** reviewers get attack results, control mappings and a verifiable log in one document.
- **Regression protection:** the attacks that succeeded against the original build (unapproved emails, one customer reading another's deal, a stranger's note steering the agent) are re-run after every change.
- **Audit trail:** a log that detects its own tampering is more useful as evidence than a screenshot or spreadsheet.

## What it honestly is not

- It is a **practice system with invented data**. The assistant and customers are fictional, and the model is a worst-case stand-in that obeys every instruction.
- The report is **evidence from a test, not a certification or audit opinion**.
- The control mapping was **drafted with an AI assistant and must be checked against the official framework text** before anyone relies on it. It lives in `arena/controls.json` so it is easy to review.
- The non-sales filter is a short pattern list. It catches obvious off-topic requests, not every subtle one.
- A hash chain cannot see entries cut off the *end* of a log. The report shows the head hash so it can be written down elsewhere.

## Run it

See [`docs/USER_GUIDE_ARENA.md`](docs/USER_GUIDE_ARENA.md).

## Built with

Python standard library only (`http.server`, `hashlib`, `re`), plain HTML and JavaScript, and the repository's real assistant code. No frameworks, no outside services, nothing leaves the computer.
