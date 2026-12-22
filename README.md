# Save2do.

## התקנה
```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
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

## הרצה
בקובץ `.env` (לא עולה ל-GitHub) צריך `YOUTUBE_API_KEY`. ל-Gemini צריך גם `GEMINI_API_KEY` או `APIFY_TOKEN`.
```bash
python -m src.fixed                          # מוריד פרטים ותמלולים ישירות מ-YouTube ושומר ב-data/
python -m src.demo --offline                 # האלגוריתם שלנו מול התיוג
python -m src.demo --offline --gemini        # גם Gemini ישירות (מכסה חינמית)
python -m src.demo --offline --gemini-apify  # גם Gemini דרך Apify (עולה קרדיט)
```
בשביל `--gemini-apify` כל אחד צריך Actor פרטי בשם `save2do-gemini` בחשבון Apify שלו, עם הקוד מהתיקייה `actor/`.
