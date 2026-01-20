import time
import sqlite3
import requests
from bs4 import BeautifulSoup

DB_NAME = "novels.db"
TOTAL_CHAPTERS = 5172  # fixed number of chapters

# -------------------------------
# 1. Setup Database
# -------------------------------
def init_db():
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS novels (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            url TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS chapters (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            novel_id INTEGER,
            chapter_number INTEGER,
            title TEXT,
            url TEXT,
            content TEXT,
            downloaded INTEGER DEFAULT 0,
            FOREIGN KEY(novel_id) REFERENCES novels(id)
        )
    """)

    conn.commit()
    conn.close()


# -------------------------------
# 2. Create 5172 chapters
# -------------------------------
def create_chapter_list(novel_title, base_url):
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    # Insert novel if not exists
    cur.execute("SELECT id FROM novels WHERE url = ?", (base_url,))
    row = cur.fetchone()
    if row:
        novel_id = row[0]
    else:
        cur.execute("INSERT INTO novels (title, url) VALUES (?, ?)", (novel_title, base_url))
        novel_id = cur.lastrowid

    for num in range(1, TOTAL_CHAPTERS + 1):
        chapter_url = f"{base_url}{num}"

        # Skip if already exists
        cur.execute("SELECT id FROM chapters WHERE novel_id = ? AND chapter_number = ?", (novel_id, num))
        if cur.fetchone():
            continue

        cur.execute("""
            INSERT INTO chapters (novel_id, chapter_number, title, url)
            VALUES (?, ?, ?, ?)
        """, (novel_id, num, f"Chapter {num}", chapter_url))

    conn.commit()
    conn.close()
    print(f"Created {TOTAL_CHAPTERS} chapters for '{novel_title}'.")


# -------------------------------
# 3. Download one chapter
# -------------------------------
def download_chapter(conn, chapter_id, chapter_num, url):
    print(f"Downloading Chapter {chapter_num} -> {url}")
    try:
        r = requests.get(url, timeout=20)
        r.raise_for_status()

        soup = BeautifulSoup(r.text, "html.parser")
        sentences = soup.find_all("sent")
        paragraphs = [s.get_text(strip=True) for s in sentences]
        content = "\n\n".join(paragraphs)

        cur = conn.cursor()
        cur.execute("""
            UPDATE chapters
            SET content = ?, downloaded = 1
            WHERE id = ?
        """, (content, chapter_id))

        conn.commit()
        print("✔ Saved.")
    except Exception as e:
        print("❌ Error:", e)
        print("Skipping this chapter.")


# -------------------------------
# 4. Download all chapters
# -------------------------------
def download_all():
    conn = sqlite3.connect(DB_NAME, timeout=30)
    cur = conn.cursor()

    cur.execute("""
        SELECT id, chapter_number, url
        FROM chapters
        WHERE downloaded = 0
        ORDER BY chapter_number ASC
    """)

    rows = cur.fetchall()
    if not rows:
        print("All chapters already downloaded!")
        conn.close()
        return

    for chapter_id, number, url in rows:
        print(f"\n--- Chapter {number} ---")
        download_chapter(conn, chapter_id, number, url)
        time.sleep(1)  # avoid hammering server

    conn.close()
    print("\nDone downloading all chapters!")


# -------------------------------
# MAIN
# -------------------------------
if __name__ == "__main__":
    init_db()

    novel_title = "Super Devouring System"
    base_url = "https://novelhi.com/s/Super-Devouring-System/"

    create_chapter_list(novel_title, base_url)
    download_all()
