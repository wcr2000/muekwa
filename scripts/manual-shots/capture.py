# /// script
# requires-python = ">=3.12"
# dependencies = ["playwright>=1.50,<2"]
# ///
"""Run against the local Vite development server."""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "demo-grid"))
from appearance import OUT, TASK, URL, shoot


def size(page, width, height):
    page.set_viewport_size({"width": width, "height": height})


def gallery(page, part, screen=None):
    page.goto(f"{URL}qa/overlay-webkit/page/screens.html?part={part}&language=en")
    page.wait_for_function("window.screens?.names")
    if screen:
        page.evaluate("name => screens.draw(name)", screen)
        page.locator("#root > *").first.wait_for()


def settings(page, plan):
    gallery(page, "settings")
    page.evaluate("""async plan => {
        const {FakeSettingsApi} = await import('/tests/fakeSettingsApi.ts');
        const {createSettingsView} = await import('/src/settings/settingsView.ts');
        const api = new FakeSettingsApi();
        api.settings.uiLanguage = 'en';
        if (plan) {
            api.chatgpt.now = api.chatgpt.signedIn;
            api.settings.model = {provider:'chatgpt', model:'gpt-6.1-terra'};
        } else {
            api.settings.model = {provider:'openrouter', model:'qwen/qwen4-35b-a3b'};
            api.brains['qwen-omni'] = {available:false, capUsd:3,
                missing:['DASHSCOPE_API_KEY','DASHSCOPE_REGION','DASHSCOPE_WORKSPACE_ID']};
            api.settings.savedModels = [api.settings.model,
                {provider:'anthropic', model:'claude-haiku-5-5'},
                {provider:'ollama', model:'qwen3.5:9b'}];
        }
        await createSettingsView(document.querySelector('#root'), api, 'models', true, null, false);
        document.querySelector('[data-part=model-form]').open = true;
    }""", plan)


def appearance(page):
    size(page, 760, 560)
    page.goto(URL)
    page.get_by_label("What to do").fill(TASK)
    page.keyboard.press("Enter")
    page.get_by_text("Choosing PDF").wait_for()
    shoot(page, page.locator(".glass").first, "pill.png")
    page.get_by_role("button", name="Expand").click()
    page.get_by_text("Saved Q3-revenue.pdf to Desktop").first.hover()
    page.wait_for_timeout(400)
    shoot(page, page.locator('[data-part="panel"]'), "panel.png")

    gallery(page, "bar", "cloud voice offline")
    shoot(page, page.locator(".glass").first, "voice-recovery.png")

    for name, screen, height in [
        ("setup-start", "what runs the tasks", 585),
        ("setup-permissions", "permissions, one granted", 585),
        ("setup-model", "a cloud model, mac", 696),
        ("setup-custom", "your own server", 635),
        ("chatgpt-setup", "a ChatGPT plan", 550),
    ]:
        size(page, 520, height)
        gallery(page, "setup", screen)
        if name == "setup-model":
            page.locator('input[value=suggested]').check()
            page.evaluate("document.activeElement.blur()")
        page.screenshot(path=OUT / f"{name}.png", full_page=True)

    size(page, 760, 900)
    settings(page, False)
    page.screenshot(path=OUT / "settings-models.png")
    page.locator(".mode-other").evaluate("""node => {
        for (let el = node; el; el = el.parentElement)
            if (el instanceof HTMLDetailsElement) el.open = true;
        node.scrollIntoView({block:'center'});
    }""")
    box = page.locator(".mode-other").bounding_box()
    box["x"] -= 16
    box["width"] += 32
    page.screenshot(path=OUT / "qwen-task-setup.png", clip=box)
    size(page, 850, 950)
    settings(page, True)
    page.get_by_text("Manage usage").wait_for()
    box = page.locator(".pane").bounding_box()
    box["height"] = page.locator("[data-part=model-form]").bounding_box()["height"] + 145
    page.screenshot(path=OUT / "chatgpt-settings.png", clip=box)


def install(page):
    for name in ["macos-1-not-opened", "macos-2-open-anyway", "macos-3-confirm"]:
        page.goto((HERE / "install.html").as_uri() + "#" + name)
        page.locator(":target").screenshot(path=OUT.parent / "install" / f"{name}.png",
                                           omit_background=True)


with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    page = browser.new_page(device_scale_factor=2, locale="en-US", color_scheme="light", permissions=[])
    page.set_default_timeout(8000)
    install(page)
    appearance(page)
    browser.close()
