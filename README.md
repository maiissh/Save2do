# Save2do.

## התקנה
```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

ליצור קובץ `.env` בתיקייה הראשית, עם השורה:
```
YOUTUBE_API_KEY=המפתח-שלכם
```

## מבנה
```
src/
  db.py               בסיס נתונים, מבנה אחיד לכל הפלטפורמות
  platforms/youtube.py   איסוף מ-YouTube
  analysis/text.py    ניקוי טקסט
  analysis/cluster.py ייצוג ו-clustering
  evaluate.py         מדידה מול התיוג
  demo.py             איסוף 20 סרטונים, clustering ומדידה בפקודה אחת
```
