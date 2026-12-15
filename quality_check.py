"""Offline smoke checks for a reviewed, self-contained HTML landing page."""
import argparse
import os
import json
import time
from pathlib import Path

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

FIXTURE = """<!doctype html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Fixture</title><main><h1>Teste</h1><button>Começar</button></main></html>"""


def inspect(html, directory, *, visual=False):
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
            context.unroute("**/*")
            context.route("**/*", lambda route: route.fulfill(content_type="text/html", body=html)
                          if route.request.url == "https://preview.invalid/" else route.abort())
            page.goto("https://preview.invalid/", wait_until="load", timeout=10000)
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
            checks["visible_bounds"] = page.evaluate("""() =>
                [...document.querySelectorAll("h1,main p,a[href],button")].every(el=>{
                    const r = el.getBoundingClientRect();
                    return r.width > 0 && r.left >= -1 && r.right <= innerWidth + 1;
                })""")
            page.screenshot(path=str(directory / f"{width}.png"), animations="disabled",
                            full_page=visual, timeout=10000)
            page.keyboard.press("Tab")
            checks["tab"] = page.evaluate("document.activeElement !== document.body")
            if visual:
                keyboard_focus = page.evaluate(
                    """() => {const e=document.activeElement, style=getComputedStyle(e);
                      return e !== document.body && (style.outlineStyle !== 'none' || style.boxShadow !== 'none')}""")
            if html != FIXTURE:
                checks["menu"] = False
                try:
                    cta = page.locator('a[href="#menu"]').first
                    if cta.count():
                        cta.click(timeout=2200)
                        page.wait_for_timeout(800)
                        checks["menu"] = page.evaluate("""() => {
                            const menu=document.querySelector('#menu');
                            return !!menu && location.hash==='#menu' && menu.getBoundingClientRect().top < innerHeight;
                        }""")
                except PlaywrightTimeout:
                    pass
            row = dict(width=width, load_ms=round(ms, 2), js_errors=len(errors), checks=checks)
            if visual:
                animation = """() => [...document.getAnimations()].map(a =>
                    Number(a.effect.getComputedTiming().duration)).filter(Number.isFinite)"""
                motion = page.evaluate(animation)
                page.emulate_media(reduced_motion="reduce")
                reduced = page.evaluate(animation)
                row["visual"] = dict(
                    animation_ms=motion, reduced_animation_ms=reduced,
                    keyboard_focus=keyboard_focus,
                    typography=page.evaluate("() => getComputedStyle(document.querySelector('h1')).fontFamily")
                    if checks["h1"] else None,
                    document_height=page.evaluate("document.documentElement.scrollHeight"),
                )
                if axe := os.environ.get("ECR_AXE_SCRIPT"):
                    page.add_script_tag(path=axe)
                    row["visual"]["axe"] = page.evaluate("""async () => {
                        const run = await axe.run({runOnly: {type: 'tag', values: ['wcag2a','wcag2aa','wcag21aa']}});
                        const summarize = items => items.map(({id, nodes}) => ({id, nodes: nodes.length}));
                        return {violations: summarize(run.violations), incomplete: summarize(run.incomplete)};
                    }""")
            output.append(row)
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
