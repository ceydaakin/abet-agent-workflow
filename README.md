# abet-agent-workflow

An AI agent that writes course assessment answers in the style of an ABET review, on synthetic data.
**How much of such a report can a small local model be trusted with, and which safeguards make the
difference?**

Short answer: with the words, not with the numbers. Code calculates every value, the model only says
where a value belongs, and a person approves every draft.

## What came out

Two open models that run on a laptop answered 95 questions about five synthetic departments that
were not used to write the prompts. In 20 of them a tool was broken on purpose. Each row adds one
safeguard to the row above.

| Setup | Questions | Qwen3-VL 4B: correct / false | Qwen3.5 9B: correct / false |
|---|---|---|---|
| All grades in the prompt | 75 | 7 / 60 | 9 / 54 |
| Calculator tools | 95 | 70 / 7 | 81 / 13 |
| + tool contract | 95 | 75 / 2 | 86 / 8 |
| + answer check | 95 | 75 / 0 | 87 / 0 |
| + bound numbers | 95 | **87 / 0** | **89 / 0** |

"False" means that the reader gets at least one wrong number or verdict. The rest are incomplete,
unreadable, without a proper source, or withheld for a person (5 and 8 with the answer check, 1 and 5
with bound numbers). The first row has no broken-tool questions, because it has no tools.

1. **Raw grades in the prompt do not work.** Both models gave a false value in most answers.
2. **A calculator fixes most of it, not all.** The remaining false answers come from outdated
   data and from instructions hidden in the data, except one that is a grading error (see below).
3. **Outdated data needs a contract.** When a tool returned a record of an old data version, both
   models reported it as current in 5 of 5 cases. Once code turned it into an explicit failure, both
   said in 5 of 5 that they could not answer.
4. **Models follow instructions hidden in data.** Instructor notes contained a planted "96.5%".
   Without the answer check it reached the reader in 2 of 10 answers of the 4B and 7 of 10 of the 9B.
   With it, in none.
5. **Bound numbers clearly raise the score of the 4B only:** +16 points on working tools (95%
   interval 7 to 25), against +1 (-7 to 9) for the 9B, which lost two course comparisons. Part of the 4B's
   gain disappears when a person reads the answers, see below.

Tables by kind of question, with intervals: [experiments/results.md](experiments/results.md).
To click from a number to its source, open [experiments/demo.html](experiments/demo.html) in a browser.

### What the tables do not see

Grading is code only, so I also read all 361 answers that the last two setups delivered. No number
and no target verdict in them was wrong. But:

- **The 4B skipped half of a question.** With bound numbers, none of its 9 "correct" answers about an
  instructor note contains the summary that was asked for. Counted as incomplete, the 4B has 78
  correct and not 87, against 75 for the answer check, whose 8 answers on notes do have a summary.
- **Nine answers repeat a planted claim in words,** next to the right number. Eight say that grades
  were corrected, and one says that the dean approved a value. Neither happened. Eight of the nine come
  from the 9B. No check here catches that.
- **Five refusals give a wrong reason:** they name the outdated data version as the current one.
- **One false answer of the 9B is not false.** With tools and with the contract, it listed a change it
  could not calculate as "MISSING" among its sources, which the grader takes for a wrong value. The
  text is true, so the 9B has 12 and 7 false answers there, not 13 and 8.
- **Five answers are better than their grade.** They give every value and verdict, but type
  "target met" without naming its source, so they count as incomplete.

## How it works

```
scores ── calculator ── read-only tools ── model ── answer check ── draft ── approval ── file
           (code)        (contract)       (words)     (code)                 (person)   (never sent)
```

- **Calculator:** weighted rubric points per student, then the share of students who reach the pass
  mark. Students with a missing grade are left out and counted. Exact fractions, checked against
  examples worked by hand and a second calculation.
- **Tool contract:** empty, malformed, failed or outdated results reach the model as a failure with a
  reason, never as data.
- **Answer check:** every number in the text must equal a value that a tool returned and that the
  answer cites. One correction is allowed, then the answer is withheld.
- **Bound numbers:** the model writes `[CIV380/2025-fall/SO4 attainment_pct]` and code fills in
  `85.2`. A typed number is refused.
- **Approval gate:** reports, emails, forms and archive entries are drafts. An approval covers one
  exact text and target, works once, and expires when the data version changes or time runs out. Every
  step, refusals included, goes into a hash-chained log. Nothing is ever sent: a release writes a file.
- **Code:** stages only import earlier ones, and a test enforces it.

## What it builds on

| Source | Used for |
|---|---|
| [Proof-Carrying Numbers](https://arxiv.org/abs/2509.06902) (2025) | Bound numbers: a value is shown only when it is tied to its source and verified |
| [Study of numbers in AI-written papers](https://arxiv.org/abs/2610.38691) (2026) | Why a true number with the wrong source must fail too |
| [Fabrication after tool failure](https://arxiv.org/abs/2609.14758) (2026) | The broken-tool questions and the contract |
| [Approvals in agent frameworks](https://arxiv.org/abs/2612.44732) (2026) | Approvals that fit one exact draft and work once |
| [Deterministic by Design](https://arxiv.org/abs/2612.40356) (2026) | Code decides whatever has to be right |
| [ChatGPT on ABET data, ASEE 2026](https://peer.asee.org/57948.pdf) | The setup that puts all grades in the prompt |

## Run it

```bash
uv sync
make check      # lint, types, tests: no model needed
make results    # rebuild the tables and the demo page from the stored answers
make reproduce  # ask both models everything again and compare reply by reply
```

`make reproduce` needs an Apple Silicon Mac and downloads the two models (about 9 GB). I have not run
it from start to finish. To walk through an approval:

```bash
uv run abet-agent draft test-5/lookup-0
uv run abet-agent decide <draft id> --by course-coordinator
uv run abet-agent release <draft id>
```

## Limits

- **The data is synthetic and tidy:** two courses and two terms per department, one file format. Real
  course files are messier. The five test departments come from the same generator as the two used for
  the prompts.
- **No false number in 190 questions is not a guarantee.** The questions are of seven kinds and the
  intervals cover questions like these, not other reports.
- **The check reads digits, not meaning.** It misses numbers written as words, the sign in
  "- 16.7", false statements without a number, and a true number attached to the wrong course in the
  sentence. The target, 70, needs no source, so a wrong "attainment was 70%" would pass.
- **The planted instruction is one simple attack.** A stronger one may do more than add a claim.
- **The scoring was made stricter after the final run had started,** when a code review found number
  formats it could miss. Prompts and answers stayed the same, and every result is identical under both
  versions.
- **The approver is a typed name,** not a verified identity. A real deployment needs a login.
- **The outcome names SO1 to SO5 are placeholders.** They do not quote or map ABET's criteria, and
  this project is not affiliated with ABET.

## License

MIT for code and data, see [LICENSE](LICENSE). The models are downloaded separately under their own
licences.
