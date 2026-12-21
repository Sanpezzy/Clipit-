#!/bin/sh
set -eu
cd "$(dirname "$0")/../../../.."
out=$(mktemp -d)
echo "$out"
python3 - "$out" <<'PY'
from pathlib import Path
import shutil, sys
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    errors = []
    for width, height in [(1440, 1000), (390, 844)]:
        page = browser.new_page(viewport=dict(width=width, height=height))
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto("http://127.0.0.1:3001/")
        page.get_by_text("System online", exact=True).wait_for(timeout=10000)
        for route in ["command", "discover", "clips", "distribution", "profit", "operations"]:
            page.locator(f'nav [data-page="{route}"]').click()
            page.locator(f'#page-{route}.active').wait_for()
            page.screenshot(path=Path(sys.argv[1]) / f"{route}-{width}.png", full_page=True)
            if page.evaluate("document.documentElement.scrollWidth > innerWidth"):
                errors.append(f"Overflow at {width} on {route}")
        for stage,route in [("rights","operations"), ("analysis","clips"), ("review","clips"), ("delivery","distribution")]:
            page.locator("nav [data-page=command]").click()
            page.locator(f".workflow [data-stage={stage}]").click()
            page.locator(f"#page-{route}.active").wait_for()
        page.close()
    browser.close()
    if errors:
        raise SystemExit(str(errors))
PY
