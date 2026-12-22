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


## תמלולים דרך Gemini
אם התמלולים של YouTube לא נטענים, Gemini יכול לכתוב אותם מקישור הסרטון (סרטונים ציבוריים בלבד).
```bash
python -m src.fixed                        # טוען את הסרטונים (ושומר ב-data/cache.json)
python -m src.fixed --gemini-transcripts   # ממלא תמלול רק לסרטונים שחסר להם
python -m src.demo --gemini                # חלוקה ומדידה, עכשיו עם תמלולים
```
- Gemini כותב **רק תמלול**, בלי תקציר ובלי נושא, כדי שהשיפוט שלו לא ייכנס לטקסט שלנו. החלוקה עצמה נעשית באלגוריתם שלנו.
- בדיקה: לקחת 3 עד 5 סרטונים, להאזין לדקה ולהשוות לתמלול. ולהריץ עם תמלול ובלי, ולראות אם התוצאה משתנה.
- בדוח צריך לכתוב שהתמלולים נוצרו ב-Gemini. בקובץ `data/cache.json` כל תמלול כזה מסומן `transcript_by: gemini`.
- זה עולה טוקנים, אז הפקודה רצה רק על סרטונים בלי תמלול.

## השוואה ל-Gemini דרך Apify
עושה אותו דבר כמו `--gemini`, אבל הבקשות יוצאות מתוך Apify ועולות קצת קרדיט.

פעם אחת, כל אחד בחשבון Apify שלו (צריך Node.js 22 ומעלה):
```bash
npm install -g apify-cli
apify login
cd actor
apify push        # יוצר בחשבון Actor בשם save2do-gemini
cd ..
```
בקובץ `.env` צריך את ה-token של אותו חשבון: `APIFY_TOKEN=...`

הרצה (`--offline` משתמש בסרטונים שכבר נשמרו ב-`data/`):
```bash
python -m src.demo --offline --gemini-apify
```
רמת החשיבה של Gemini כאן נמוכה יותר מ-`--gemini`, כי התשובה מוגבלת ל-2,048 טוקנים.
