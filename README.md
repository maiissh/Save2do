# Save2do.

## התקנה
```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # ולהכניס את מפתח ה-API
```

## הרצה
```bash
python -m src.platforms.youtube "kyoto travel vlog" --category travel --max 20
python -m src.analysis.cluster --k 3
python -m src.evaluate --label label_category
```

## מבנה
```
src/
  db.py               בסיס נתונים, מבנה אחיד לכל הפלטפורמות
  platforms/youtube.py   איסוף מ-YouTube
  analysis/text.py    ניקוי טקסט
  analysis/cluster.py ייצוג ו-clustering
  evaluate.py         מדידה מול התיוג
data/                 לא עולה ל-GitHub
```
