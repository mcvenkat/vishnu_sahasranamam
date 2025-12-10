import streamlit as st
import random
import base64
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------
# CONFIG
# ---------------------------------------------------------
GRID_SIZE = 40
CELL_SIZE = 26  # for screen
PDF_CELL_SIZE = 32  # for PDF export

CLUES = [
    "Vishnu", "Hari", "Kesava", "Govinda", "Madhusudana", "Trivikrama",
    "Vamana", "Sridhar", "Hrishikesha", "Padmanabha", "Narayana", "Damodara"
]

# ---------------------------------------------------------
# PAGE CONFIG + MOBILE ZOOM FIX
# ---------------------------------------------------------
st.set_page_config(
    page_title="Vishnu Sahasranama Wordsearch",
    page_icon="🕉",
    layout="wide"
)

# Enable mobile pinch-zoom
st.markdown("""
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=5.0, user-scalable=yes">
""", unsafe_allow_html=True)

# ---------------------------------------------------------
# GENERATE EMPTY GRID
# ---------------------------------------------------------
def empty_grid(n):
    return [["" for _ in range(n)] for _ in range(n)]

# ---------------------------------------------------------
# PLACE WORDS IN GRID (horizontal or vertical)
# ---------------------------------------------------------
def place_words(words, n=GRID_SIZE):
    grid = empty_grid(n)

    for word in words:
        placed = False
        attempts = 0

        while not placed and attempts < 200:
            attempts += 1

            direction = random.choice(["H", "V"])
            wlen = len(word)

            if direction == "H":
                r = random.randint(0, n-1)
                c = random.randint(0, n - wlen)
                # check
                if all(grid[r][c+i] in ("", word[i]) for i in range(wlen)):
                    for i in range(wlen):
                        grid[r][c+i] = word[i]
                    placed = True

            else:  # vertical
                r = random.randint(0, n - wlen)
                c = random.randint(0, n-1)
                if all(grid[r+i][c] in ("", word[i]) for i in range(wlen)):
                    for i in range(wlen):
                        grid[r+i][c] = word[i]
                    placed = True

        if not placed:
            st.error(f"Could not place word: {word}")

    # Fill blanks
    for r in range(n):
