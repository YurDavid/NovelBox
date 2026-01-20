from flask import Flask, render_template, g
import sqlite3

DB_NAME = "novels.db"

app = Flask(__name__)

# -----------------------
# DB connection
# -----------------------
def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(DB_NAME)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(e=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()

# -----------------------
# Homepage - list novels
# -----------------------
@app.route('/')
def index():
    db = get_db()
    novels = db.execute("SELECT * FROM novels").fetchall()
    return render_template("index.html", novels=novels)

# -----------------------
# Chapter list for a novel
# -----------------------
@app.route('/novel/<int:novel_id>')
def novel(novel_id):
    db = get_db()
    novel = db.execute("SELECT * FROM novels WHERE id = ?", (novel_id,)).fetchone()
    chapters = db.execute("SELECT * FROM chapters WHERE novel_id = ? ORDER BY chapter_number ASC", (novel_id,)).fetchall()
    return render_template("novel.html", novel=novel, chapters=chapters)

# -----------------------
# Read a chapter
# -----------------------
@app.route('/chapter/<int:chapter_id>')
def chapter(chapter_id):
    db = get_db()
    chapter = db.execute("SELECT * FROM chapters WHERE id = ?", (chapter_id,)).fetchone()
    next_chapter = db.execute("SELECT id FROM chapters WHERE id > ? ORDER BY id ASC LIMIT 1", (chapter_id,)).fetchone()
    prev_chapter = db.execute("SELECT id FROM chapters WHERE id < ? ORDER BY id DESC LIMIT 1", (chapter_id,)).fetchone()
    return render_template(
        "chapter.html",
        chapter=chapter,
        next_id=next_chapter['id'] if next_chapter else None,
        prev_id=prev_chapter['id'] if prev_chapter else None
    )


if __name__ == "__main__":
    app.run(debug=True)
