# app.py
import streamlit as st
import json
import random
import string
import textwrap
import io
import os
from PIL import Image, ImageDraw, ImageFont
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter

# --- CONFIG ---
GRID_SIZE = 40
CELL_PIX = 48
VISHNU_IMAGE_PATH = "./icons/icon-192.png"
DATA_JSON = "vishnu_sahasranama_1000.json"

st.set_page_config(page_title="Vishnu Sahasranama Crossword (PWA)", layout="wide")

# --- PWA manifest + service worker registration injected into page ---
# The manifest references icons; in local testing they can point to the uploaded path above.
st.markdown(
    f"""
<link rel="manifest" href="manifest.json">
<script>
if ('serviceWorker' in navigator) {{
  window.addEventListener('load', function() {{
    navigator.serviceWorker.register('/sw.js').catch(function(e){{console.warn('SW registration failed:', e)}});
  }});
}}
</script>
""",
    unsafe_allow_html=True,
)

# small install prompt button
st.markdown(
    """
<button onclick="(function(){let e;window.addEventListener('beforeinstallprompt', (evt) => {evt.preventDefault(); e = evt; e.prompt(); e.userChoice.then(()=>console.log('done'));});})()">Install App</button>
""",
    unsafe_allow_html=True,
)

# --- load JSON ---
if not os.path.exists(DATA_JSON):
    st.error(f"Missing {DATA_JSON}. Put your consolidated 1000-name JSON in the app folder.")
    st.stop()
with open(DATA_JSON, "r", encoding="utf-8") as f:
    all_names = json.load(f)

# --- pagination ---
NAMES_PER_PAGE = 50
total_pages = (len(all_names) + NAMES_PER_PAGE - 1) // NAMES_PER_PAGE
page = st.sidebar.number_input("Select Page", min_value=1, max_value=total_pages, value=1, step=1)
start_idx = (page - 1) * NAMES_PER_PAGE
page_items = all_names[start_idx:start_idx + NAMES_PER_PAGE]

names = [it.get("english_name") or it.get("name") or "" for it in page_items]
meanings = [it.get("meaning", "") for it in page_items]

# --- sanitize helper ---
def sanitize(word):
    return "".join(ch for ch in (word or "").upper() if ch.isalpha())

# --- word placement (word-search style) - diagonal/backwards allowed ---
def generate_filled_grid(words, size=GRID_SIZE, max_attempts=500):
    grid = [['' for _ in range(size)] for __ in range(size)]
    skipped = []

    directions = [(0,1),(1,0),(1,1),(-1,1),(0,-1),(-1,0),(-1,-1),(1,-1)]

    for w in words:
        word = sanitize(w)
        if not word:
            continue
        if len(word) > size:
            skipped.append(w)
            continue
        placed = False
        attempts = 0
        while not placed and attempts < max_attempts:
            attempts += 1
            dr, dc = random.choice(directions)
            # compute valid start ranges
            if dr == 1:
                r0_min, r0_max = 0, size - len(word)
            elif dr == -1:
                r0_min, r0_max = len(word) - 1, size - 1
            else:
                r0_min, r0_max = 0, size - 1
            if dc == 1:
                c0_min, c0_max = 0, size - len(word)
            elif dc == -1:
                c0_min, c0_max = len(word) - 1, size - 1
            else:
                c0_min, c0_max = 0, size - 1
            if r0_min > r0_max or c0_min > c0_max:
                continue
            r0 = random.randint(r0_min, r0_max)
            c0 = random.randint(c0_min, c0_max)
            # collision check
            collision = False
            for i, ch in enumerate(word):
                r = r0 + dr * i
                c = c0 + dc * i
                cell = grid[r][c]
                if cell not in ('', ch):
                    collision = True
                    break
            if collision:
                continue
            # place
            for i, ch in enumerate(word):
                r = r0 + dr * i
                c = c0 + dc * i
                grid[r][c] = ch
            placed = True
        if not placed:
            skipped.append(w)

    # fill remaining empty cells with random letters
    letters = string.ascii_uppercase
    for r in range(size):
        for c in range(size):
            if grid[r][c] == '':
                grid[r][c] = random.choice(letters)
    return grid, skipped

# --- robust draw overlay using textbbox / fallback ---
def draw_overlay(grid, background_path, cell_px=CELL_PIX, line_color=(0,0,0), line_width=2, font_path=None):
    size = len(grid)
    out_px = size * cell_px

    try:
        bg = Image.open(background_path).convert("RGBA")
    except Exception:
        bg = Image.new("RGBA", (out_px, out_px), (255,255,255,255))

    bg = bg.resize((out_px, out_px), Image.LANCZOS)
    canvas = Image.new("RGBA", (out_px, out_px), (0,0,0,0))
    draw = ImageDraw.Draw(canvas)

    # draw grid lines
    for i in range(size + 1):
        y = i * cell_px
        draw.line([(0,y),(out_px,y)], fill=line_color, width=line_width)
        x = i * cell_px
        draw.line([(x,0),(x,out_px)], fill=line_color, width=line_width)

    # font
    font_size = int(cell_px * 0.6)
    try:
        pil_font = ImageFont.truetype("DejaVuSans-Bold.ttf", font_size)
    except Exception:
        pil_font = ImageFont.load_default()

    # draw letters centered
    for r in range(size):
        for c in range(size):
            ch = grid[r][c]
            cx = c * cell_px + cell_px/2
            cy = r * cell_px + cell_px/2
            try:
                bbox = draw.textbbox((0,0), ch, font=pil_font)
                w = bbox[2] - bbox[0]
                h = bbox[3] - bbox[1]
            except Exception:
                try:
                    w, h = pil_font.getsize(ch)
                except Exception:
                    w, h = font_size * 0.6, font_size
            draw.text((cx - w/2, cy - h/2), ch, fill=(0,0,0), font=pil_font)

    final = Image.alpha_composite(bg, canvas).convert("RGB")
    buf = io.BytesIO()
    final.save(buf, format="PNG")
    buf.seek(0)
    return buf

# --- generate grid and overlay ---
grid, skipped = generate_filled_grid(names, size=GRID_SIZE)
if skipped:
    st.warning(f"Could not place these words (too long / placement failed): {skipped}")

overlay_png = draw_overlay(grid, VISHNU_IMAGE_PATH, cell_px=CELL_PIX)

# view + download
st.title("🔱 Vishnu Sahasranama Crossword (PWA-ready)")
st.subheader(f"Page {page} — showing up to {len(names)} names")
st.image(overlay_png, use_column_width=True)
st.download_button("Download Crossword PNG", data=overlay_png, file_name=f"vishnu_crossword_page_{page}.png", mime="image/png")

# --- clues section with wrapping at 15 chars per line ---
st.header("Clues")
for i, (orig, meaning) in enumerate(zip(names, meanings), start=1):
    wrapped = "<br>".join(textwrap.wrap(meaning, width=15))
    st.markdown(f"**{i}. {orig}**  \n<span style='font-size:14px'>{wrapped}</span>", unsafe_allow_html=True)

# --- page PDF (server-side simple) ---
def generate_page_pdf(names_list, meanings_list, page_num, grid):
    # Simple PDF generator (text + grid)
    filename = f"vishnu_page_{page_num}.pdf"
    c = canvas.Canvas(filename, pagesize=letter)
    c.setFont("Helvetica-Bold", 14)
    c.drawString(30, 780, f"Vishnu Sahasranama — Page {page_num}")
    c.setFont("Helvetica", 10)
    y = 760
    for i,(n, m) in enumerate(zip(names_list, meanings_list), start=1):
        line = f"{i}. {n} — {m}"
        c.drawString(30, y, line[:100])
        y -= 12
        if y < 120:
            c.showPage()
            c.setFont("Helvetica", 10)
            y = 760
    # Add grid as text on next page
    c.showPage()
    c.setFont("Courier", 8)
    y = 750
    for row in grid:
        c.drawString(30, y, " ".join(row))
        y -= 10
        if y < 40:
            c.showPage()
            y = 750
    c.save()
    return filename

pdf_file = generate_page_pdf(names, meanings, page, grid)
with open(pdf_file, "rb") as f:
    st.download_button("Download Page PDF", f, file_name=pdf_file)

# --- End of app.py ---


