# Content extraction rules

An agent skill for writing JSON rules that extract articles, documentation and image
galleries from web pages. It follows the [Agent Skills](https://agentskills.io) format, so
it works with any agent that can load a skill.

A rule says where the title, the list, the text and the next-page link are on a page, using
CSS selectors or JSONPath. It contains no code, and a program that implements the format
runs it.

```json
{
  "name": "My blog",
  "baseUrl": "https://example.com",
  "contentType": "document",
  "defaults": { "rateLimit": 1000 },
  "stages": {
    "content": {
      "request": { "url": "{{input.chapterUrl}}" },
      "extract": {
        "fields": {
          "text": ".post-body | html | removeNodes('.comments') | formatContent"
        }
      }
    }
  }
}
```

## Install

With the `skills` command-line tool:

```bash
npx skills add extraction-rules/writing-extraction-rules --skill writing-extraction-rules
```

In Claude Code:

```
/plugin marketplace add extraction-rules/writing-extraction-rules
/plugin install content-extraction-rules@content-extraction-rules
```

By hand, copy `skills/writing-extraction-rules` into your agent's skills folder, for example
`~/.claude/skills/`.

## Use

Ask in your own words, in any language:

> Write a rule for my blog at https://example.com

The agent reads the site's `robots.txt` and terms, fetches its pages, writes and checks one
stage at a time, and gives you a `.json` file with a list of what it did and did not check.
It needs network access to the site.

## What is in the skill

| Path, under `skills/writing-extraction-rules/` | Contents |
|---|---|
| `SKILL.md` | The steps the agent follows |
| `references/rule-spec.md` | The complete format |
| `references/patterns.md` | Search redirects, JSON endpoints, several requests in one stage, browse pages |
| `references/verification.md` | Checking a rule, and what the errors mean |
| `scripts/check_rule.py` | Checks a rule without sending a request. Python 3.9+, no packages |
| `examples/` | Complete rules with the pages they were written for |

## Where you may use it

Use it only on:

1. sites you own or operate;
2. sites whose terms of service and `robots.txt` both leave automated access unprohibited.

The agent stops when a site prohibits access or refuses a request. Follow the law that
applies to you, and keep the request rate low.

The format cannot express sites that need an account, a request signature computed in the
client, or decryption.

This repository contains no rules for real sites and does not accept them. It is not
connected to any website. A rule runs on your own device and sends its requests straight to
the site.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Do not put real sites, their pages, or rules for
them in issues or pull requests.

If you believe something here infringes your rights, open an issue. You may name the site
in that case.

## License

[Apache-2.0](LICENSE). Provided as is, without warranty.
