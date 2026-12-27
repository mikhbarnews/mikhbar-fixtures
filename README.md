# mikhbar-fixtures

ملف بيانات المباريات اللي الموقع بيقراه.

- `fixtures.json` بيتولد **آليًا** بواسطة وكيل المباريات. ممنوع تعديله يدويًا: أي تعديل يدوي هيتم استبداله في التحديث الجاي.
- الرابط الخام: `https://raw.githubusercontent.com/mikhbarnews/mikhbar-fixtures/main/fixtures.json`

## شكل الملف

```json
{
  "generated": "ISO timestamp",
  "tz": "Asia/Riyadh",
  "games": [
    {
      "id": "string",
      "leagueId": "string",
      "league": "string",
      "start": "ISO timestamp",
      "home": "string",
      "away": "string",
      "homeScore": "number | null",
      "awayScore": "number | null",
      "status": "string",
      "statusText": "string"
    }
  ]
}
```

البيانات الحالية عينة صغيرة (٤ مباريات) لحد ما وكيل المباريات يبدأ يكتب الملف الفعلي.
