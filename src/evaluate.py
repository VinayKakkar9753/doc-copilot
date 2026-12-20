"""Step 3: test the copilot against known questions and expected answers.

Each test in eval/questions.json says which words the answer MUST contain, which it
must NOT contain, and whether the right answer is "not found". The script asks every
question, checks the answer, and prints a pass/fail score. Run it after every change
to the documents or the prompt, and before every demo.

Run:  python src/evaluate.py
      python src/evaluate.py --file eval/council_questions.json
"""
import argparse
import csv
import json
import re

from ask import NOT_FOUND, ask
from common import ROOT


def check(test, answer):
    """Returns a list of problems; an empty list means the test passed."""
    text = answer.lower()
    problems = []
    not_found = NOT_FOUND.lower().rstrip(".") in text
    if test.get("expect_not_found"):
        if not not_found:
            problems.append("should have said it couldn't find the answer")
        return problems
    if not_found:
        problems.append("said not found, but the answer is in the documents")
    for phrase in test.get("must_include", []):
        options = [p.strip().lower() for p in phrase.split("|")]  # "a|b" = either is fine
        if not any(o in text for o in options):
            problems.append(f"missing: {phrase}")
    for phrase in test.get("must_not_include", []):
        if phrase.lower() in text:
            problems.append(f"should not say: {phrase}")
    if not re.search(r"\[\d+\]", answer):
        problems.append("no citation")
    return problems


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", default=str(ROOT / "eval" / "questions.json"))
    args = parser.parse_args()
    tests = json.loads(open(args.file, encoding="utf-8").read())

    rows, passed = [], 0
    for n, test in enumerate(tests, start=1):
        answer, _ = ask(test["question"])
        problems = check(test, answer)
        passed += not problems
        status = "PASS" if not problems else "FAIL"
        print(f"{status}  {n}. {test['question']}")
        for p in problems:
            print(f"        - {p}")
        rows.append({"question": test["question"], "result": status,
                     "problems": "; ".join(problems), "answer": answer})

    score = 100 * passed / len(tests)
    print(f"\nScore: {passed}/{len(tests)} passed ({score:.0f}%)")
    out = ROOT / "eval_report.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Full answers saved to {out.name}")


if __name__ == "__main__":
    main()
