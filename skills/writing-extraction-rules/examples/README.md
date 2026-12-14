# Examples

Every address is on `example.com`, and every page was written for this repository.

| Example | Shows |
|---|---|
| `docs/` | All four stages: search, detail, contents, text |
| `blog/` | `toc` and `content` only. The blog is the item and its posts are the entries |
| `gallery/` | A list of images from one page |
| `legacy-encoding/` | A GBK site with a search form, and entries split over pages |
| `verify-contract-demo.json` | Every key of a `verify` block. There are no pages for it |
| `should-fail/` | Rules with one mistake each |

Each folder holds a `rule.json` and the `pages/` it was written for, so you can check the
selectors without a network. The pages are saved as UTF-8, including the ones for
`legacy-encoding/`.

The rules in `should-fail/` are rejected before any request is sent:

| File | Reason |
|---|---|
| `unsupported-operator.json` | `outerHtml` is not an operator |
| `unknown-template-variable.json` | `{{book.url}}` does not start with `source.`, `input.`, `vars.` or `filter.` |
| `missing-required-field.json` | `toc` does not produce `chapterUrl` |
| `capability-without-stage.json` | `capabilities` declares `search`, and there is no such stage |
| `stage-without-capability.json` | There is a `search` stage, and `capabilities` says `false` |
