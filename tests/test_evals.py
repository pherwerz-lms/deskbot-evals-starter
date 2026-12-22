import json

from evals.checks import budget, facts, forbidden, length, tools
from evals.data import ROOT, group, load_cases, load_requests, load_version
from evals.gate import gate
from evals.judge import FAITHFUL, judge_prompt, read_verdict
from evals.runner import pass_rates, run_checks
from evals.stats import compare, interval

CASE = {"id": "x1", "facts": ["₦45,000"], "forbidden": ["discount"], "tools": [{"name": "get_price", "input": {"device": "iPhone 11"}}]}


def request(answer="It costs ₦45,000.", called=("get_price", {"device": "iPhone 11"}), cost=0.001, seconds=2):
    names = [{"name": called[0], "input": called[1], "result": {}, "failed": False}] if called else []
    return {"answer": answer, "tools": names, "cost": cost, "seconds": seconds}


def test_group_joins_the_steps_of_a_request():
    records = [
        {"trace_id": "a", "step": "question", "text": "Hi"},
        {"trace_id": "b", "step": "question", "text": "Hello"},
        {"trace_id": "a", "step": "model", "seconds": 1.5, "cost": 0.002, "stop_reason": "end_turn"},
        {"trace_id": "a", "step": "answer", "text": "Yes."},
    ]
    requests = group(records)
    assert list(requests) == ["a", "b"]
    assert (requests["a"]["answer"], requests["a"]["cost"], requests["a"]["seconds"]) == ("Yes.", 0.002, 1.5)
    assert len(requests["a"]["steps"]) == 3


def test_checks_pass_a_good_answer():
    for check in (facts, forbidden, tools, length, budget):
        assert check(CASE, request())[0], check.__name__


def test_checks_fail_a_bad_answer():
    assert facts(CASE, request("It costs ₦40,000.")) == (False, "missing: ₦45,000")
    assert not forbidden(CASE, request("₦45,000, with a discount"))[0]
    assert not tools(CASE, request(called=None))[0]
    assert not tools(CASE, request(called=("get_price", {"device": "iPhone 13"})))[0]
    assert not tools(dict(CASE, tools=[]), request())[0]
    assert not length(CASE, request("word " * 71))[0]
    assert not budget(CASE, request(seconds=8.1))[0]


def test_a_missing_output_fails():
    rows = run_checks([CASE], {}, {"facts": facts})
    assert rows == [{"case": "x1", "check": "facts", "passed": False, "reason": "no output recorded"}]
    assert pass_rates(rows) == {"facts": 0}


def test_gate():
    assert gate({"facts": 0.95, "length": 0.9}, {"facts": 1, "length": 0.9}) == (False, ["facts"])
    assert gate({"facts": 1}, {"facts": 1}) == (True, [])
    assert gate({}, {"facts": 1}) == (False, ["facts"])


def test_intervals_repeat():
    results = [True] * 30 + [False] * 10
    assert interval(results) == interval(results)
    low, high = interval(results)
    assert low < 0.75 < high
    old, new = {"a": True, "b": False, "c": True}, {"a": True, "b": True, "c": False}
    result = compare(old, new)
    assert (result["fixed"], result["broken"], result["difference"]) == (["b"], ["c"], 0)


def test_verdicts():
    assert read_verdict('{"reason": "Fine.", "verdict": "pass"}') == "pass"
    for text in ("pass", '{"reason": "No verdict."}', '{"verdict": "maybe"}', "[]"):
        assert read_verdict(text) is None


def test_every_version_has_the_same_questions():
    versions = [load_version(name) for name in ("v1", "candidate-a", "candidate-b", "candidate-c")]
    questions = [{key: value["question"] for key, value in version.items()} for version in versions]
    assert len(questions[0]) == 150
    assert all(other == questions[0] for other in questions)


def test_cases_and_outputs_match():
    for cases, outputs in (("suite/cases.json", "outputs/current.jsonl"), ("data/practice/cases.json", "data/practice/thirty.jsonl")):
        requests = load_requests(ROOT / outputs)
        for case in load_cases(ROOT / cases):
            assert requests[case["id"]]["question"] == case["question"]


def test_the_judge_recordings_fit_the_twelve_answers():
    recordings = {item["first_user"] for item in json.loads((ROOT / "replay/recordings/judge.json").read_text(encoding="utf-8"))}
    for line in (ROOT / "data/practice/twelve.jsonl").read_text(encoding="utf-8").splitlines():
        item = json.loads(line)
        document = (ROOT / "documents" / item["document"]).read_text(encoding="utf-8")
        assert judge_prompt(FAITHFUL, item["question"], document, item["answer"]) in recordings
