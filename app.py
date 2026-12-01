import io
import re
import math
import requests
import numpy as np
from PIL import Image, ImageDraw
import streamlit as st
import matplotlib.pyplot as plt
from wordcloud import WordCloud, STOPWORDS

st.set_page_config(page_title="Gutenberg Word Clouds", layout="wide")

BOOKS = {
    "Pride and Prejudice - Jane Austen": 1342,
    "Frankenstein - Mary Shelley": 84,
    "Alice's Adventures in Wonderland - Lewis Carroll": 11,
    "Dracula - Bram Stoker": 345,
    "Moby Dick - Herman Melville": 2701,
    "The Adventures of Sherlock Holmes - Arthur Conan Doyle": 1661,
    "Great Expectations - Charles Dickens": 1400,
    "The Picture of Dorian Gray - Oscar Wilde": 174,
    "Jane Eyre - Charlotte Bronte": 1260,
    "Heart of Darkness - Joseph Conrad": 219,
}


W, H = 1200, 700

def make_mask(shape):
    """Return a numpy mask (255 = empty, 0 = words allowed) or None for rectangle."""
    if shape == "Rectangle":
        return None
    img = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(img)
    cx, cy = W / 2, H / 2
    if shape == "Circle":
        r = min(W, H) / 2 - 10
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=0)
    elif shape == "Oval":
        d.ellipse([20, 20, W - 20, H - 20], fill=0)
    elif shape == "Diamond":
        d.polygon([(cx, 10), (W - 80, cy), (cx, H - 10), (80, cy)], fill=0)
    elif shape == "Triangle":
        d.polygon([(cx, 10), (W - 150, H - 20), (150, H - 20)], fill=0)
    elif shape == "Star":
        R, r = min(W, H) / 2 - 10, min(W, H) / 5
        pts = []
        for i in range(10):
            rad = R if i % 2 == 0 else r
            a = math.pi / 2 + i * math.pi / 5
            pts.append((cx + rad * math.cos(a), cy - rad * math.sin(a)))
        d.polygon(pts, fill=0)
    elif shape == "Heart":
        pts = []
        for i in range(360):
            t = math.radians(i)
            x = 16 * math.sin(t) ** 3
            y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
            pts.append((cx + x * 36, cy - y * 36 + 20))
        d.polygon(pts, fill=0)
    return np.array(img)

def mask_from_upload(file_bytes):
    """Uploaded image: dark/coloured shape on a white background."""
    img = Image.open(io.BytesIO(file_bytes)).convert("L").resize((W, H))
    arr = np.array(img)
    return np.where(arr > 240, 255, 0).astype(np.uint8)

@st.cache_data(show_spinner=False)
def fetch_gutenberg(book_id):
    urls = [
        f"https://www.gutenberg.org/cache/epub/{book_id}/pg{book_id}.txt",
        f"https://gutenberg.pglaf.org/cache/epub/{book_id}/pg{book_id}.txt",
        f"https://www.gutenberg.org/files/{book_id}/{book_id}-0.txt",
    ]
    for u in urls:
        try:
            r = requests.get(u, timeout=30)
        except requests.RequestException:
            continue
        if r.status_code == 200:
            r.encoding = "utf-8"
            return r.text
    raise ValueError(f"Could not download book {book_id}")

def strip_boilerplate(text):
    start = re.search(r"\*\*\* ?START OF (THE|THIS) PROJECT GUTENBERG EBOOK.*?\*\*\*", text, re.S)
    if start:
        text = text[start.end():]
    end = re.search(r"\*\*\* ?END OF (THE|THIS) PROJECT GUTENBERG EBOOK", text)
    if end:
        text = text[:end.start()]
    return text

@st.cache_data(show_spinner=False)
def build_cloud(book_id, extra, max_words, colormap, background, shape, upload_bytes):
    text = strip_boilerplate(fetch_gutenberg(book_id))
    stop = set(STOPWORDS) | {w.lower() for w in extra}
    mask = mask_from_upload(upload_bytes) if upload_bytes else make_mask(shape)
    wc = WordCloud(width=W, height=H, background_color=background, mask=mask,
                   stopwords=stop, max_words=max_words,
                   colormap=colormap, collocations=False).generate(text)
    buf = io.BytesIO()
    wc.to_image().save(buf, format="PNG")
    return buf.getvalue(), wc.words_

# ---------- Sidebar ----------
st.sidebar.title("Word Cloud Settings")
title = st.sidebar.selectbox("Choose a book", list(BOOKS.keys()))
max_words = st.sidebar.slider("Maximum words", 50, 400, 200, step=25)
colormap = st.sidebar.selectbox("Colour scheme", ["viridis", "plasma", "inferno", "magma", "cividis", "Dark2", "tab10", "copper"])
background = st.sidebar.selectbox("Background", ["white", "black", "lightyellow", "lightgrey"])
shape = st.sidebar.selectbox("Shape", ["Rectangle", "Circle", "Oval", "Heart", "Star", "Diamond", "Triangle"])
uploaded = st.sidebar.file_uploader("Or upload your own shape (dark shape on white background)", type=["png", "jpg", "jpeg"])
upload_bytes = uploaded.getvalue() if uploaded else None
extra_raw = st.sidebar.text_input("Words to exclude (comma-separated)", "said, mr, mrs")
extra = [w.strip() for w in extra_raw.split(",") if w.strip()]

# ---------- Main ----------
st.title("Project Gutenberg Word Clouds")
st.caption("Pick a book in the sidebar to generate its word cloud.")

book_id = BOOKS[title]
try:
    with st.spinner("Fetching book and building word cloud..."):
        png, freqs = build_cloud(book_id, tuple(extra), max_words, colormap, background, shape, upload_bytes)
except ValueError:
    st.error("Project Gutenberg could not be reached. Please try again in a few minutes.")
    st.stop()

st.subheader(title)
st.image(png, use_container_width=True)
st.download_button("Download PNG", png, file_name=f"cloud_{book_id}.png", mime="image/png")

with st.expander("Top 20 words"):
    top = list(freqs.items())[:20]
    st.table({"Word": [w for w, _ in top], "Relative frequency": [round(f, 3) for _, f in top]})
