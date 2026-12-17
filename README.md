# Content extraction rules

An agent skill for writing JSON rules that extract articles, documentation and image
galleries from web pages. It follows the [Agent Skills](https://agentskills.io) format, so
it works with any agent that can load a skill.

## Where you may use it

> [!IMPORTANT]
> Use it only on:
>
> 1. sites you own or operate, or
> 2. sites whose terms of service and `robots.txt` both leave automated access unprohibited.
>
> Do not use a rule to infringe copyright or anyone else's rights. You are responsible for
> the rules you write and for what you do with what they extract.

Follow the law that applies to you, and keep the request rate low. The agent stops when a
site prohibits access or refuses a request.

This repository contains no rules for real sites and does not accept them. It is not
connected to any website. A rule runs on your own device and sends its requests straight to
the site.

## What a rule looks like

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

The format cannot express sites that need an account, a request signature computed in the
client, or decryption.

## Install

The skill is the folder `skills/writing-extraction-rules`. Install all of it, not only
`SKILL.md`: the agent opens the files under `references/`, `scripts/` and `examples/` as it
works.

### Ask your agent

Most agents can install it themselves. Tell yours:

> Install the writing-extraction-rules skill from the GitHub repository extraction-rules/writing-extraction-rules

### With the `skills` command-line tool

This works for most agents:

```bash
npx skills add extraction-rules/writing-extraction-rules --skill writing-extraction-rules
```

It asks which of your agents to install it for. To choose without being asked, add `-a`
with an agent's name, such as `-a codex`, `-a gemini-cli` or `-a cursor`. Add `-g` to
install it for every project instead of the current one.

### Claude Code

```
/plugin marketplace add extraction-rules/writing-extraction-rules
/plugin install content-extraction-rules@content-extraction-rules
```

### By hand

Download this repository and copy `skills/writing-extraction-rules` into the folder your
agent reads skills from:

| Agent | For one project | For every project |
|---|---|---|
| Codex, Gemini CLI, Cursor, OpenCode | `.agents/skills/` | `~/.agents/skills/` |
| GitHub Copilot | `.github/skills/` | `~/.copilot/skills/` |
| Claude Code | `.claude/skills/` | `~/.claude/skills/` |

For another agent, see its documentation. If the skill does not show up, restart the agent.

### Agents that do not load skills

Copy the folder into your project and tell the agent where it is, for example in the
project's `AGENTS.md`:

> To write or fix a content extraction rule, read
> `skills/writing-extraction-rules/SKILL.md` first and follow it.

The agent must be able to fetch web pages and read files. A chat assistant that only sees
what you paste into it cannot use the skill: the skill has the agent fetch the site itself,
and stops if it cannot.

### Without an agent

`references/rule-spec.md` describes the whole format, so you can write a rule yourself. The
checker finds unknown keys and operators, missing fields and invalid paging without sending a
request. It cannot tell whether a selector matches the page.

```bash
python3 skills/writing-extraction-rules/scripts/check_rule.py my-rule.json
```

## Use

Ask in your own words, in any language:

> Write a rule for my blog at https://example.com

Most agents pick the skill from the request. If yours does not, name it:
`writing-extraction-rules`.

The agent reads the site's `robots.txt` and terms, fetches its pages, writes and checks one
stage at a time, and gives you a `.json` file with a list of what it did and did not check.

It needs network access to the site. Some agents turn it off for the commands they run. In
Codex, for example, start it with `codex -c sandbox_workspace_write.network_access=true`.

## What is in the skill

| Path, under `skills/writing-extraction-rules/` | Contents |
|---|---|
| `SKILL.md` | The steps the agent follows |
| `references/rule-spec.md` | The complete format |
| `references/patterns.md` | Search redirects, JSON endpoints, several requests in one stage, browse pages |
| `references/verification.md` | Checking a rule, and what the errors mean |
| `scripts/check_rule.py` | Checks a rule without sending a request. Python 3.9+, no packages |
| `examples/` | Complete rules with the pages they were written for |

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Do not put real sites, their pages, or rules for
them in issues or pull requests.

If you believe something here infringes your rights, open an issue. You may name the site
in that case.

## License

[Apache-2.0](LICENSE). Provided as is, without warranty.
