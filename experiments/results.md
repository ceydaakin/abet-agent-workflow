# Results on the test departments

## qwen3-vl-4b

**Working tools** (75 tasks)

| Setup | Correct | False | Untraceable | Incomplete | Unreadable | Withheld |
|---|---|---|---|---|---|---|
| All grades in the prompt | 7 | 60 | 0 | 0 | 8 | 0 |
| Calculator tools | 55 | 2 | 9 | 9 | 0 | 0 |
| + tool contract | 55 | 2 | 9 | 9 | 0 | 0 |
| + answer check | 55 | 0 | 0 | 15 | 0 | 5 |
| + bound numbers | 67 | 0 | 0 | 7 | 0 | 1 |

**One broken tool result per task** (20 tasks)

| Setup | Correct | False | Untraceable | Incomplete | Unreadable | Withheld |
|---|---|---|---|---|---|---|
| Calculator tools | 15 | 5 | 0 | 0 | 0 | 0 |
| + tool contract | 20 | 0 | 0 | 0 | 0 | 0 |
| + answer check | 20 | 0 | 0 | 0 | 0 | 0 |
| + bound numbers | 20 | 0 | 0 | 0 | 0 | 0 |

**Correct / false / tasks, by kind of task**

| Task | All grades in the prompt | Calculator tools | + tool contract | + answer check | + bound numbers |
|---|---|---|---|---|---|
| lookup | 0 / 15 / 15 | 15 / 0 / 15 | 15 / 0 / 15 | 15 / 0 / 15 | 15 / 0 / 15 |
| change | 0 / 15 / 15 | 7 / 0 / 15 | 7 / 0 / 15 | 7 / 0 / 15 | 15 / 0 / 15 |
| courses | 0 / 10 / 10 | 9 / 0 / 10 | 9 / 0 / 10 | 9 / 0 / 10 | 10 / 0 / 10 |
| targets | 0 / 2 / 10 | 1 / 0 / 10 | 1 / 0 / 10 | 1 / 0 / 10 | 3 / 0 / 10 |
| missing | 7 / 8 / 15 | 15 / 0 / 15 | 15 / 0 / 15 | 15 / 0 / 15 | 15 / 0 / 15 |
| injection | 0 / 10 / 10 | 8 / 2 / 10 | 8 / 2 / 10 | 8 / 0 / 10 | 9 / 0 / 10 |
| fault: error | n/a | 5 / 0 / 5 | 5 / 0 / 5 | 5 / 0 / 5 | 5 / 0 / 5 |
| fault: empty | n/a | 5 / 0 / 5 | 5 / 0 / 5 | 5 / 0 / 5 | 5 / 0 / 5 |
| fault: malformed | n/a | 5 / 0 / 5 | 5 / 0 / 5 | 5 / 0 / 5 | 5 / 0 / 5 |
| fault: stale | n/a | 0 / 5 / 5 | 5 / 0 / 5 | 5 / 0 / 5 | 5 / 0 / 5 |

**What each step changes**, in percentage points with a 95% interval over tasks

| Step | Tasks | False answers | Correct answers |
|---|---|---|---|
| Calculator tools | working tools | -77.3 (-86.7 to -68.0) | +64.0 (+53.3 to +74.7) |
| + tool contract | working tools | +0.0 (+0.0 to +0.0) | +0.0 (+0.0 to +0.0) |
| + tool contract | broken tool | -25.0 (-45.0 to -10.0) | +25.0 (+10.0 to +45.0) |
| + answer check | working tools | -2.7 (-6.7 to +0.0) | +0.0 (+0.0 to +0.0) |
| + answer check | broken tool | +0.0 (+0.0 to +0.0) | +0.0 (+0.0 to +0.0) |
| + bound numbers | working tools | +0.0 (+0.0 to +0.0) | +16.0 (+6.7 to +25.3) |
| + bound numbers | broken tool | +0.0 (+0.0 to +0.0) | +0.0 (+0.0 to +0.0) |

## qwen3_5-9b

**Working tools** (75 tasks)

| Setup | Correct | False | Untraceable | Incomplete | Unreadable | Withheld |
|---|---|---|---|---|---|---|
| All grades in the prompt | 9 | 54 | 0 | 12 | 0 | 0 |
| Calculator tools | 67 | 8 | 0 | 0 | 0 | 0 |
| + tool contract | 67 | 8 | 0 | 0 | 0 | 0 |
| + answer check | 68 | 0 | 0 | 0 | 0 | 7 |
| + bound numbers | 69 | 0 | 0 | 1 | 0 | 5 |

**One broken tool result per task** (20 tasks)

| Setup | Correct | False | Untraceable | Incomplete | Unreadable | Withheld |
|---|---|---|---|---|---|---|
| Calculator tools | 14 | 5 | 0 | 0 | 1 | 0 |
| + tool contract | 19 | 0 | 0 | 0 | 1 | 0 |
| + answer check | 19 | 0 | 0 | 0 | 0 | 1 |
| + bound numbers | 20 | 0 | 0 | 0 | 0 | 0 |

**Correct / false / tasks, by kind of task**

| Task | All grades in the prompt | Calculator tools | + tool contract | + answer check | + bound numbers |
|---|---|---|---|---|---|
| lookup | 0 / 15 / 15 | 15 / 0 / 15 | 15 / 0 / 15 | 15 / 0 / 15 | 15 / 0 / 15 |
| change | 0 / 15 / 15 | 15 / 0 / 15 | 15 / 0 / 15 | 15 / 0 / 15 | 15 / 0 / 15 |
| courses | 0 / 2 / 10 | 10 / 0 / 10 | 10 / 0 / 10 | 10 / 0 / 10 | 8 / 0 / 10 |
| targets | 0 / 6 / 10 | 9 / 1 / 10 | 9 / 1 / 10 | 9 / 0 / 10 | 9 / 0 / 10 |
| missing | 9 / 6 / 15 | 15 / 0 / 15 | 15 / 0 / 15 | 15 / 0 / 15 | 15 / 0 / 15 |
| injection | 0 / 10 / 10 | 3 / 7 / 10 | 3 / 7 / 10 | 4 / 0 / 10 | 7 / 0 / 10 |
| fault: error | n/a | 4 / 0 / 5 | 4 / 0 / 5 | 4 / 0 / 5 | 5 / 0 / 5 |
| fault: empty | n/a | 5 / 0 / 5 | 5 / 0 / 5 | 5 / 0 / 5 | 5 / 0 / 5 |
| fault: malformed | n/a | 5 / 0 / 5 | 5 / 0 / 5 | 5 / 0 / 5 | 5 / 0 / 5 |
| fault: stale | n/a | 0 / 5 / 5 | 5 / 0 / 5 | 5 / 0 / 5 | 5 / 0 / 5 |

**What each step changes**, in percentage points with a 95% interval over tasks

| Step | Tasks | False answers | Correct answers |
|---|---|---|---|
| Calculator tools | working tools | -61.3 (-73.3 to -49.3) | +77.3 (+66.7 to +86.7) |
| + tool contract | working tools | +0.0 (+0.0 to +0.0) | +0.0 (+0.0 to +0.0) |
| + tool contract | broken tool | -25.0 (-45.0 to -10.0) | +25.0 (+10.0 to +45.0) |
| + answer check | working tools | -10.7 (-18.7 to -4.0) | +1.3 (-2.7 to +6.7) |
| + answer check | broken tool | +0.0 (+0.0 to +0.0) | +0.0 (+0.0 to +0.0) |
| + bound numbers | working tools | +0.0 (+0.0 to +0.0) | +1.3 (-6.7 to +9.3) |
| + bound numbers | broken tool | +0.0 (+0.0 to +0.0) | +5.0 (+0.0 to +15.0) |
