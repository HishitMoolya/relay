"""Optional Playwright smoke test. Uses an isolated copy of Relay with no personal data."""
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import os
import subprocess
import sys
from playwright.sync_api import sync_playwright


def smoke():
    root = Path(__file__).resolve().parents[1]
    with TemporaryDirectory() as temp, sync_playwright() as p:
        for name in ["relay","web"]:
            shutil.copytree(root/name,Path(temp)/name)
        shutil.copy(root/"run.py",temp)
        with subprocess.Popen([sys.executable,"run.py","--port","0","--no-browser"],
                              cwd=temp,env=dict(os.environ,FREELLMAPI_KEY="fixture"),stdout=subprocess.PIPE,text=True) as process:
            try:
                url = process.stdout.readline().split()[4]
                browser = p.chromium.launch(executable_path=os.getenv("RELAY_TEST_CHROMIUM") or None)
                page = browser.new_page(viewport={"width":1360,"height":840})
                errors = []
                page.on("pageerror",lambda err:errors.append(str(err)))
                page.set_default_timeout(10000)
                page.goto(url)
                page.wait_for_selector("canvas")
                page.locator("#availability").wait_for()
                page.fill("textarea", "Unsent draft")
                page.click("[data-page=Tasks]")
                page.locator("#add").wait_for()
                page.click("[data-page=Chat]")
                page.locator("canvas").wait_for()
                assert page.input_value("textarea") == "Unsent draft"
                page.keyboard.press("Control+k")
                page.fill("#filter", "unmatched-query")
                page.locator("#no-tools").wait_for()
                page.fill("#filter", "tasks")
                page.locator("[data-tool=tasks]").wait_for()
                assert page.locator("[data-tool=read]").is_hidden()
                page.keyboard.press("Escape")
                page.click("#model")
                page.select_option("#routes","auto:fast")
                assert page.locator("[data-action=use-model]").is_disabled()
                page.check("#allow-gateway")
                page.click("[data-action=use-model]")
                assert "auto:fast" in page.locator("#model").inner_text()
                page.fill("textarea","/task Prepare demo")
                page.keyboard.press("Enter")
                page.get_by_text("Approve once").wait_for()
                assert "FreeLLMAPI" in page.locator(".review").inner_text()
                assert page.locator(".review dd").inner_text() == "Prepare demo"
                page.locator(".review summary").click()
                assert '"text": "Prepare demo"' in page.locator(".review pre").inner_text()
                page.get_by_text("Approve once").click()
                page.wait_for_selector(".result")
                assert "Task added" in page.locator(".receipt").inner_text()
                page.click("nav [data-page=Tasks]")
                page.get_by_role("checkbox",name="Toggle task").check()
                page.locator(".done").wait_for()
                page.click("#new")
                page.locator("canvas").wait_for()
                assert "FreeLLMAPI" not in page.locator("#model").inner_text()
                page.set_viewport_size({"width":390,"height":844})
                for width in (320, 390, 768, 1024, 1440):
                    page.set_viewport_size({"width":width,"height":844})
                    assert page.locator("main").evaluate("el => el.scrollWidth <= el.clientWidth"), width
                page.set_viewport_size({"width":390,"height":844})
                page.click("header .menu")
                page.click(".foot")
                page.locator("#local-status").wait_for()
                page.click("[data-action=check-model]")
                page.click("header .menu")
                page.click("#new")
                page.locator("canvas").wait_for()
                page.click("[data-action=tools]")
                page.click("[data-tool=tasks]")
                page.keyboard.press("Enter")
                page.locator(".result").wait_for()
                assert "Prepare demo" in page.locator(".result").inner_text()
                page.click("header .menu")
                page.click("#new")
                page.click("[data-fill='/task ']")
                page.keyboard.type("Do not save")
                page.keyboard.press("Enter")
                page.get_by_text("Decline", exact=True).click()
                page.locator(".assistant").wait_for()
                page.click("header .menu")
                page.click("nav [data-page=Tasks]")
                page.locator("#add").wait_for()
                assert page.locator(".list .card").count() == 1
                assert not errors, errors
                browser.close()
            finally:
                process.terminate()


if __name__=="__main__":
    smoke()
