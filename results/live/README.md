# Gemini live evaluation · Competition Edition

The public dashboard ran 30 distinct prompts using Gemini 3.5 Flash Lite. Each export records expected filters, timing and attempts. The provider received the question, schema and interpretation instructions. Reference answers stayed local. The benchmark blocked execution for any plan that differed from the expected scope.

| Export | Scope | Passed |
|---|---|---:|
| [0](batch0.json) | Original numerical checks | 6/6 |
| [1](batch1.json) | Cities and weeks | 5/6 |
| [2](batch2.json) | Fee assignment groups | 6/6 |
| [3](batch3.json) | Pilot-wide measures | 4/6 |
| [4](batch4.json) | Unsupported questions | 5/6 |
| **Initial suite** | **24 numerical, 6 unsupported** | **26/30** |
| [5](batch5.json) | First targeted retest | 3/4 |
| [6](batch6.json) | Final targeted retest | 4/4 |

**Initial run.** On the first model attempt, 25 of 30 passed. Two HTTP 503 responses triggered one retry each. One additional question passed. Median server-side check time was 1.09 seconds, excluding browser and app startup. All 21 executed SQL results matched independent calculations to six decimals. The remaining three valid questions did not execute. Five of six unsupported prompts were correctly declined. The sixth proposed all cities for Delhi. This is a real scope error even though the benchmark stopped SQL.

**Corrections.** Release 4eadde3 checked numeric and written weeks, added explicit time hints, checked named pilot cities and blocked known unsupported cities. Three of four failures passed a targeted retest. The remaining question used “over the eight weeks”. Release f4e5cbd normalised full-pilot wording and added local recognition. The same four prompts then passed. Three required live model calls and Delhi was blocked locally. The ordinary chat route also answered the full-period question locally with 29,343.

**Limits.** The initial suite ran at commit 629508b. The later runs revisit failed prompts, so they cannot establish a 100% general accuracy rate. The city exclusion list is finite. Users should review proposed scopes before approval. The tests exercise the assistant's constrained question types and exclude open-ended financial advice.

**Reproduce.** Use the root README build commands. The two audit scripts check the raw-derived values and saved responses. For a fresh live run, open Ask the data, expand verification, run six live checks and each of the four numbered sets at least a minute apart. Download each response before running another. The retest button repeats only the original failures. Free quotas apply and answers may vary.
