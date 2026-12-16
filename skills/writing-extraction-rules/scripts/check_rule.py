#!/usr/bin/env python3
"""Check content extraction rules without sending a request.

Usage:
    python3 scripts/check_rule.py RULE.json [RULE.json ...] [--json]

Reports what can be decided from the rule alone: unknown keys, operators and template
namespaces, missing required fields, capabilities that disagree with stages,
invalid paging, limits, filters and verify blocks. It does not fetch anything and
cannot tell whether a selector matches a page.

Exit codes: 0 = no errors (warnings may be printed), 1 = at least one error,
2 = bad usage or unreadable file. Python 3.9+, standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys

OPERATORS = {
    "text", "ownText", "html", "attr", "hasText", "matchesText", "first", "nth",
    "unique", "reverse", "trim", "removeNodes", "htmlToText", "formatContent",
    "replace", "regex", "match", "split", "join", "default", "absUrl",
    "base64Decode", "urlDecode", "literal", "css", "jsonPath",
}
NEED_ARGUMENTS = {
    "attr", "hasText", "matchesText", "nth", "removeNodes", "replace", "regex",
    "match", "split", "join", "default", "literal", "css", "jsonPath",
}
NAMESPACES = {"source", "input", "vars", "filter"}
PAGING_MODES = {"urlTemplate", "nextSelector", "cursor"}
FILTER_TYPES = {"text", "switch", "dropdown", "checkbox"}
LIST_STAGES = {"search", "explore", "toc"}
STAGES = ("search", "explore", "detail", "toc", "content")
REQUIRED = {
    "search": ["title", "itemUrl"],
    "explore": ["title", "itemUrl"],
    "detail": ["title"],
    "toc": ["title", "chapterUrl"],
}
STRONG = {
    "search": ["author", "coverUrl"],
    "explore": ["author", "coverUrl"],
    "detail": ["author", "coverUrl", "intro"],
}
URL_FIELDS = {"itemUrl", "coverUrl", "tocUrl", "chapterUrl", "images", "pageList", "imageUrl"}
SCRIPT_MARKERS = ("@js:", "function ", "eval(", "webviewjs")
SCRIPT_KEYS = {"script", "lib", "webviewjs", "interceptor"}
VERIFY_KEYS = {"input", "expectItems", "expectFields", "expectMinChars", "expectMinImages"}
# Every key the engine reads. It ignores any other key, so a typo is a warning here.
KEYS = {
    "rule": "specVersion name baseUrl contentType enabled group comment sourceVersion runtimeProfile "
            "capabilities defaults searchFilters stages verify",
    "capabilities": "search explore auth",
    "defaults": "headers encoding requestEncoding timeout rateLimit fetcher userAgent",
    "filter": "id type label options",
    "stage": "request transport response extract normalize steps limits paging imageResolve",
    "explore": "request transport response extract normalize steps limits paging imageResolve categories filters",
    "imageResolve": "request transport response extract",
    "request": "url method headers params bodyType body",
    "transport": "fetcher encoding requestEncoding",
    "response": "type root encoding preprocess",
    "extract": "list fields reverse sortBy uniqueBy",
    "paging": "mode nextSelector cursorPath maxPages",
    "limits": "maxRequests timeoutMs maxResponseBytes maxOutputItems",
    "step": "id type from request response extract saveAs list fields",
}
DEFAULT_MAX_REQUESTS = 5
CEILINGS = {"maxRequests": 64, "maxResponseBytes": 8 * 1024 * 1024, "timeoutMs": 60_000}
MAX_PAGES_CEILING = 50

# Tag names accepted as a bare word. Any other bare word is read as an operator name.
HTML_TAGS = set(
    "a abbr address area article aside audio b base bdi bdo blockquote body br button canvas "
    "caption cite code col colgroup data datalist dd del details dfn dialog div dl dt em embed "
    "fieldset figcaption figure footer form h1 h2 h3 h4 h5 h6 head header hgroup hr html i "
    "iframe img input ins kbd label legend li link main map mark menu meta meter nav noscript "
    "object ol optgroup option output p param picture pre progress q rp rt ruby s samp script "
    "search section select slot small source span strong style sub summary sup table tbody td "
    "template textarea tfoot th thead time title tr track u ul var video wbr acronym applet "
    "basefont big center dir font frame frameset marquee nobr noframes strike tt circle defs "
    "desc ellipse g image line path polygon polyline rect svg symbol tspan use".split()
)


class Report:
    def __init__(self) -> None:
        self.items: list[dict[str, str]] = []

    def error(self, where: str, message: str) -> None:
        self.items.append({"level": "error", "where": where, "message": message})

    def warn(self, where: str, message: str) -> None:
        self.items.append({"level": "warning", "where": where, "message": message})

    @property
    def failed(self) -> bool:
        return any(item["level"] == "error" for item in self.items)


def split_pipeline(text: str) -> list[str]:
    """Split on top-level pipes; pipes inside quotes or parentheses do not count."""
    parts, current, quoted, depth, i = [], "", False, 0, 0
    while i < len(text):
        ch = text[i]
        if quoted and ch == "\\" and i + 1 < len(text):
            current += text[i : i + 2]
            i += 2
            continue
        if ch == "'":
            quoted = not quoted
        elif not quoted and ch == "(":
            depth += 1
        elif not quoted and ch == ")":
            depth = max(0, depth - 1)
        if ch == "|" and not quoted and depth == 0:
            parts.append(current.strip())
            current = ""
        else:
            current += ch
        i += 1
    parts.append(current.strip())
    return [part for part in parts if part]


def operator_name(segment: str) -> str | None:
    """Return the operator a segment names, or None when it is a selector."""
    if segment.startswith("$") or segment[0] in ".#[:*":
        return None
    call = re.match(r"([A-Za-z][A-Za-z0-9]*)\(", segment)
    if call and segment.endswith(")"):
        return call.group(1)
    if re.fullmatch(r"[A-Za-z0-9]+", segment):
        if segment in OPERATORS:
            return segment
        return None if segment.lower() in HTML_TAGS else segment
    return None


def check_pipeline(report: Report, where: str, text: str) -> list[str]:
    names = []
    for segment in split_pipeline(text):
        name = operator_name(segment)
        if name is None:
            continue
        names.append(name)
        if name not in OPERATORS:
            report.error(where, f"unknown operator `{segment}`: see references/rule-spec.md §6.1")
        elif name in NEED_ARGUMENTS and "(" not in segment:
            report.error(where, f"operator `{name}` needs arguments")
        elif name in {"regex", "match", "replace", "matchesText"}:
            pattern = re.search(r"\(\s*'((?:[^'\\]|\\.)*)'", segment)
            if pattern and re.search(r"\(\?<?[=!]|\\[1-9]", pattern.group(1)):
                report.error(where, f"`{name}` uses look-around or a back-reference, which the regex engine does not support")
    return names


def check_field(report: Report, where: str, name: str, value: object, required: bool) -> None:
    here = f"{where}.{name}"
    if isinstance(value, str):
        names = check_pipeline(report, here, value)
    elif isinstance(value, dict) and "op" not in value:
        for key in value:
            if key not in {"select", "input", "output"}:
                report.error(here, f"unknown key `{key}`; a field has select, input and output")
        select = value.get("select", [])
        names = []
        for branch in [select] if isinstance(select, str) else select:
            names += check_pipeline(report, here, branch)
        steps = value.get("input", [])
        for step in [steps] if isinstance(steps, str) else steps:
            names += check_pipeline(report, here, step)
        output = value.get("output", "takeFirst")
        if output not in {"takeFirst", "all"} and not re.fullmatch(r"join\(.*\)", str(output), re.S):
            report.error(here, f"unknown output `{output}`: use takeFirst, join(sep) or all")
        if required and name not in {"images", "pageList"} and output == "all":
            report.error(here, "a required field must be a single value; `all` produces a list")
    else:
        report.error(here, "a field is a pipeline string or a {select, input, output} object")
        return
    if name in URL_FIELDS and "absUrl" not in names and "http" not in json.dumps(value):
        report.warn(here, "URL field without `absUrl`: relative links will not resolve")


def check_keys(report: Report, where: str, kind: str, value: object) -> None:
    """Warn about keys the engine ignores, here and in the parts below."""
    if isinstance(value, list):
        for index, item in enumerate(value):
            check_keys(report, f"{where}[{index}]", kind, item)
        return
    if not isinstance(value, dict):
        return
    known = KEYS[kind].split()
    for key, item in value.items():
        here = f"{where}.{key}" if where else key
        if key not in known:
            if kind == "limits" and key == "maxPages":
                report.warn(where, "maxPages belongs in `paging`; the engine ignores it here")
            elif kind == "imageResolve":
                report.error(here, f"unknown key `{key}`: imageResolve has only request, transport, response and extract")
            elif item is not None:
                report.warn(where or "rule", f"unknown key `{key}`: the engine ignores it")
        elif key == "stages" and isinstance(item, dict):
            for name, stage in item.items():
                if name in STAGES:
                    check_keys(report, f"{here}.{name}", "explore" if name == "explore" else "stage", stage)
        elif key in {"filters", "searchFilters"}:
            check_keys(report, here, "filter", item)
        elif key == "steps":
            check_keys(report, here, "step", item)
        elif key in KEYS and kind != "capabilities":
            check_keys(report, here, key, item)


def templates(value: object):
    if isinstance(value, str):
        yield from (match.strip() for match in re.findall(r"\{\{(.*?)\}\}", value))
    elif isinstance(value, dict):
        for item in value.values():
            yield from templates(item)
    elif isinstance(value, list):
        for item in value:
            yield from templates(item)


def check_request(report: Report, where: str, request: object) -> None:
    if not isinstance(request, dict) or not request.get("url"):
        report.error(where, "request.url is missing")
        return
    for expression in templates(request):
        if expression.split(".")[0] not in NAMESPACES:
            report.error(where, f"unknown template variable {{{{{expression}}}}}: only source, input, vars and filter exist")
    if str(request.get("method", "GET")).upper() not in {"GET", "POST"}:
        report.error(where, "method must be GET or POST")


def check_paging(report: Report, name: str, stage: dict, limits: dict) -> None:
    paging = stage.get("paging")
    if paging is None:
        return
    where = f"stages.{name}.paging"
    mode = paging.get("mode")
    if name == "detail":
        report.error(where, "detail is a single page and cannot be paged")
    if mode not in PAGING_MODES:
        report.error(where, f"unknown mode `{mode}`: use {', '.join(sorted(PAGING_MODES))}")
    if mode == "cursor" and not str(paging.get("cursorPath") or "").strip():
        report.error(where, "cursor mode needs cursorPath")
    selector = str(paging.get("nextSelector") or "").strip()
    if selector:
        names = check_pipeline(report, f"{where}.nextSelector", selector)
        if not {"attr", "regex", "match", "jsonPath", "literal"} & set(names) and not selector.startswith("$"):
            report.error(f"{where}.nextSelector", "produces an element, not an address: end it with `| attr(href) | absUrl`")
    elif mode == "nextSelector" and name == "content":
        report.warn(where, "no nextSelector: the automatic lookup can follow a link to the next entry and join entries together")
    if mode == "urlTemplate" and "input.page" not in json.dumps(stage.get("request") or stage.get("steps") or {}):
        report.warn(where, "urlTemplate mode, but the request never uses {{input.page}}: every page will be the same")
    if name == "explore":
        return
    pages = paging.get("maxPages", 1)
    if pages <= 1:
        report.warn(where, "maxPages is 1 or missing, so only one page is fetched")
    if pages > MAX_PAGES_CEILING:
        report.warn(where, f"maxPages is capped at {MAX_PAGES_CEILING}")
    if limits.get("maxRequests") is not None and limits["maxRequests"] < pages:
        report.warn(f"stages.{name}.limits", f"maxRequests {limits['maxRequests']} stops paging before maxPages {pages}")


def check_steps(report: Report, where: str, steps: list) -> dict:
    """Check hand-written steps and return the emit step's fields."""
    emitted: dict = {}
    for step in steps:
        here = f"{where}.steps[{step.get('id')}]"
        kind = step.get("type")
        if kind not in {"request", "extract", "transform", "emit"}:
            report.error(here, f"unknown step type `{kind}`")
        if kind == "request":
            check_request(report, here, step.get("request"))
        if step.get("saveAs") not in (None, "vars"):
            report.warn(here, 'saveAs only works with the literal "vars"; nothing can read any other name')
        for name, value in ((step.get("extract") or {}).get("fields") or {}).items():
            check_field(report, here, name, value, False)
        if kind == "emit" and not emitted:
            emitted = step.get("fields") or {}
    if not any(step.get("type") == "emit" for step in steps):
        report.error(where, "steps need an `emit` step that produces the stage's fields")
    return emitted


def check_stage(report: Report, name: str, stage: dict, content_type: str) -> None:
    where = f"stages.{name}"
    limits = stage.get("limits") or {}
    if stage.get("steps") is not None:
        steps = stage["steps"]
        if any(stage.get(key) for key in ("request", "extract")):
            report.warn(where, "`steps` replaces the stage's own request and extract; they are ignored")
        fields = check_steps(report, where, steps)
        request_count = sum(step.get("type") == "request" for step in steps) + bool(stage.get("request"))
        extract: dict = {}
    else:
        check_request(report, where, stage.get("request"))
        extract = stage.get("extract") or {}
        fields = extract.get("fields") or {}
        request_count = 1
    if request_count > limits.get("maxRequests", DEFAULT_MAX_REQUESTS):
        report.error(where, f"{request_count} request steps exceed limits.maxRequests")

    if name in LIST_STAGES and stage.get("steps") is None and not extract.get("list"):
        report.warn(where, "a list stage usually needs extract.list")
    if name not in LIST_STAGES and extract.get("reverse"):
        report.error(where, "extract.reverse only applies to search, explore and toc")
    if extract.get("list"):
        check_pipeline(report, f"{where}.extract.list", extract["list"])

    if name == "content":
        two_hop = stage.get("imageResolve") is not None
        required = ["text"] if content_type == "document" else ["pageList" if two_hop else "images"]
    else:
        required = list(REQUIRED[name])
    for field in required:
        if field not in fields:
            report.error(where, f"missing required field `{field}`")
    for field in ((stage.get("normalize") or {}).get("required")) or []:
        if field not in fields:
            report.error(where, f"normalize.required names `{field}`, which the stage does not produce")
    for field in STRONG.get(name, []):
        if field not in fields:
            report.warn(where, f"no `{field}`: extract it if the page shows it")
    for field, value in fields.items():
        check_field(report, where, field, value, field in required)

    for key, ceiling in CEILINGS.items():
        if limits.get(key, 0) > ceiling:
            report.warn(f"{where}.limits", f"{key} is capped at {ceiling}")
    check_paging(report, name, stage, limits)
    check_image_resolve(report, name, stage, content_type, fields)
    if name == "explore":
        check_categories(report, f"{where}.categories", stage.get("categories"))


def check_categories(report: Report, where: str, categories: object) -> None:
    for index, category in enumerate(categories if isinstance(categories, list) else []):
        url = category.get("url") if isinstance(category, dict) else None
        for expression in templates(url):
            if expression != "source.baseUrl":
                report.warn(f"{where}[{index}].url", f"{{{{{expression}}}}} is sent as written: a category address takes only {{{{source.baseUrl}}}}")


def check_image_resolve(report: Report, name: str, stage: dict, content_type: str, fields: dict) -> None:
    second = stage.get("imageResolve")
    if second is None:
        return
    where = f"stages.{name}.imageResolve"
    if name != "content" or content_type != "gallery":
        report.error(where, "imageResolve only applies to the content stage of a gallery")
    if "images" in fields:
        report.error(where, "produce either images or pageList + imageResolve, not both")
    check_request(report, where, second.get("request"))
    resolved = (second.get("extract") or {}).get("fields") or {}
    if "imageUrl" not in resolved:
        report.error(where, "imageResolve must produce `imageUrl`")
    for field, value in resolved.items():
        check_field(report, where, field, value, field == "imageUrl")


def check_filters(report: Report, where: str, filters: list, used: set[str]) -> None:
    seen = set()
    for item in filters:
        identifier = str(item.get("id") or "").strip()
        if not identifier:
            report.error(where, "a filter needs an id")
            continue
        if identifier in seen:
            report.error(where, f"duplicate filter id `{identifier}`")
        seen.add(identifier)
        if item.get("type") not in FILTER_TYPES:
            report.error(where, f"filter `{identifier}`: type must be one of {', '.join(sorted(FILTER_TYPES))}")
        if item.get("type") in {"dropdown", "checkbox"} and not item.get("options"):
            report.error(where, f"filter `{identifier}` needs options")
        for option in item.get("options") or []:
            label = option if isinstance(option, str) else option.get("label", "")
            if not str(label).strip():
                report.error(where, f"filter `{identifier}` has an option with no label")
    for identifier in sorted(seen - used):
        report.warn(where, f"filter `{identifier}` is declared but no template uses {{{{filter.{identifier}}}}}")
    for identifier in sorted(used - seen):
        report.warn(where, f"{{{{filter.{identifier}}}}} is used but not declared; it renders as an empty string")


def filter_uses(value: object) -> set[str]:
    return {text.split(".")[1] for text in templates(value) if text.startswith("filter.")}


def check_verify(report: Report, rule: dict) -> None:
    stages, content_type = rule.get("stages") or {}, rule.get("contentType")
    for name, contract in (rule.get("verify") or {}).items():
        where = f"verify.{name}"
        if name not in {"search", "detail", "toc", "content"}:
            report.error(where, "verify covers search, detail, toc and content only")
            continue
        for key in set(contract) - VERIFY_KEYS:
            report.error(where, f"unknown key `{key}`")
        if name != "content" and {"expectMinChars", "expectMinImages"} & set(contract):
            report.error(where, "expectMinChars and expectMinImages belong to content")
        if name == "content":
            wrong = "expectMinImages" if content_type == "document" else "expectMinChars"
            if wrong in contract:
                report.error(where, f"{wrong} does not apply to contentType {content_type}")
        bounds = contract.get("expectItems")
        if bounds is None:
            continue
        if name in {"detail", "content"}:
            report.error(where, "expectItems needs a list stage; this one produces a single object")
        elif not isinstance(bounds, list) or len(bounds) != 2:
            report.error(where, "expectItems is [min, max]; use null for no bound")
        else:
            low, high = bounds
            if low is not None and high is not None and low > high:
                report.error(where, f"expectItems [{low}, {high}] is an empty range")
            stage = stages.get(name) or {}
            limits = stage.get("limits") or {}
            cap = limits.get("maxOutputItems")
            if stage.get("paging") and cap is not None and low is not None and low > cap:
                report.error(where, f"at least {low} items can never be met: the stage keeps {cap} (limits.maxOutputItems)")


def check_script_markers(report: Report, value: object, where: str) -> None:
    if isinstance(value, str):
        for marker in SCRIPT_MARKERS:
            if marker in value.lower():
                report.error(where, f"contains `{marker.strip()}`: text that looks like script is rejected anywhere in a rule, comments included")
    elif isinstance(value, dict):
        for key, item in value.items():
            if key.lower() in SCRIPT_KEYS:
                report.error(f"{where}.{key}", "scripting is not supported")
            check_script_markers(report, item, f"{where}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            check_script_markers(report, item, f"{where}[{index}]")


def check_rule(rule: object) -> Report:
    report = Report()
    if not isinstance(rule, dict):
        report.error("rule", "a rule is one JSON object")
        return report
    for key in ("name", "baseUrl", "contentType"):
        if not rule.get(key):
            report.error(key, "required")
    content_type = rule.get("contentType")
    if content_type not in {"document", "gallery"}:
        report.error("contentType", "must be document or gallery")
    if rule.get("runtimeProfile", "storeSafe") != "storeSafe":
        report.error("runtimeProfile", "storeSafe is the only profile")
    if not (rule.get("defaults") or {}).get("rateLimit"):
        report.warn("defaults.rateLimit", "not set: give the site a minimum gap between requests, in ms")
    if ((rule.get("defaults") or {}).get("fetcher")) == "webView":
        report.warn("defaults.fetcher", "every request will open a browser page; set it on the stage that needs rendering")

    check_keys(report, "", "rule", rule)
    stages = rule.get("stages") or {}
    for name in set(stages) - set(STAGES):
        report.error(f"stages.{name}", f"unknown stage; stages are {', '.join(STAGES)}")
    if not stages:
        report.error("stages", "a rule needs at least one stage")
    for name in STAGES:
        if stages.get(name) is not None:
            check_stage(report, name, stages[name], str(content_type))
    for name in ("search", "explore"):
        declared = (rule.get("capabilities") or {}).get(name)
        if declared is True and stages.get(name) is None:
            report.error("capabilities", f"declares {name}, but there is no stages.{name}")
        if declared is False and stages.get(name) is not None:
            report.error("capabilities", f"says {name} is false, but stages.{name} exists")

    elsewhere = filter_uses({key: value for key, value in rule.items() if key != "stages"})
    check_filters(report, "searchFilters", rule.get("searchFilters") or [], filter_uses(stages.get("search")) | elsewhere)
    explore = stages.get("explore") or {}
    check_filters(report, "stages.explore.filters", explore.get("filters") or [], filter_uses(explore))
    check_verify(report, rule)
    check_script_markers(report, rule, "rule")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check content extraction rules without sending a request.",
        epilog="Exit codes: 0 no errors, 1 errors found, 2 unreadable file.",
    )
    parser.add_argument("rules", nargs="+", metavar="RULE.json")
    parser.add_argument("--json", action="store_true", help="print one JSON object per file")
    args = parser.parse_args()
    status = 0
    for path in args.rules:
        try:
            with open(path, encoding="utf-8") as handle:
                rule = json.load(handle)
        except (OSError, ValueError) as error:
            print(f"{path}: cannot read: {error}", file=sys.stderr)
            status = 2
            continue
        report = check_rule(rule)
        if args.json:
            print(json.dumps({"file": path, "ok": not report.failed, "findings": report.items}, ensure_ascii=False))
        else:
            for item in report.items:
                print(f"{path}: {item['level']}: {item['where']}: {item['message']}")
            print(f"{path}: {'FAILED' if report.failed else 'OK'}")
        if report.failed:
            status = max(status, 1)
    return status


if __name__ == "__main__":
    sys.exit(main())
