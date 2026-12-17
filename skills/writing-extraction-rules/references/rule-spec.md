# Rule format

The complete format. Where another file disagrees with this one, this one is right.
Keys that are not described here are not part of the format, so do not write them. The
engine ignores them without an error, except inside `verify` and `imageResolve`, where
they are compile errors. `scripts/check_rule.py` names each one.

| § | Contents |
|---|---|
| [§1](#1-what-a-rule-is) | What a rule is |
| [§2](#2-top-level-keys) | Top-level keys, `defaults`, `capabilities` |
| [§3](#3-stages) | Stages: request, transport, response, extract, paging, steps |
| [§4](#4-content-types) | Content types |
| [§5](#5-expressions) | Templates and JSONPath |
| [§6](#6-fields) | Fields and the operator list |
| [§7](#7-what-each-stage-produces) | Required fields, value shapes, filters, categories |
| [§8](#8-refused-requests) | Refused requests |
| [§9](#9-galleries-with-one-page-per-image) | Galleries with one page per image |
| [§10](#10-complete-examples) | Complete examples |
| [§11](#11-limits) | Limits |
| [§12](#12-the-verify-block) | The `verify` block and compile-time checks |

## §1 What a rule is

A rule is a JSON object. It contains no code, and the engine compiles it before any
request is sent.

The compiler rejects text that looks like script in any string, including `comment`:
`@js:`, `function ` with the trailing space, `eval(` and `webviewjs`. It also rejects
keys named `script`, `lib`, `webviewJs` and `interceptor`.

`runtimeProfile` has one accepted value, `"storeSafe"`, which is also the default.

Two kinds of site cannot be expressed: those that need a request value computed by a
private algorithm, and those that return an encrypted payload.

## §2 Top-level keys

```jsonc
{
  "specVersion": 1,
  "name": "Example Docs",                  // required
  "baseUrl": "https://docs.example.com",   // required
  "contentType": "document",               // required: "document" or "gallery" (§4)

  "group": "Docs",                         // optional, for sorting rules in a list
  "comment": "…",                          // optional
  "enabled": true,                         // optional, default true
  "sourceVersion": 3,                      // optional, the rule's own version number
  "runtimeProfile": "storeSafe",           // optional (§1)

  "capabilities": { "search": true, "explore": false, "auth": false },

  "defaults": {
    "headers": {},                         // sent with every request; values may be templates
    "encoding": "auto",                    // how to decode responses: "auto" or a charset such as "gbk"
    "requestEncoding": "gbk",              // how to encode params and body; falls back to `encoding`
    "timeout": 15000,                      // ms
    "rateLimit": 1000,                     // minimum ms between requests to the same host
    "fetcher": "http",                     // "http" or "webView" (§3)
    "userAgent": "…"                       // optional, see below
  },

  "searchFilters": [],                     // §7.5
  "stages": { "search": {}, "explore": {}, "detail": {}, "toc": {}, "content": {} },
  "verify": {}                             // optional (§12)
}
```

`name` and `baseUrl` together identify a rule. There is no `id` key to write.

**`userAgent`.** When it is absent, requests carry the `User-Agent` of the browser built
into the device, or the name of the host program where there is none. On a phone that is a
mobile browser. Set `userAgent` only when the selectors were written for the desktop page.

**`rateLimit`** is a minimum. The engine waits longer when a host answers 429 or 503 or
times out, and shortens the wait again when it recovers.

### §2.1 `capabilities` and `stages` must agree

| Written | Result |
|---|---|
| `"search": true` without `stages.search` | Compile error |
| `"search": false` with `stages.search` | Compile error |
| `search` absent from `capabilities` | No check |

The same applies to `explore`. `auth` is a label that says the site needs an account. The
engine has no login. A fixed token that the user already holds can go in
`defaults.headers`. A rule that holds one belongs to that user alone: do not publish it,
share it or commit it to a repository.

A stage that is absent is a statement that the rule does not do that. Without `search`
the rule is never searched. Without `toc` or `content` it cannot be read.

## §3 Stages

```jsonc
{
  "request": {
    "url": "{{source.baseUrl}}/search",    // required, an absolute address after templates
    "method": "POST",                      // "GET" (default) or "POST"
    "headers": {},                         // values may be templates
    "params": {},                          // query string
    "bodyType": "form",                    // "form" or "json"
    "body": { "q": "{{input.keyword}}" }
  },
  "transport": {                           // optional, overrides `defaults` for this stage
    "fetcher": "webView",
    "encoding": "gbk",
    "requestEncoding": "gbk"
  },
  "response": {
    "type": "html",                        // "html" (default), "json" or "text"
    "root": "$.data",                      // §3.5
    "preprocess": "…"                      // §3.4
  },
  "extract": {
    "list": ".result-list li",             // list stages: one match per item
    "reverse": false,                      // §3.2
    "sortBy": "title",                     // §3.3
    "uniqueBy": "chapterUrl",              // §3.3
    "fields": { "title": "h3 | text | trim" }
  },
  "paging": { "mode": "nextSelector", "nextSelector": "…", "maxPages": 20 },   // §3.1
  "limits": { "maxOutputItems": 2000 }     // §11
}
```

`params` and `body` are encoded with `requestEncoding`. In `url`, `{{input.keyword}}` is
encoded as UTF-8 whatever `requestEncoding` says, as a site's own script does when it builds
an address. Other values in `url` are placed as they are: letters other than English ones go
out as UTF-8, and `#`, `?`, `&` or `/` change the address.

`"fetcher": "webView"` loads the page in the device's browser, for pages whose content
exists only after their scripts run. One page loads at a time and each can take many
seconds, so set it on the stage that needs it and not in `defaults`. Some programs have no
browser to use and report an error. The engine never switches fetcher by itself.

The page is taken once it shows what the stage reads from it: an element matching `list`,
or, without a `list`, an element with content for each required field (`title` in `detail`,
`text` or `images` in `content`). Nothing has to be declared for this. If it never shows,
the page is taken as it is after a few seconds without any change, so an empty search takes
longer than one with results. There is no waiting when the expression does not start with a
selector, when `response.type` is `json`, when `response.preprocess` is set, or for POST.

### §3.1 Paging

`search`, `toc` and `content` fetch one page unless `paging` is present. `detail` is always
one page, and `paging` on it is a compile error.

| `mode` | How the next page is requested |
|---|---|
| `urlTemplate` | `{{input.page}}` in the request goes up by one |
| `nextSelector` | The address found on the current page is requested with GET, without `params` or `body` |
| `cursor` | `cursorPath` (required) extracts a token. It becomes `{{input.cursor}}` and the whole request is sent again |

`maxPages` is the number of pages to read, not the number of the last one. The default
is 1.

**`nextSelector`** is a pipeline that produces the next address:
`.pager a.next | attr(href) | absUrl`. When it ends at an element instead, the engine uses
that element's link.
A link that is not `http` or `https`, such as `javascript:;`, means there is no next page.

When `nextSelector` is absent the engine tries these in order:

1. `a[rel=next]`
2. a link containing `下一页`, `下页` or `下一頁`
3. a link containing `Next` or `next`. On `content`, only a link whose whole text is "Next"
   or "Next page"
4. a link containing `下一章`, except on `content`

On `content`, write `nextSelector` yourself. `rel="next"` and "Next" often point to the
next entry, and following them joins several entries into one text.

**`cursor`** sends an empty `{{input.cursor}}` with the first request. An empty or missing
token means the last page was reached.

**Merging.** List pages are joined in order. On `content` only `text` or `images` is joined,
and other fields keep the value from page one. When a page's `text` ends a sentence (`。`,
`！`, `？`, `…`, `.`, `!`, `?`, or a closing quote or bracket), the next page starts a new
paragraph, unless it begins with closing punctuation. An image at the end of one page or
the start of the next also starts a new paragraph. Otherwise the two pages are joined with
nothing between them.

**Stopping.** Each of these ends paging and returns what was read:

| `stoppedBecause` | Meaning |
|---|---|
| `maxPagesReached` | `maxPages` pages were read |
| `emptyPage` | A page had no items |
| `maxOutputItems` | The list reached `limits.maxOutputItems` and was cut there |
| `nextLinkNotFound` | The page had no next address |
| `nextLinkLoopedBack` | The next address had already been read |
| `requestBudgetExhausted` | `limits.maxRequests` left no room for another page |
| `pageExtractFailed` | A page after the first could not be extracted or, on `search`, could not be fetched |
| `pageRepeated` | The page had the same items as the page before it or the first page. It is dropped |

An error on the first page is an error for the whole stage. So is a later page of `toc` or
`content` that could not be fetched: a network error, a timeout, a browser check, or status
429, 502, 503 or 504.

**`explore` is different.** It reads one page each time the user scrolls to the end. With
`{{input.page}}` in the request it needs no `paging`; `nextSelector` and `cursor` work on it
too. `maxPages` does not apply to it, and it ends when a page is empty, repeated, unreadable
or has no next address.

### §3.2 `extract.reverse`

Turns the list around, for sites that show the newest entry first. It runs after paging
and after the list is cut to `maxOutputItems`. It is a compile error on `detail` and
`content`, and it has no effect in `steps`. The `reverse` operator in §6.1 is different:
it reverses the values of one field.

### §3.3 `extract.sortBy` and `extract.uniqueBy`

Both name an extracted field. `sortBy` sorts numbers inside the text by value, so
"Part 2" comes before "Part 10", and rows without the field go last. `uniqueBy` keeps the
first row for each value: across all pages of a stage with `paging`, and within each page
on `explore`, which reads one page at a time. The order is: remove duplicates, sort, cut to
`maxOutputItems`, reverse.

### §3.4 `response.preprocess`

A pipeline (§6) that turns the response text into the text `extract` reads. It must
produce exactly one string, so add `first` or `join` when it can match twice. A failure
reports `decodeFailed`.

### §3.5 `response.type` and `response.root`

With `"json"` the response is parsed after `preprocess`, and `root` then narrows it. If
parsing fails, or `root` matches nothing, the stage reports `decodeFailed`. With `"html"`
and `"text"` the body stays text, and `jsonPath(…)` can still parse a JSON fragment inside
a pipeline.

### §3.6 `steps`

For a stage that needs more than one request. `steps` replaces the stage's `request`,
`response` and `extract`; `transport`, `paging` and `limits` stay on the stage.

| Step type | What it does |
|---|---|
| `request` | Sends one request. Uses `request` and `response` |
| `extract`, `transform` | Reads values out of an earlier step. Uses `extract.fields` |
| `emit` | Produces the stage's result. Uses `list` and `fields` |

| Key | Meaning |
|---|---|
| `id` | The step's name |
| `type` | One of the types above |
| `from` | The `id` of the step to read. Defaults to the previous step |
| `saveAs` | Only `"vars"` works. The fields become `{{vars.<name>}}` |

Several `extract` steps with `saveAs` add to the same `vars`, and a later value replaces an
earlier one of the same name. Required fields belong on `emit`. Each `request` step counts
towards `limits.maxRequests`.

In `emit` fields, templates are filled in first and the result is read as a pipeline. Wrap
a bare value: `literal('{{vars.token}}')`.

A complete stage is in `patterns.md`, "Two requests in one stage".

## §4 Content types

| `contentType` | `content` produces |
|---|---|
| `document` | `text`, one string |
| `gallery` | `images`, a list of image addresses, or `pageList` (§9) |

Everything else is the same for both.

## §5 Expressions

**Templates** are used in addresses, params, bodies and headers. A `categories` address
takes only `{{source.baseUrl}}` (§7.8).

| Variable | Value |
|---|---|
| `{{source.baseUrl}}`, `{{source.name}}` | From the rule |
| `{{input.keyword}}`, `{{input.page}}`, `{{input.cursor}}` | Search text, page number from 1, paging token |
| `{{input.itemUrl}}`, `{{input.tocUrl}}`, `{{input.chapterUrl}}`, `{{input.pageUrl}}` | Addresses from the previous stage |
| `{{input.categoryUrl}}` | The chosen entry of `explore.categories` |
| `{{vars.<name>}}` | Saved by a step (§3.6) |
| `{{filter.<id>}}` | A filter value (§7.5). Empty when nothing is chosen |

Any other first word is a compile error. A missing `input.*` value is an error when the
stage runs.

The query parameters of `itemUrl`, `tocUrl` and `chapterUrl` are also available by name.
For `https://example.com/read?work=7`, `{{input.work}}` is `7`.

### §5.1 JSONPath

| Syntax | Meaning |
|---|---|
| `$.a.b` | Key by key |
| `[0]`, `[-1]` | Index, counted from the end when negative |
| `[*]`, `.*` | Every element or value |
| `[0:20]`, `[1:]`, `[-3:]` | Slice |
| `..key` | `key` at any depth |
| `['odd key']` | A key with a space or a dot |
| `[?(@.f == 'v')]` | Elements whose field equals `v`. Also `!=` |
| `[?(@.f > 100)]` | Numeric comparison. Also `<`, `<=`, `>=` |
| `[?(@.f)]` | Elements where the field has a value |

`1` and `"1"` compare as equal. `[*]`, `..`, slices and filters always give a list, even
for one match. A path that matches nothing gives nothing, without an error.

## §6 Fields

A field takes one of two forms.

```jsonc
"title": "h3 a | text | trim"
```

```jsonc
"title": {
  "select": ["h3 a", "h1"],        // a selector, or several in order of priority
  "input":  ["text", "trim"],      // applied to each match
  "output": "takeFirst"            // "takeFirst" (default), "join(sep)" or "all"
}
```

The string form returns a list when the selector matches more than once. In the object
form, each selector in `select` runs through the whole `input`, empty results are dropped,
and `output` reduces what is left in order. So with `takeFirst` a selector that matches but
comes out empty gives way to the next one, and with `all` or `join` the values of every
selector are combined. Leave out `select` to start from the list item itself.

Selectors are CSS, including `:has()`, `:is()`, `:where()`, `:not()`, `:nth-child()` and
`:nth-of-type()`. There are no pseudo-elements and no `:contains()`; use `hasText(…)`. A
selector the engine cannot read matches nothing, without an error.

A single word is read as an operator or as an HTML tag name. Any other single word is an
error, so select a tag the engine does not know with `css(card)`.

### §6.1 Operators

These are all of them.

| Operator | Result |
|---|---|
| a CSS selector, `css(…)` | Matching elements. Use `css(…)` when the selector contains a pipe |
| `$.path`, `jsonPath(…)` | JSON values (§5.1) |
| `text` | The element's text, including text inside it |
| `ownText` | Only the element's own text |
| `html` | The element's inner HTML |
| `attr(a, b)` | The first of these attributes that has a value |
| `hasText(s)` | Keeps the elements whose text contains `s`, including text inside them |
| `matchesText('re')` | Keeps the elements whose text matches the regex |
| `first`, `nth(i)` | One match. `nth(0)` is the first and `nth(-1)` the last |
| `unique`, `reverse` | Removes repeats; reverses the values of this field |
| `trim` | Removes space at both ends |
| `replace('re', 'new')` | Regex replace. `$1` is a group. Without `new`, removes the match |
| `regex('re', 1)`, `match(…)` | The given group of the first match |
| `split(sep)`, `join(sep)` | `join(,)` uses a comma |
| `default(v)` | `v` when the value is empty |
| `literal('x')` | The text `x` |
| `removeNodes('css')` | The HTML without those elements |
| `htmlToText` | Plain text with a line break at each block. Drops images, `<script>` and `<style>`, and keeps the text of links |
| `formatContent` | Paragraphs, with images kept and their addresses made absolute. Drops `<script>`, `<style>`, `<iframe>`, `<ins>`, and links together with their text |
| `absUrl` | An absolute address, resolved against the page that was fetched |
| `base64Decode` | Decoded text. An error when the value is not base64 |
| `urlDecode` | Percent-decoded text. Invalid sequences are left alone |

To keep the text of links with `formatContent`, remove the link tags first:
`"input": ["html", "replace('</?a\\b[^>]*>', '')", "formatContent"]`.

Regular expressions have no look-ahead, look-behind or back-references. In JSON, a
backslash is written twice: `'\\d+'`.

## §7 What each stage produces

A missing **required** field is a compile error. A missing **recommended** field is a
warning. Rows of a list without a value for a required field are dropped, and the stage
fails only when every row is.

Required fields hold one value, except `images` and `pageList`.

`detail` and `content` produce one record. A `list` on them makes each match a part of
that record: on `content`, `images` and `pageList` are joined in order and `text` is joined
with each match as its own paragraph. Any other field takes the first match that has a
value.

### §7.1 `search` and `explore`

| Field | Level |
|---|---|
| `title`, `itemUrl` | Required |
| `author`, `coverUrl` | Recommended |
| `intro`, `kind`, `wordCount`, `lastChapter`, `updateTime` | Optional. Extract the ones the list shows |

A program can use `title` with `author` to recognise the same item on another site.

### §7.2 `detail`

| Field | Level |
|---|---|
| `title` | Required |
| `author`, `coverUrl`, `intro` | Recommended |
| `tocUrl` | Optional. Without it, `toc` uses the detail address |
| `kind`, `wordCount`, `lastChapter`, `updateTime` | Optional |

#### §7.2.1 Value shapes

An `updateTime` in another shape is ignored without an error.

| Field | Shape |
|---|---|
| `kind` | Short words separated by commas or spaces, such as `Essays,Travel` |
| `wordCount` | Shown as written, so include the unit, such as `12k words` |
| `updateTime` | A timestamp in seconds or milliseconds, or `2026-01-31` with an optional `16:36:54`. Change slashes with `replace('/', '-')`. "3 hours ago" cannot be used |

### §7.3 `toc`

| Field | Level |
|---|---|
| `title`, `chapterUrl` | Required |
| `isVolume` | Optional. `true` marks a heading row |
| `updateTime` | Optional |

### §7.4 `content`

| `contentType` | Required | Optional |
|---|---|---|
| `document` | `text` | `title` |
| `gallery` | `images`, or `pageList` with `imageResolve` (§9) | `title` |

### §7.5 Filters

```jsonc
{ "id": "lang", "type": "dropdown", "label": "Language",
  "options": ["Any", { "label": "English", "value": "en" }] }
```

Filters for `search` go in the top-level `searchFilters`. Filters for `explore` go in
`stages.explore.filters`. Each is used as `{{filter.<id>}}` in that stage only.

| `type` | Value |
|---|---|
| `text` | What was typed |
| `switch` | `1` when on, empty when off |
| `dropdown` | The chosen option's `value`. The first option is the default |
| `checkbox` | The chosen values joined with commas |

Compile errors: an unknown `type`, an empty or repeated `id`, an option without a label,
and `dropdown` or `checkbox` without options. A filter that is declared and never used, or
used and never declared, is a warning. Put values with non-English text in `params` or
`body`.

### §7.6 `author` in lists

If the list page does not show an author, leave `author` out of `search` and extract it in
`detail`. Do not fill it with another value.

### §7.7 `normalize.required`

`"normalize": { "required": ["title", "itemUrl", "coverUrl"] }` on a stage makes the
compiler check that the stage declares those fields.

### §7.8 `categories`

`stages.explore.categories` is a list of `{ "title": "…", "url": "…" }`. The chosen `url`
becomes `{{input.categoryUrl}}`. It can be combined with `filters`.

A category address takes only `{{source.baseUrl}}`; any other template in it is sent as
written. Put the page number in the request instead, after `{{input.categoryUrl}}` or in
`params`. When the page number sits inside the category's address, make the category a
filter: its values go into `{{filter.<id>}}`, which can stand anywhere in the address.
A category is an address, so lists that a page switches between without changing the
address cannot be categories.

## §8 Refused requests

A site can answer with a refusal or a visitor check instead of the page. The engine looks
for this before it extracts anything, and reports `antiBotChallenge` where it recognises
one.

The rule is not at fault, and no key in a rule changes the answer. Step 1 of `SKILL.md`
says what to do.

## §9 Galleries with one page per image

`content` produces `pageList`, a list of page addresses. `imageResolve` sits next to
`extract` in `content` and turns one of them into `imageUrl` when that image is shown:

```jsonc
"imageResolve": {
  "request": { "url": "{{input.pageUrl}}" },
  "extract": { "fields": { "imageUrl": "img.full | attr(src) | absUrl" } }
}
```

It takes its own `transport` and `response`. Compile errors: `imageResolve` in a document,
on a stage other than `content`, without `imageUrl`, or together with `images`.

## §10 Complete examples

| Example | Shows |
|---|---|
| `examples/blog/` | `toc` and `content` only, with paging |
| `examples/docs/` | All four stages |
| `examples/gallery/` | A gallery |
| `examples/legacy-encoding/` | A GBK site with a search form and entries split over pages |
| `examples/verify-contract-demo.json` | Every `verify` key |

## §11 Limits

`limits` belongs to a stage. A value above the maximum is lowered to it without an error.

| Key | Default | Maximum |
|---|---|---|
| `maxRequests` | 5, or `paging.maxPages` when that is higher | 64 |
| `maxOutputItems` | None: the list is not cut | None |
| `maxResponseBytes` | 2 MiB for each response | 8 MiB |
| `timeoutMs` | `defaults.timeout` | 60000, and at least 1000 |

`maxOutputItems` applies only to stages with `paging`, and for `explore` to each page. When
it is set, the list is cut there without an error. The number of pages is
`paging.maxPages`; `maxPages` is not a key of `limits`.

Other limits: `paging.maxPages` is at most 50, and `defaults.rateLimit` at most 30000. One
stage can read 8 times `maxResponseBytes` in total. A stage still running after 120 seconds,
counting the waits that `rateLimit` adds, fails, and the pages it read are lost. A `list` selector
that matches more than 20000 elements is an error, and so are more than 1000 images in one
entry.

## §12 The `verify` block

### §12.1 Keys

`verify` has a slot for `search`, `detail`, `toc` and `content`. It has none for `explore`.

| Key | Meaning | Where |
|---|---|---|
| `input` | Values that replace this stage's input. They do not reach later stages | All four |
| `expectItems` | `[min, max]` number of items. `null` means no bound | `search`, `toc` |
| `expectFields` | Fields that must have a value in every row | All four |
| `expectMinChars` | Shortest acceptable text | `content` of a document |
| `expectMinImages` | Fewest acceptable images | `content` of a gallery |

An unknown key is an error. A stage without a slot is not checked. An empty string, blank
text, `null` and `[]` count as no value.

### §12.2 Compile-time checks

These can never be satisfied, so the compiler rejects them:

1. `expectMinImages` on a document, or `expectMinChars` on a gallery
2. `expectMinChars` or `expectMinImages` on a stage other than `content`
3. `expectItems` on `detail` or `content`
4. an `expectItems` minimum above `limits.maxOutputItems` on a stage with `paging`
5. an `expectItems` minimum above its maximum
6. `extract.reverse` on `detail` or `content`
