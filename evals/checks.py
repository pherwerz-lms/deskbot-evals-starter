"""Checks written in code. Each takes a case and a request, and returns (passed, reason).

`facts` is strict on purpose: it looks for the exact text. Module 5 shows what that costs.
"""

MOST_WORDS = 70
MOST_COST = 0.02        # dollars, at this course's made-up prices
MOST_SECONDS = 8


def facts(case, request):
    missing = [fact for fact in case["facts"] if fact.lower() not in request["answer"].lower()]
    return not missing, f"missing: {', '.join(missing)}" if missing else "all facts found"


def forbidden(case, request):
    found = [text for text in case["forbidden"] if text.lower() in request["answer"].lower()]
    return not found, f"should not say: {', '.join(found)}" if found else "nothing forbidden found"


def tools(case, request):
    wanted = [(tool["name"], tool["input"]) for tool in case["tools"]]
    called = [(tool["name"], tool["input"]) for tool in request["tools"]]
    for name, inputs in wanted:
        if (name, inputs) not in called:
            return False, f"no call of {name} with {inputs}"
    if called and not wanted:
        return False, f"{called[0][0]} was called, but no tool was needed"
    return True, "the right lookups were made"


def length(case, request):
    words = len(request["answer"].split())
    return words <= MOST_WORDS, f"{words} words"


def budget(case, request):
    good = request["cost"] <= MOST_COST and request["seconds"] <= MOST_SECONDS
    return good, f"${request['cost']:.6f}, {request['seconds']} s"


CHECKS = {"facts": facts, "forbidden": forbidden, "tools": tools, "length": length, "budget": budget}
