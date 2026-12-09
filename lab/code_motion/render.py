"""Render kuafu.html (option C, code only) in headless Chrome.

  render.py still out.png [t]        one frame at time t (seconds)
  render.py anim out.mp4 secs        frames piped to ffmpeg at 24 fps
  render.py frames DIR start end     PNG frames start..end-1 (run several at once to use every core)

CHROME_PATH picks a Chrome binary; otherwise Playwright's own Chromium (`playwright install chromium`).
"""
import base64, os, subprocess, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

HERE = Path(__file__).parent


def main():
    mode, out = sys.argv[1], sys.argv[2]
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get("CHROME_PATH") or None, args=["--no-sandbox"])
        page = b.new_page(viewport={"width": 1376, "height": 768})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto((HERE / "kuafu.html").as_uri())
        page.wait_for_function("window.ready === true", timeout=60000)
        if errors:
            sys.exit("page error: " + errors[0])
        if mode == "still":
            t = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0
            t0 = time.time()
            url = page.evaluate(f"renderFrame({t})")
            Path(out).write_bytes(base64.b64decode(url.split(",", 1)[1]))
            print(f"rendered in {time.time() - t0:.2f}s")
        elif mode == "frames":
            a, z = int(sys.argv[3]), int(sys.argv[4])
            Path(out).mkdir(exist_ok=True)
            for i in range(a, z):
                url = page.evaluate(f"renderFrame({i / 24})")
                (Path(out) / f"f{i:04d}.png").write_bytes(base64.b64decode(url.split(",", 1)[1]))
        else:
            secs, fps = float(sys.argv[3]), 24
            ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(fps), "-i", "-",
                                   "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
            t0 = time.time()
            for i in range(int(secs * fps)):
                url = page.evaluate(f"renderFrame({i / fps})")
                ff.stdin.write(base64.b64decode(url.split(",", 1)[1]))
            ff.stdin.close(); ff.wait()
            print(f"{int(secs * fps)} frames in {time.time() - t0:.1f}s")
        if errors:
            print("page errors:", errors[:3])
        b.close()


main()
