import json
import math
import os
import random
import subprocess
import sys
from datetime import date

os.environ["GIFOS_GENERAL_COLOR_SCHEME"] = "gruvbox-dark"
os.environ["GIFOS_GRUVBOX-DARK_DEFAULT_COLORS_BG"] = "#0d1117"

import gifos
import imageio_ffmpeg

AMBER = "\x1b[93m"
GREEN = "\x1b[92m"
RED = "\x1b[91m"
CYAN = "\x1b[96m"
GREY = "\x1b[90m"
RESET = "\x1b[0m"

WHITE = "\x1b[37m"

# Pixel K from kua8.lol: (col, row) cells on a 5x7 grid, amber accent pixel top right
K_PIXELS = [(0, 0), (4, 0), (0, 1), (3, 1), (0, 2), (2, 2), (0, 3), (1, 3),
            (0, 4), (2, 4), (0, 5), (3, 5), (0, 6), (4, 6)]
K_ACCENT = (4, 0)


FRAME_MS = 1000 / 15
BG = (13, 17, 23)
WHITE_PX = (237, 237, 237)
ACCENT_PX = (249, 168, 38)
CELL, GAP = 22, 3
PITCH = CELL + GAP


def mix(c1, c2, t):
    return tuple(round(a + (b - a) * t) for a, b in zip(c1, c2))


def make_k_image(path, state):
    """state: list of (x, y, alpha, accent_amount); pixels missing from it are not drawn."""
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (5 * PITCH - GAP, 7 * PITCH - GAP), BG)
    draw = ImageDraw.Draw(img)
    for x, y, alpha, ov in state:
        color = mix(mix(BG, WHITE_PX, alpha), ACCENT_PX, min(1, ov))
        draw.rectangle([x * PITCH, y * PITCH, x * PITCH + CELL - 1, y * PITCH + CELL - 1], fill=color)
    img.save(path)


def k_animate(start, total, pos):
    """Paint the pixel K onto every frame from `start` on, so it never stops moving.

    Intro: pixels pop in at random moments in 3 steps (like the logo on kua8.lol).
    After that: every pixel keeps breathing between shades, and every few seconds a
    glow sweeps across and flashes the pixels amber (like the footer watermark).
    """
    from PIL import Image
    delays = {p: random.uniform(0, 1100) for p in K_PIXELS}
    phase = {p: random.random() for p in K_PIXELS}
    period = {p: random.uniform(1100, 2000) for p in K_PIXELS}
    last_flash = {p: -9999 for p in K_PIXELS}
    radius = PITCH * 3.2
    w, h = 5 * PITCH, 7 * PITCH
    cycle = 75  # frames between sweeps
    for n in range(start + 1, total + 1):
        f = n - start - 1
        now = f * FRAME_MS
        c = f % cycle
        travel = min(1, c / (cycle * 0.6))
        px = -PITCH * 3 + travel * (w + PITCH * 6)
        py = h / 2 + (travel - 0.5) * PITCH * 2
        sweeping = c < cycle * 0.6 + 4
        state = []
        for p in K_PIXELS:
            prog = (now - delays[p]) / 240
            if prog < 0:
                continue
            pop = 0.3 if prog < 0.34 else (0.65 if prog < 0.67 else 1)
            shade = 0.62 + 0.38 * math.sin(2 * math.pi * (now / period[p] + phase[p]))
            cx, cy = p[0] * PITCH + CELL / 2, p[1] * PITCH + CELL / 2
            d = ((cx - px) ** 2 + (cy - py) ** 2) ** 0.5
            g = max(0, 1 - d / radius) if sweeping else 0
            g = g * g * (3 - 2 * g)
            if g > 0.4 and now - last_flash[p] > 1100:
                last_flash[p] = now
            ft = (now - last_flash[p]) / 480
            flash = (1 if ft < 0.5 else 0.35) if 0 <= ft < 1 else 0
            ov = 0.9 * g + flash + (0.55 + 0.3 * shade if p == K_ACCENT else 0)
            state.append((p[0], p[1], pop * max(shade, g), ov * pop))
        make_k_image("k_frame.png", state)
        k = Image.open("k_frame.png")
        path = f"frames/frame_{n}.png"
        with Image.open(path) as base:
            base = base.convert("RGB")
            base.paste(k, pos)
            base.save(path)


def gh_json(path):
    out = subprocess.run(["gh", "api", path], capture_output=True, text=True, check=True, encoding="utf-8")
    return json.loads(out.stdout)


def nectar_stats():
    stars = gh_json("repos/kua8/Nectar")["stargazers_count"]
    releases = gh_json("repos/kua8/Nectar/releases?per_page=100")
    downloads = sum(a["download_count"] for r in releases for a in r["assets"])
    return stars, f"{downloads / 1000:.0f}k"


def boot(t):
    t.toggle_show_cursor(False)
    t.gen_text(f"{AMBER}K8 Modular BIOS v17.0{RESET}", 1)
    t.gen_text(f"Copyright (C) {date.today().year} K8 Systems", 2)
    t.gen_text("Press DEL to enter SETUP", t.num_rows)
    for kb in range(0, 65537, 16384):
        t.delete_row(4)
        t.gen_text(f"Memory Test: {kb}K", 4, count=1, contin=True)
    t.delete_row(4)
    t.gen_text(f"Memory Test: 64K {GREEN}OK{RESET}", 4, count=3, contin=True)
    t.gen_text("Detecting drives...", 6, count=2, contin=True)
    t.gen_text(f"  Primary Master : {RED}None{RESET}", 7, count=2, contin=True)
    t.gen_text(f"  Trades         : {GREEN}All{RESET}", 8, count=8, contin=True)
    t.clear_frame()


def login(t):
    t.gen_text(f"{AMBER}K8 OS v17.0 (tty1){RESET}", 1, count=2)
    t.gen_text("login: ", 3, count=2)
    t.toggle_show_cursor(True)
    t.gen_typing_text("kua8", 3, contin=True)
    t.toggle_show_cursor(False)
    t.gen_text("password: ", 4, count=2)
    t.toggle_show_cursor(True)
    t.gen_typing_text("********", 4, contin=True)
    t.toggle_show_cursor(False)
    t.gen_text(f"{GREY}Welcome back.{RESET}", 6, count=4)


def fetch(t, stars, downloads):
    t.clear_frame()
    t.set_prompt(f"{GREEN}kua8{RESET}@{AMBER}homelab{RESET} ~> ")
    t.gen_prompt(1, count=3)
    col = t.curr_col
    t.toggle_show_cursor(True)
    t.gen_typing_text(f"{RED}neofet", 1, contin=True)
    t.delete_row(1, col)
    t.gen_text(f"{GREEN}neofetch{RESET}", 1, count=3, contin=True)
    t.toggle_show_cursor(False)

    k_start = t._Terminal__frame_count

    rows = [
        ("Site", "kua8.lol"),
        ("Uptime", "17 years"),
        ("Location", "Vienna, Austria"),
        ("Homelab", "Proxmox VE, 20+ self-hosted services"),
        ("Backups", "Acronis"),
        ("Languages", "Rust, TypeScript, C#, Luau, PowerShell"),
        ("Web", "React, Next.js, Tailwind, Node.js"),
        ("Nectar", f"{stars} stars, {downloads} downloads"),
        ("Nexus Mods", "90k downloads"),
        ("Master of", "None"),
    ]
    t.gen_text(f"{AMBER}kua8{RESET}@{AMBER}homelab{RESET}", 3, 24, count=2, contin=True)
    t.gen_text("-" * 12, 4, 24, count=2, contin=True)
    for i, (key, value) in enumerate(rows):
        t.gen_text(f"{CYAN}{key + ':':<12}{RESET}{value}", 5 + i, 24, count=3, contin=True)
    return k_start


def projects(t):
    t.gen_prompt(17, count=3)
    t.toggle_show_cursor(True)
    t.gen_typing_text(f"{GREEN}ls{RESET} projects/", 17, contin=True)
    t.toggle_show_cursor(False)
    t.gen_text(f"{CYAN}nectar/{RESET}      notch and dock for Windows, in Rust and Tauri", 18, count=3)
    t.gen_text(f"{CYAN}homelab/{RESET}     20+ services on Proxmox, see HOMELAB.md", 19, count=3)
    t.gen_text(f"{CYAN}nexus-mods/{RESET}  C# mods for Unity games", 20, count=3)
    t.gen_prompt(22)
    t.toggle_show_cursor(True)
    t.clone_frame(90)


def main():
    output = os.path.abspath(sys.argv[1])
    stars, downloads = nectar_stats()
    random.seed(17)
    t = gifos.Terminal(750, 427, 15, 15)
    t.set_fps(15)
    boot(t)
    login(t)
    k_start = fetch(t, stars, downloads)
    projects(t)
    x1, y1, _, _ = t.cursor_to_box(5, 3, 1, 1, True, True)
    k_animate(k_start, t._Terminal__frame_count, (x1, y1))

    subprocess.run(
        [
            imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error",
            "-r", "15", "-i", "frames/frame_%d.png",
            "-filter_complex", "[0:v] split [a][b];[a] palettegen [p];[b][p] paletteuse",
            output,
        ],
        check=True,
    )


if __name__ == "__main__":
    main()
