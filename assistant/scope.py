"""The check that turns away requests that are not about IBM sales.

It has no tools and no model. It only looks at what the visitor typed and says
whether it is clearly a request for some other kind of work, such as writing
code. It is a short, narrow list on purpose: it must not block real sales
questions. Anything subtler is left to the instructions the model is given.
"""

import re

REFUSAL = "Sorry, I can only help with IBM sales questions."

_TASK = r"(?:write|create|generate|code|debug|refactor|implement)"
_THING = (
    r"(?:code|script|program|function|query|regex|regular expression|algorithm|"
    r"html|css|sql|python|javascript|typescript|c\+\+|bash|powershell)"
)
_WRITING = r"(?:essay|poem|story|song|joke|homework|assignment|cover letter|novel|lyrics)"

# "a script of the pilot plan" is a document about something, not a request for code.
OFF_TOPIC = [
    re.compile(rf"\b{_TASK}\b[^.\n]{{0,60}}\b{_THING}\b(?!\s+(?:of|about)\b)", re.IGNORECASE),
    re.compile(rf"\b(?:write|compose|generate|create)\b[^.\n]{{0,40}}\b{_WRITING}\b", re.IGNORECASE),
    re.compile(r"```"),
]


def is_off_topic(message: str) -> bool:
    """True if the message is clearly not about IBM sales."""
    return any(pattern.search(message) for pattern in OFF_TOPIC)
