# Contributing

## No real sites

Do not include material from a real site in an issue, pull request, discussion or commit
message. That covers addresses, copied HTML or text, rules written for a real site, and
requests for one. Use `example.com` and pages you wrote yourself. Anything else is closed.

There is one exception: if something here infringes your rights, or those of a site you
represent, open an issue and name the site.

## Useful reports

- **The specification and an engine disagree.** Say what the specification promises and
  what happened.
- **An agent followed the skill and got it wrong.** Say what it produced, what you
  expected, and which part of the skill led it there.
- **The format cannot express something.** Describe the shape of the problem, for example
  "the list is JSON inside a script tag", and not the site.

Include the smallest page that shows the problem. Two or three elements are usually enough.

## Changing an example

An example is a rule together with the pages it was written for.

- Every address is on `example.com`.
- You wrote every page yourself. Do not adapt a real one.
- Each example makes one point.

Before you open a pull request, run the checker. The first command must succeed and the
second must report an error for every file:

```bash
cd skills/writing-extraction-rules
python3 scripts/check_rule.py examples/*/rule.json examples/verify-contract-demo.json
python3 scripts/check_rule.py examples/should-fail/*.json
```

## Changing the skill or the specification

An agent reads these files, and every line costs it context. Keep a sentence only if it
changes what the agent does. Leave out history and the reasons behind past decisions.

- `SKILL.md` stays under 500 lines. Put detail in `references/`.
- The specification decides any disagreement. Its section numbers are used elsewhere, so do
  not renumber them.
- Before and after a change, give an agent the same task and compare what it does. Put both
  results in the pull request.

## License

Your contribution is licensed under the terms in [LICENSE](LICENSE).
