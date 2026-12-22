# Recorded data

**All of this was written for the course.** The tool results come from running the tools in `deskbot/tools.py`. The questions, answers, token counts, times and costs are made up, and no real model or customer is behind them. Costs use made-up prices of $1 per million input tokens and $5 per million output tokens.

| File | What it holds |
| --- | --- |
| `v1.jsonl` | Version 1, which customers use today: 150 requests, `q001` to `q150` |
| `candidate-a.jsonl`, `candidate-b.jsonl`, `candidate-c.jsonl` | The same 150 questions answered by three candidate versions |
| `practice/` | Smaller sets for the practice quizzes |

Each line is one step of one request:

| `step` | Other fields |
| --- | --- |
| `question` | `text` |
| `model` | `seconds`, `cost`, `input_tokens`, `output_tokens`, `stop_reason` |
| `tool` | `name`, `input`, `result`, `failed`, `seconds` |
| `answer` | `text` |

## What the team wrote about each candidate

- **Candidate A.** "The prompt is a quarter shorter: we send a summary of the documents instead of the full text. It is much better at phones that are not on the price list, and it answers both halves of a question more often."
- **Candidate B.** "Same documents, clearer rules: use a tool for every price, answer every part, copy times from the price list exactly."
- **Candidate C.** "A shorter prompt and fewer tool calls. It is about a third faster, and over 40 percent cheaper."

These notes are honest, but they are not complete. Nobody read all the answers.
