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

# ---------------- CONFIG ----------------
GRID_SIZE = 40
CELL_PIX = 24                    # 40*24 = 960px final canvas size
DATA_JSON = "vishnu_sahasranama_1000.json"

# Prefer an image in repo/images; fallback to uploaded session file path if present
DEFAULT_LOCAL_IMG = "images/vishnu_mandala.png"
FALLBACK_UPLOADED = "/mnt/data/A_mandala-style_digital_illustration_features_Lord.png"

VISHNU_IMAGE_PATH = DEFAULT_LOCAL_IMG if os.path.exists(DEFAULT_LOCAL_IMG) else (
    FALLBACK_UPLOADED if os.path.exists(FALLBACK_UPLOADED) else None
)

st.set_page_config(page_title="Vishnu Sahasranama Wordsearch (40×40)", layout="wide")

# ----------------- PWA manifest + SW registration -----------------
st.markdown(
    """
<link rel="manifest" href="manifest.json">
<script>
if ('serviceWorker' in navigator) {
  window.addEventListener('load', function() {
    navigator.serviceWorker && navigator.serviceWorker.register('/sw.js').catch(e => console.warn('SW failed', e));
  });
}
</script>
""",
    unsafe_allow_html=True,
)

# ----------------- Load JSON -----------------
if not os.path.exists(DATA_JSON):
    st.error(f"Missing {DATA_JSON}. Please put your consolidated 1000-name JSON in the app folder.")
    st.stop()

with open(DATA_JSON, "r", encoding="utf-8") as f:
    all_names = json.load(f)

# ----------------- Pagination -----------------
NAMES_PER_PAGE = 50
total_pages = (len(all_names) + NAMES_PER_PAGE - 1) // NAMES_PER_PAGE
page = st.sidebar.number_input("Page", min_value=1, max_value=total_pages, value=1, step=1)
start_idx = (page - 1) * NAMES_PER_PAGE
page_items = all_names[start_idx:start_idx + NAMES_PER_PAGE]

names = [it.get("english_name") or it.get("name") or "" for it in page_items]
meanings = [it.get("meaning", "") for it in page_items]

# ----------------- Helpers -----------------
def sanitize(word):
    return "".join(ch for ch in (word or "").upper() if ch.isalpha())

def generate_filled_grid(words, size=GRID_SIZE, max_attempts=800):
    """
    Word-search placement for given words into size x size grid.
    Returns grid (list of lists) and skipped words.
    """
    grid = [['' for _ in range(size)] for _ in range(size)]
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
            # compute valid start ranges:
            if dr == 1:
                r_min, r_max = 0, size - len(word)
            elif dr == -1:
                r_min, r_max = len(word) - 1, size - 1
            else:
                r_min, r_max = 0, size - 1
            if dc == 1:
                c_min, c_max = 0, size - len(word)
            elif dc == -1:
                c_min, c_max = len(word) - 1, size - 1
            else:
                c_min, c_max = 0, size - 1
            if r_min > r_max or c_min > c_max:
                continue
            r0 = random.randint(r_min, r_max)
            c0 = random.randint(c_min, c_max)
            collision = False
            for i, ch in enumerate(word):
                r = r0 + dr * i
                c = c0 + dc * i
                if grid[r][c] not in ('', ch):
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

    # fill remaining
    letters = string.ascii_uppercase
    for r in range(size):
        for c in range(size):
            if grid[r][c] == '':
                grid[r][c] = random.choice(letters)
    return grid, skipped

# ----------------- Draw overlay server-side (for PNG download) -----------------
def draw_overlay_image(grid, background_path, cell_px=CELL_PIX, line_color=(0,0,0), line_width=1, font_path=None):
    size = len(grid)
    out_px = size * cell_px

    # load / fallback background
    try:
        if background_path and os.path.exists(background_path):
            bg = Image.open(background_path).convert("RGBA")
        else:
            raise FileNotFoundError
    except Exception:
        bg = Image.new("RGBA", (out_px, out_px), (255,255,255,255))

    bg = bg.resize((out_px, out_px), Image.LANCZOS)
    canvas = Image.new("RGBA", (out_px, out_px), (0,0,0,0))
    draw = ImageDraw.Draw(canvas)

    # draw letters and grid lines
    font_size = int(cell_px * 0.6)
    try:
        pil_font = ImageFont.truetype("DejaVuSans-Bold.ttf", font_size)
    except Exception:
        pil_font = ImageFont.load_default()

    # optionally draw light background overlay so letters readable
    # draw grid lines first (light)
    for i in range(size + 1):
        y = i * cell_px
        draw.line([(0, y), (out_px, y)], fill=line_color, width=line_width)
        x = i * cell_px
        draw.line([(x, 0), (x, out_px)], fill=line_color, width=line_width)

    # draw letters centered
    for r in range(size):
        for c in range(size):
            ch = grid[r][c]
            cx = c * cell_px + cell_px / 2
            cy = r * cell_px + cell_px / 2
            try:
                bbox = draw.textbbox((0, 0), ch, font=pil_font)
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

# ----------------- PDF generation (server-side) -----------------
def generate_page_pdf(names_list, meanings_list, page_num, grid):
    filename = f"vishnu_page_{page_num}.pdf"
    c = canvas.Canvas(filename, pagesize=letter)
    c.setFont("Helvetica-Bold", 14)
    c.drawString(30, 780, f"Vishnu Sahasranama — Page {page_num}")
    c.setFont("Helvetica", 10)
    y = 760
    for i, (n, m) in enumerate(zip(names_list, meanings_list), start=1):
        line = f"{i}. {n} — {m}"
        c.drawString(30, y, line[:120])
        y -= 12
        if y < 120:
            c.showPage()
            c.setFont("Helvetica", 10)
            y = 760
    c.showPage()
    c.setFont("Courier", 8)
    y = 750
    for row in grid:
        c.drawString(30, y, " ".join(row))
        y -= 8
        if y < 40:
            c.showPage()
            y = 750
    c.save()
    return filename

# ----------------- Generate grid and overlay image bytes -----------------
grid, skipped = generate_filled_grid(names, size=GRID_SIZE)
if skipped:
    st.warning(f"Some words could not be placed and were skipped: {skipped}")

# Build the PNG bytes (server-side) for download and also to embed as background image for the interactive HTML
png_bytes = draw_overlay_image(grid, VISHNU_IMAGE_PATH, cell_px=CELL_PIX, line_color=(0,0,0), line_width=1)

# We will embed this PNG into the interactive HTML as a data URL to simplify client-side overlay
b64_png = base64_png = None
try:
    import base64
    b64_png = base64.b64encode(png_bytes.getvalue()).decode('utf-8')
    base64_png = f"data:image/png;base64,{b64_png}"
except Exception:
    base64_png = None

# ----------------- Build interactive HTML with JS -----------------
# This HTML renders the PNG as background, draws a transparent clickable layer of cells,
# handles selection, validating words, blue highlight for active cells,
# green highlight + lock on found words, strike-through clues, sounds, confetti, and localStorage persistence.

# Prepare uppercase words list for matching
words_upper = [sanitize(w) for w in names]

# Prepare clues html (client-side) and map index->word
clues_html = ""
for idx, (orig, meaning) in enumerate(zip(names, meanings)):
    # wrap meaning for readability (wrap server-side for initial display too if needed)
    wrapped = "<br>".join(textwrap.wrap(meaning, width=40))
    clues_html += f'<div class="clue" id="clue-{idx}"><span class="clue-text">{idx+1}. {orig}</span><div class="meaning">{wrapped}</div></div>\n'

# Build grid letters as JS 2D array
grid_js_array = "[\n" + ",\n".join(["[" + ",".join(f"'{cell}'" for cell in row) + "]" for row in grid]) + "\n]"

# Interactive HTML/CSS/JS
interactive_html = f"""
<!doctype html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Vishnu Sahasranama Wordsearch - Interactive</title>
<style>
  body{{font-family: Arial, Helvetica, sans-serif; margin:8px;}}
  .board-wrapper{{position:relative; width:960px; max-width:100%; margin:auto;}}
  .bg-img{{width:100%; display:block;}}
  .grid-layer{{position:absolute; top:0; left:0; width:100%; height:100%;}}
  .cell{{position:absolute; box-sizing:border-box; border:1px solid rgba(0,0,0,0.12); display:flex; align-items:center; justify-content:center; font-weight:700; font-family:monospace; user-select:none; cursor:pointer;}}
  .cell.active{{background:#2196F3; color:white;}}    /* blue */
  .cell.found{{background:#4CAF50; color:white;}}     /* green */
  .clues{{max-width:960px; margin:12px auto;}}
  .clue{{padding:8px; border-bottom:1px solid #eee;}}
  .clue.found .clue-text{{text-decoration:line-through; color:#2196F3; font-weight:bold;}}
  .controls{{max-width:960px; margin:12px auto; display:flex; gap:8px;}}
  .btn{{padding:8px 12px; border-radius:6px; background:#0d6efd; color:white; border:none; cursor:pointer;}}
  @media (max-width:600px) {{
    .board-wrapper{{width:100%}}
  }}
</style>
</head>
<body>
  <div class="controls">
    <button class="btn" id="resetBtn">Reset Selection</button>
    <button class="btn" id="clearFoundBtn">Clear Found</button>
    <button class="btn" id="downloadPngBtn">Download PNG</button>
  </div>

  <div class="board-wrapper" id="board">
    <img src="{base64_png if base64_png else ''}" class="bg-img" id="bg" />
    <div class="grid-layer" id="gridLayer"></div>
  </div>

  <div class="clues" id="clueList">
    <h3>Clues</h3>
    {clues_html}
  </div>

  <audio id="correctSound" preload="auto">
    <source src="sounds/correct.mp3" type="audio/mpeg">
  </audio>
  <audio id="wrongSound" preload="auto">
    <source src="sounds/incorrect.mp3" type="audio/mpeg">
  </audio>

<script src="https://cdn.jsdelivr.net/npm/canvas-confetti@1.6.0/dist/confetti.browser.min.js"></script>
<script>
const GRID_SIZE = {GRID_SIZE};
const CELL_PIX = {CELL_PIX};
const grid = {grid_js_array};
const words = {json.dumps(words_upper)};
const board = document.getElementById('board');
const layer = document.getElementById('gridLayer');
const bg = document.getElementById('bg');
const correctSound = document.getElementById('correctSound');
const wrongSound = document.getElementById('wrongSound');

const foundKey = 'vishnu_found_page_{page}';
let found = JSON.parse(localStorage.getItem(foundKey) || '[]'); // list of words found
let active = []; // selected cells as [ [r,c], ... ]

// set up cell positions & elements
function buildGrid(){{
  layer.innerHTML = '';
  const rect = bg.getBoundingClientRect();
  const w = rect.width;
  const h = rect.height;
  const cellW = w / GRID_SIZE;
  const cellH = h / GRID_SIZE;
  for(let r=0;r<GRID_SIZE;r++){{
    for(let c=0;c<GRID_SIZE;c++){{
      const el = document.createElement('div');
      el.className = 'cell';
      el.dataset.r = r;
      el.dataset.c = c;
      el.textContent = grid[r][c];
      el.style.width = cellW + 'px';
      el.style.height = cellH + 'px';
      el.style.left = (c*cellW) + 'px';
      el.style.top = (r*cellH) + 'px';
      el.style.fontSize = Math.floor(cellW*0.45) + 'px';
      el.id = el.id = "cell-" + r + "-" + c;
      el.addEventListener('click', () => onCellClick(r,c));
      layer.appendChild(el);
    }}
  }}
  applyFound();
}}

function applyFound(){{
  // mark found cells green
  // found is list of objects: {{word: 'ABC', coords: [[r,c],...]}}
  document.querySelectorAll('.cell').forEach(el => el.classList.remove('found','active'));
  // re-mark found
  for(const f of found){{
    for(const [r,c] of f.coords){{
      const id = "cell-" + r + "-" + c;
      const el = document.getElementById(id);
      if(el) el.classList.add('found');
    }}
    // strike clue
    const idx = f.idx;
    const clueEl = document.getElementById(`clue-${idx}`);
    if(clueEl) clueEl.classList.add('found');
  }}
}}

function onCellClick(r,c){{
  const id = "cell-" + r + "-" + c;
  const el = document.getElementById(id);
  if(el.classList.contains('found')) return; // locked
  // toggle cell in active selection
  const foundIndex = active.findIndex(([rr,cc]) => rr===r && cc===c);
  if(foundIndex >= 0) {{
    active.splice(foundIndex,1);
    el.classList.remove('active');
  }} else {{
    active.push([r,c]);
    el.classList.add('active');
  }}
  checkActiveWord();
}}

function coordsToWord(coords){{
  return coords.map(([r,c]) => grid[r][c]).join('');
}}

function coordsToReversedWord(coords){{
  return coords.map(([r,c]) => grid[r][c]).reverse().join('');
}}

// attempt to match current selection to any word (forward or backward)
// Accept non-contiguous selection only if they form straight line; here we require linear path
function isLinear(coords){{
  if(coords.length < 2) return true;
  const dr = coords[1][0]-coords[0][0];
  const dc = coords[1][1]-coords[0][1];
  for(let i=2;i<coords.length;i++){{
    if(coords[i][0]-coords[i-1][0] !== dr || coords[i][1]-coords[i-1][1] !== dc) return false;
  }}
  return true;
}}

function checkActiveWord(){{
  if(active.length < 2) return;
  if(!isLinear(active)) return; // require straight line selection
  const w = coordsToWord(active);
  const wr = w.split('').reverse().join('');
  let matchedIdx = -1;
  for(let i=0;i<words.length;i++){{
    if(words[i] === w || words[i] === wr){{ matchedIdx = i; break; }}
  }}
  if(matchedIdx >= 0){{
    // record found coords (normalize order to match word direction)
    const coords = active.slice();
    if(words[matchedIdx] !== w) coords.reverse(); // ensure coords correspond to forward word
    found.push({{word: words[matchedIdx], coords: coords, idx: matchedIdx}});
    localStorage.setItem(foundKey, JSON.stringify(found));
    // mark found cells
    for(const [r,c] of coords){{
      const el = document.getElementById("cell-" + r + "-" + c);
      if(el){{ el.classList.remove('active'); el.classList.add('found'); }}
    }}
    // strike clue
    const clueEl = document.getElementById("clue-" + matchedIdx);
    if(clueEl) clueEl.classList.add('found');
    // play sound + confetti if page done
    try{{ correctSound.play(); }}catch(e){{}}
    active = [];
    if(found.length === words.length) {{
      confetti({{particleCount:400, spread:160}});
      setTimeout(()=>alert('🎉 All words found on this page!'), 200);
    }}
  }} else {{
    // optional negative feedback (play wrong sound)
    // wrongSound.play();
  }}
}}

// controls
document.getElementById('resetBtn').addEventListener('click', () => {{
  active = [];
  document.querySelectorAll('.cell.active').forEach(e => e.classList.remove('active'));
}});
document.getElementById('clearFoundBtn').addEventListener('click', () => {{
  found = [];
  localStorage.removeItem(foundKey);
  document.querySelectorAll('.clue.found').forEach(e=>e.classList.remove('found'));
  document.querySelectorAll('.cell.found').forEach(e=>e.classList.remove('found'));
}});
document.getElementById('downloadPngBtn').addEventListener('click', () => {{
  // download the base PNG we embedded
  const link = document.createElement('a');
  link.href = '{base64_png if base64_png else ''}';
  link.download = 'vishnu_crossword_page_{page}.png';
  link.click();
}});

// initial build after bg loads
bg.addEventListener('load', () => {{
  buildGrid();
}});

// if bg already loaded (data-uri), build immediately
if(bg.complete) buildGrid();

window.addEventListener('resize', () => {{
  // rebuild positions on resize
  buildGrid();
}});
</script>
</body>
</html>
"""

# ----------------- Render in Streamlit -----------------
st.title("🔱 Vishnu Sahasranama — Interactive Wordsearch (40×40)")
st.write(f"Page {page} — Names {start_idx+1}–{start_idx+len(names)}")
st.components.v1.html(interactive_html, height=1050, scrolling=True)

# ----------------- Server-side download buttons -----------------
st.write("---")
st.download_button("Download PNG (server-side)", data=png_bytes.getvalue(), file_name=f"vishnu_crossword_page_{page}.png", mime="image/png")

pdf_file = generate_page_pdf(names, meanings, page, grid)
with open(pdf_file, "rb") as f:
    st.download_button("Download PDF (server-side)", data=f, file_name=pdf_file, mime="application/pdf")

# ----------------- Show skipped words (server-side) -----------------
if skipped:
    st.warning("Skipped (could not be placed): " + ", ".join(skipped))

# ----------------- Notes -----------------
st.info("Click cells directly in the crossword. Selected cells highlight blue; when a word is matched the whole word will lock green and the clue will be struck through in blue. Progress is saved in your browser's localStorage for this page.")







