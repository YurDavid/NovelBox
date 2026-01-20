import time
import sqlite3
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

DB_NAME = "novels.db"


# -------------------------------
# 1. Setup Database (resumable)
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
# 2. Start Selenium WebDriver
# -------------------------------
def start_driver():
    options = Options()
    # options.add_argument("--headless")  # comment out to see browser
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")

    driver = webdriver.Chrome(options=options)
    return driver


# -------------------------------
# 3. Scrape chapters (resumable)
# -------------------------------
def scrape_chapter_list(novel_url, novel_title):
    print("Launching browser and loading page...\n")
    driver = start_driver()
    driver.get(novel_url)

    wait = WebDriverWait(driver, 10)

    # Click fold-out button to show all chapters
    print("Clicking fold-out button to load all chapters...")
    fold_btn = wait.until(
        EC.element_to_be_clickable((By.CSS_SELECTOR, ".ifont-fold-out"))
    )
    fold_btn.click()

    time.sleep(2)  # wait for page to expand

    html = driver.page_source
    driver.quit()

    soup = BeautifulSoup(html, "html.parser")
    chapter_divs = soup.select(".chp-item a")
    chapter_divs = list(reversed(chapter_divs))  # make chapter 1 first

    print(f"Found {len(chapter_divs)} chapters.\n")

    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    # Check if novel exists
    cur.execute("SELECT id FROM novels WHERE url = ?", (novel_url,))
    row = cur.fetchone()
    if row:
        novel_id = row[0]
        print("Novel already in database.")
    else:
        cur.execute("INSERT INTO novels (title, url) VALUES (?, ?)", (novel_title, novel_url))
        novel_id = cur.lastrowid

    chapter_links = []

    for i, a in enumerate(chapter_divs, start=1):
        title = a.get_text(strip=True)
        href = a["href"].strip()
        url = urljoin("https://www.novelcool.com", href)

        chapter_links.append((i, title, url))

        # Insert chapter only if it doesn't exist
        cur.execute("SELECT id FROM chapters WHERE novel_id = ? AND chapter_number = ?", (novel_id, i))
        if not cur.fetchone():
            cur.execute("""
                INSERT INTO chapters (novel_id, chapter_number, title, url)
                VALUES (?, ?, ?, ?)
            """, (novel_id, i, title, url))

    conn.commit()
    conn.close()

    print("Chapter list saved to database.\n")
    return chapter_links


# -------------------------------
# 4. Download single chapter
# -------------------------------
def download_chapter(conn, chapter_id, url, retries=3):
    cur = conn.cursor()
    for attempt in range(retries):
        try:
            print(f"Downloading chapter: {url}")
            r = requests.get(url, timeout=15)
            r.raise_for_status()
            soup = BeautifulSoup(r.text, "html.parser")
            paragraphs = [p.get_text().strip() for p in soup.select("p")]
            content = "\n\n".join(paragraphs)

            cur.execute("""
                UPDATE chapters
                SET content = ?, downloaded = 1
                WHERE id = ?
            """, (content, chapter_id))
            conn.commit()
            print("✅ Downloaded successfully!")
            break
        except Exception as e:
            print(f"ERROR downloading chapter (attempt {attempt+1}):", e)
            if attempt < retries - 1:
                print("Retrying in 5 seconds...")
                time.sleep(5)
            else:
                print("Failed after multiple attempts. Skipping this chapter.")


# -------------------------------
# 5. Download all chapters (resumable)
# -------------------------------
def download_all_chapters():
    conn = sqlite3.connect(DB_NAME, timeout=30)  # wait for lock if necessary
    cur = conn.cursor()
    cur.execute("SELECT id, url, chapter_number FROM chapters WHERE downloaded = 0 ORDER BY chapter_number ASC")
    rows = cur.fetchall()

    if not rows:
        print("All chapters already downloaded!")
        conn.close()
        return

    for chapter_id, url, number in rows:
        print(f"\n--- Chapter {number} ---")
        download_chapter(conn, chapter_id, url)

    conn.close()
    print("\nAll chapters downloaded!")


# -------------------------------
# MAIN
# -------------------------------
if __name__ == "__main__":
    init_db()

    novel_url = "https://www.novelcool.com/novel/Gourmet-of-Another-World.html"
    novel_title = "Gourmet of Another World"

    scrape_chapter_list(novel_url, novel_title)
    download_all_chapters()
