# Manual pictures

With the repository's npm dependencies, Chrome and uv installed, start
`npx vite --port 1420` at the repository root. In a second terminal there run
`uv run scripts/manual-shots/capture.py`. Stop Vite with Ctrl-C when done.

The script overwrites 14 PNGs at 2× in English. It uses the browser demo for
the task, the WebKit QA gallery for setup and voice, and the product Settings
view with FakeSettingsApi for saved models, ChatGPT and Qwen. No keys or
desktop permissions are needed. The three macOS illustrations use install.html
and the warning icon cropped from the original Not Opened illustration.
