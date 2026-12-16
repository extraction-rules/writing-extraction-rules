# Patterns for less common sites

Each section stands alone. Every address, class name and field below is invented.

- [Search redirects to the item](#search-redirects-to-the-item)
- [Search is a form, or the site uses an older encoding](#search-is-a-form-or-the-site-uses-an-older-encoding)
- [A JSON endpoint](#a-json-endpoint)
- [Data inside a script tag](#data-inside-a-script-tag)
- [The whole page is encoded](#the-whole-page-is-encoded)
- [Two requests in one stage](#two-requests-in-one-stage)
- [A browse page](#a-browse-page)
- [Desktop and mobile pages](#desktop-and-mobile-pages)
- [Galleries with one page per image](#galleries-with-one-page-per-image)

## Search redirects to the item

Some sites skip the result list when exactly one item matches and redirect to the
item page. The engine follows the redirect, the list selector matches nothing, and
a search for the full title returns no results.

```bash
curl -s -o /dev/null -w '%{http_code} %{redirect_url}\n' 'https://example.com/search?q=Full+Title'
```

A 301 or 302 to an item page confirms it. Make `list` match both pages, and give each
field a selector for both:

```jsonc
"list": ".result-card, main.item-page",
"fields": {
  "title":   { "select": [".result-card h2", "h1.item-title"], "input": ["text", "trim"] },
  "itemUrl": { "select": [".result-card h2 a", "a.contents-link"],
               "input": ["attr(href)", "absUrl", "replace('^(.*/item/\\d+/).*$', '$1')"] }
}
```

On the item page, take the address from a link that contains it, such as the contents
link, and trim it back to the item. `input` runs on both shapes, so an operator that
only suits one of them removes the other. Leave such a field out and let `detail`
supply it.

## Search is a form, or the site uses an older encoding

```jsonc
"defaults": { "encoding": "gbk", "requestEncoding": "gbk", "rateLimit": 1000 }
```

```jsonc
"request": {
  "url": "{{source.baseUrl}}/search",
  "method": "POST",
  "bodyType": "form",
  "body": { "q": "{{input.keyword}}" }
}
```

`encoding` decodes responses and `requestEncoding` encodes values in `params` and `body`.
A keyword written into `url` always goes out as UTF-8, so a form that expects the page's
encoding needs `params` or `body`. `examples/legacy-encoding/` is a complete rule.

## A JSON endpoint

```jsonc
"request": { "url": "{{source.baseUrl}}/api/entries", "params": { "page": "{{input.page}}" } },
"response": { "type": "json", "root": "$.data" },
"extract": {
  "list": "$.entries[*]",
  "fields": {
    "title": "$.name",
    "chapterUrl": "$.id | replace('^(\\d+)$', 'https://example.com/entry/$1')"
  }
},
"paging": { "mode": "urlTemplate", "maxPages": 20 }
```

- `replace` turns a numeric id into a full address. `absUrl` cannot, because a number
  is not an address.
- When the response carries a token for the next page, use
  `"mode": "cursor", "cursorPath": "$.data.next"` and put `{{input.cursor}}` in the
  request. It is empty on the first page.
- An endpoint can answer HTTP 200 with an error inside the JSON. If every field is
  empty, read the message field before you change a selector.

## Data inside a script tag

Pages built with a JavaScript framework often carry their data as JSON in the HTML.
Select the script, then parse it as the response:

```jsonc
"response": { "type": "json", "preprocess": "script#__NEXT_DATA__ | text", "root": "$.props.pageProps" },
"extract": { "list": "$.entries[*]", "fields": { "title": "$.title", "chapterUrl": "$.href | absUrl" } }
```

When the script assigns a variable, cut the JSON out first:

```jsonc
"response": { "type": "json", "preprocess": "regex('__INITIAL_STATE__\\s*=\\s*(\\{.*?\\})\\s*;?\\s*</script>', 1)" }
```

## The whole page is encoded

Some pages are a short script that holds the real HTML as base64:

```html
<script>page="PCFET0NUWVBFIGh0bWw+";</script>
```

`preprocess` is a pipeline that runs on the response before `extract`. It must produce
one string:

```jsonc
"response": { "type": "html", "preprocess": "regex('page=\"([^\"]+)\"', 1) | base64Decode" }
```

If the decoded result is still unreadable, the content is encrypted and a rule cannot
express it.

## Two requests in one stage

Use `steps` when the data request needs a value from an earlier response, such as a
token the site prints in the page.

```jsonc
"content": {
  "steps": [
    { "id": "page", "type": "request",
      "request": { "url": "{{input.chapterUrl}}" } },

    { "id": "values", "type": "extract", "from": "page", "saveAs": "vars",
      "extract": { "fields": { "token": "#reader | attr(data-token)" } } },

    { "id": "data", "type": "request",
      "request": {
        "url": "{{source.baseUrl}}/api/entry",
        "params": { "token": "{{vars.token}}" },
        "headers": { "Referer": "{{input.chapterUrl}}" }
      },
      "response": { "type": "json" } },

    { "id": "out", "type": "emit", "from": "data",
      "fields": { "text": "$.body | formatContent" } }
  ]
}
```

- `steps` replaces the stage's own `request`, `response` and `extract`.
- `saveAs` must be `"vars"`. Any other name stores nothing and raises no error.
- Required fields belong on the `emit` step.
- With `response.type: "text"` there is no structure to select from, so a pipeline
  starts with `regex`.
- A step that fails reports a missing field on the last step. To find the real one, see
  `references/verification.md`, "Finding the step that failed".

## A browse page

`explore` lists items without a keyword. It has the same fields as `search`. Use
`categories` when each category has its own address:

```jsonc
"explore": {
  "categories": [
    { "title": "Engineering", "url": "{{source.baseUrl}}/topic/engineering" },
    { "title": "Essays",      "url": "{{source.baseUrl}}/topic/essays" }
  ],
  "request": { "url": "{{input.categoryUrl}}", "params": { "page": "{{input.page}}" } },
  "response": { "type": "html" },
  "extract": { "list": ".item-card", "fields": {
    "title": { "select": "h2 a", "input": ["text", "trim"] },
    "itemUrl": { "select": "h2 a", "input": ["attr(href)", "absUrl"] }
  } }
}
```

Use `filters` when several choices combine into one address. Do not write out every
combination as a category.

```jsonc
"filters": [
  { "id": "lang", "type": "dropdown", "label": "Language",
    "options": [{ "label": "Any", "value": "0" }, { "label": "English", "value": "1" }] },
  { "id": "status", "type": "dropdown", "label": "Status",
    "options": [{ "label": "Any", "value": "0" }, { "label": "Complete", "value": "2" }] }
],
"request": { "url": "{{source.baseUrl}}/all/{{filter.lang}}-{{filter.status}}/{{input.page}}" }
```

- The first option is the default, so put "Any" first.
- With `{{input.page}}` in the request, scrolling down loads the next page until one
  comes back empty or repeated. `paging.maxPages` does not limit this stage.
- A category address takes only `{{source.baseUrl}}`. When the page number sits inside
  it, as in `/sort/3_{{input.page}}.html`, make the category a filter.
- `verify` has no slot for `explore`. Run it and read the values, including page two and
  a second filter value. Items that page two repeats from page one mean the page number
  is in the wrong place, or the site repeats them itself; an item is shown only once.

## Desktop and mobile pages

Many sites send different HTML to phones. When a rule sets no `userAgent`, the request
carries the one belonging to the device it runs on, which is often a phone.

```bash
curl -sL -A "$DESKTOP_UA" 'https://example.com/search?q=test' -o desktop.html
curl -sL -A "$MOBILE_UA"  'https://example.com/search?q=test' -o mobile.html
grep -c 'class="result-card"' desktop.html mobile.html
```

- Same structure: leave `userAgent` out.
- Different structure: write the selectors for the mobile page. If the mobile page lacks
  something you need, write them for the desktop page and set `defaults.userAgent`.

Take the string from a browser that showed you that page, by running
`navigator.userAgent` in its console. This chooses between two versions of a page the site
serves to everyone. It is not a way past a refused request.

## Galleries with one page per image

When each image has its own page, produce the list of pages and resolve each image when
it is shown:

```jsonc
"content": {
  "request": { "url": "{{input.chapterUrl}}" },
  "extract": { "fields": { "pageList": ".thumbs a | attr(href) | absUrl" } },
  "imageResolve": {
    "request": { "url": "{{input.pageUrl}}" },
    "extract": { "fields": { "imageUrl": "img.full | attr(src) | absUrl" } }
  }
}
```

Use `pageList` with `imageResolve`, or `images` alone, but not both. When one page holds
every image, produce `images` with `"output": "all"`.
