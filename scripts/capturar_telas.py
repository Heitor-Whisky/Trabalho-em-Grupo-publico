"""Screenshots of the running Streamlit app through the Chrome DevTools Protocol (headless Chrome, real time).

usage: python scripts/capturar_telas.py <base_url> <out_dir> <scheme light|dark> <page_path> [<page_path> ...]
Each page is loaded, given time to render, scrolled through (full-page capture) and saved as <scheme>_<name>.png.
"""
import asyncio
import base64
import json
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import websockets

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PORT = 9333


async def main(base, out, scheme, pages, width=1440, height=1000, wait=9.0):
    profile = tempfile.mkdtemp(prefix="cdp_")
    proc = subprocess.Popen([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--remote-debugging-port={PORT}",
                             f"--user-data-dir={profile}", f"--window-size={width},{height}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                targets = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json"))
                break
            except OSError:
                time.sleep(0.2)
        target = next(t for t in targets if t["type"] == "page")
        async with websockets.connect(target["webSocketDebuggerUrl"], max_size=200_000_000) as ws:
            counter = 0

            async def call(method, **params):
                nonlocal counter
                counter += 1
                my = counter
                await ws.send(json.dumps(dict(id=my, method=method, params=params)))
                while True:
                    message = json.loads(await ws.recv())
                    if message.get("id") == my:
                        return message.get("result", {})

            await call("Page.enable")
            await call("Emulation.setEmulatedMedia", features=[dict(name="prefers-color-scheme", value=scheme)])
            await call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=False)
            for page in pages:
                await call("Page.navigate", url=base.rstrip("/") + "/" + page.lstrip("/"))
                await asyncio.sleep(wait)
                metrics = await call("Runtime.evaluate", expression=(
                    "Math.max(...[...document.querySelectorAll('section.stMain, [data-testid=stMain], .main, body')]"
                    ".map(e => e.scrollHeight))"), returnByValue=True)
                full = int(metrics.get("result", {}).get("value") or height)
                full = max(height, min(full, 6000))
                await call("Emulation.setDeviceMetricsOverride", width=width, height=full, deviceScaleFactor=1, mobile=False)
                await asyncio.sleep(1.5)
                shot = await call("Page.captureScreenshot", format="png")
                name = (page.strip("/") or "inicio").replace("/", "_").split("?")[0]
                Path(out, f"{scheme}_{name}.png").write_bytes(base64.b64decode(shot["data"]))
                await call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=False)
                print("saved", scheme, name, full, flush=True)
    finally:
        proc.kill()


if __name__ == "__main__":
    base, out, scheme, *pages = sys.argv[1:]
    Path(out).mkdir(parents=True, exist_ok=True)
    asyncio.run(main(base, out, scheme, pages))
