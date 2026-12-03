# Save2do

ניהול תחומי עניין וחיפוש מתמשך של תוכן רלוונטי.
פרויקט גמר, המכללה האקדמית ספיר.

**סטודנטים:** Mais, Abed Alrahman Almahdi
**מנחה:** ד״ר עמי האופטמן

## אב הטיפוס
1. איסוף סרטונים מ־YouTube (כולל Shorts) ושמירה בבסיס נתונים במבנה אחיד.
2. ניתוח טקסט (כותרת, תיאור, תגיות, תמלול).
3. clustering לשלוש קטגוריות (טיולים, אוכל, טיפוח ויופי) ולתת־קבוצות בתוך כל קטגוריה.
4. מדידה מול תיוג ידני, והשוואה למודל שפה.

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
