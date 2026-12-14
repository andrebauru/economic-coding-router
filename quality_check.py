"""Offline smoke checks for a reviewed, self-contained HTML landing page."""
import argparse
import json
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

FIXTURE = """<!doctype html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Fixture</title><main><h1>Teste</h1><button>Começar</button></main></html>"""


def inspect(html, directory):
    output = []
    directory.mkdir(exist_ok=True, parents=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        for width in [360, 768, 1440]:
            context = browser.new_context(viewport={"width": width, "height": 900}, offline=True,
                                          service_workers="block", accept_downloads=False)
            context.route("**/*", lambda route: route.abort())
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda _: errors.append(1))
            start = time.perf_counter()
            page.set_content(html, wait_until="load", timeout=10000)
            page.evaluate("document.fonts.ready")
            ms = (time.perf_counter() - start) * 1000
            checks = page.evaluate("""() => ({
                fits: document.documentElement.scrollWidth <= innerWidth,
                lang: !!document.documentElement.lang,
                title: !!document.title,
                h1: document.querySelectorAll('h1').length === 1,
                alt: !document.querySelector('img:not([alt])'),
                viewport: !!document.querySelector('meta[name=viewport]'),
                controls: !!document.querySelector('button,a[href],input')
            })""")
            page.keyboard.press("Tab")
            checks["tab"] = page.evaluate("document.activeElement !== document.body")
            page.screenshot(path=str(directory / f"{width}.png"), animations="disabled", timeout=10000)
            output.append(dict(width=width, load_ms=round(ms, 2), js_errors=len(errors), checks=checks))
            context.close()
        browser.close()
    (directory / "report.json").write_text(json.dumps(output, indent=2), "utf8")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("html", type=Path, nargs="?")
    parser.add_argument("--output", type=Path, default=Path("quality-results"))
    args = parser.parse_args()
    results = inspect(args.html.read_text("utf8") if args.html else FIXTURE, args.output)
    print(json.dumps(results))
    if not all(all(r["checks"].values()) and not r["js_errors"] for r in results):
        raise SystemExit(1)
