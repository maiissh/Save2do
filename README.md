# Save2do.

## התקנה
```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # ולהכניס את מפתח ה-API
```

## מבנה
```
src/
  db.py               בסיס נתונים, מבנה אחיד לכל הפלטפורמות
  platforms/youtube.py   איסוף מ-YouTube
  analysis/text.py    ניקוי טקסט
  analysis/cluster.py ייצוג ו-clustering
  evaluate.py         מדידה מול התיוג
```
