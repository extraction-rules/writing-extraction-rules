# Checking a rule and reading errors

- [What each check proves](#what-each-check-proves)
- [Writing a verify block](#writing-a-verify-block)
- [Error codes](#error-codes)
- [Wrong or missing data without an error](#wrong-or-missing-data-without-an-error)
- [Why paging stopped](#why-paging-stopped)
- [Finding the step that failed](#finding-the-step-that-failed)

## What each check proves

| Check | It proves | It does not prove |
|---|---|---|
| `scripts/check_rule.py` | Keys, operators, template variables and required fields are valid | That a selector matches anything |
| Selectors applied to a saved page | They pull the right values out of that page | That the request is built correctly: parameters, form body, headers, encoding |
| The stages run in order against the site | Real output from one stage works in the next | That it will keep working after a redesign |
| The rule running in its engine | It works there | |

Passing one check says nothing about the next. In your report, name the checks you ran.

Save each page once and try selectors on the saved copy, so that one request serves many
attempts. Save it byte for byte: a legacy-encoded page saved again as UTF-8 hides encoding
mistakes. If a rule that used to work stops working, fetch the page again before you edit.

Saved pages cannot cover a POST search, a required header, or a stage with `steps`. Run
those against the site.

## Writing a verify block

`verify` records what a correct run looks like. The engine ignores it when reading, and
tools that test rules can check it.

```jsonc
"verify": {
  "search":  { "input": { "keyword": "essay" }, "expectItems": [10, 30],
               "expectFields": ["title", "itemUrl", "author"] },
  "detail":  { "expectFields": ["title", "coverUrl"] },
  "toc":     { "expectItems": [50, null] },
  "content": { "expectMinChars": 1000 }
}
```

Write it while the page is in front of you, using numbers the site states. The exact rules
for each key are in `rule-spec.md` §12, and `examples/verify-contract-demo.json` uses them
all.

## Error codes

Match on the code. The wording of the message after it can change between engine versions.

| Code | Meaning | What to do |
|---|---|---|
| `requiredFieldMissing` | A required field is empty | Fetch the page and test the selector on it |
| `requiredFieldNotScalar` | A required field holds several values | Use the object form with `"output": "takeFirst"` |
| `decodeFailed` | `preprocess` failed, `root` matched nothing, or the response is not the JSON it was declared to be | Look at the raw response |
| `budgetExceeded` | A limit in `rule-spec.md` §11 was reached | First confirm that the page is the one you expected. A selector that matches thousands of elements usually means it is not |
| `antiBotChallenge` | The site answered with a visitor check | The selectors are not the problem. See step 1 of `SKILL.md` |
| `cancelled` | The run was stopped from outside | Nothing to fix |

Other failures carry a message without a code:

| Message contains | Meaning | What to do |
|---|---|---|
| `unsupported rule runtime operator` | The operator is not in `rule-spec.md` §6.1, or a bare word was read as one | Use an operator that exists. Select a tag the engine does not know with `css(name)` |
| `unknown template variable` | The name does not start with `source.`, `input.`, `vars.` or `filter.` | Correct it |
| `missing template variable` | The previous stage did not produce that `input.*` value | Extract the field there |
| `missing required output field` | The stage never declares a required field | Add it. See `rule-spec.md` §7 |
| An HTTP status, a timeout or a connection error | The site did not answer, or it refused | Open the address yourself. See step 1 of `SKILL.md` if it refuses |

After several failures in a row, the engine stops sending requests to that host for a
while. That affects every rule for the host, and it clears by itself.

## Wrong or missing data without an error

| What you see | Likely cause | What to do |
|---|---|---|
| The author field holds "Category: Essays" | The selector matched the first of several similar lines | Filter with `hasText(Author:)` before `text` |
| The cover is another item's | A "related" block uses the same class | Scope the selector to the main block |
| 5 entries where the site states 43 | The selector matched a "latest" block | Find the container of the full list |
| Exactly 100 entries | Older engines cut a paged list there by default | Set `limits.maxOutputItems` |
| Entries run newest to oldest | The site lists them that way | `extract.reverse: true` |
| A link such as `javascript:void(0)` among the entries | `list` also matches a button | Narrow it, for example to `a[href^='/entry/']` |
| The text is short | The entry has more pages | Add `paging`, then compare the length |
| The text is far too long, or holds several entries | `paging` followed a link to the next entry | Write `nextSelector` for the next page only |
| The text reads well but the layout is odd | No text was extracted, and the engine fell back to guessing the main block | Fix the selector. The fallback covers only `content` in a document |
| A full title finds nothing, part of it works | The site redirects a single match | See `patterns.md`, "Search redirects to the item" |
| A non-English keyword finds nothing | The keyword is in `url`, or was sent in the wrong encoding | Move it to `params` or `body`, and set `requestEncoding` |
| Every field of a JSON endpoint is empty | The endpoint returned an error inside a 200 response | Read its message field |
| It works on a computer and not on a phone | The site sends phones a different page | See `patterns.md`, "Desktop and mobile pages" |
| Rows are missing from a list | Rows without a required field are dropped | Look at the HTML of a missing row |
| A rule compiles with warnings | A recommended field is absent | Add it if the page shows it |

## Why paging stopped

Debug output gives `pagesFetched` and `stoppedBecause`. The full list of reasons is in
`rule-spec.md` §3.1.

| `stoppedBecause` | When it is a mistake |
|---|---|
| `nextLinkNotFound` | More pages exist. Write or correct `nextSelector` |
| `pageExtractFailed` | It happened on page two. Often `nextSelector` gave an element instead of an address |
| `pageRepeated` | More pages exist. `{{input.page}}` is not where the site reads the page number |
| `requestBudgetExhausted` | More pages exist. Raise `limits.maxRequests` |
| `maxPagesReached` | The site has more pages, or `content` ran on into other entries |
| `maxOutputItems` | The list is longer than the limit |

## Finding the step that failed

A stage with `steps` reports a missing field on its last step, wherever the failure was.
Copy the rule and make the last step output an earlier value.

```jsonc
// 1. What did the first request return?
{ "id": "out", "type": "emit", "from": "page", "fields": { "text": "regex('([\\s\\S]+)', 1)" } }

// 2. What value was saved? literal() keeps the value from being read as an operator.
{ "id": "out", "type": "emit", "from": "page", "fields": { "text": "literal('{{vars.token}}')" } }

// 3. What does the endpoint say?
{ "id": "out", "type": "emit", "from": "data", "fields": { "text": "$.message" } }
```

Change one thing at a time. When an endpoint checks three values, removing all three gives
the same message as removing one.
