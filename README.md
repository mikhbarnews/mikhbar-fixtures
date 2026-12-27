# mikhbar-fixtures

جدول مباريات موقع مخبار، بصيغة JSON يقرأها الموقع مباشرة من الرابط الخام:

```
https://raw.githubusercontent.com/mikhbarnews/mikhbar-fixtures/main/fixtures.json
```

## الشكل

```json
{"generated":"ISO 8601","tz":"Asia/Riyadh","games":[
  {"id":"pl-129083","leagueId":8,"league":"الدوري الإنجليزي",
   "start":"2026-12-27T20:30:00+03:00","home":"أرسنال","away":"تشيلسي",
   "homeScore":null,"awayScore":null,"status":"scheduled","statusText":"لم تبدأ"}]}
```

- كل الأوقات بتوقيت الرياض (+03:00).
- `status`: scheduled / live / finished / postponed / cancelled.
- `statusText`: نص عربي يظهر مكان الوقت (لم تبدأ، الشوط الأول، الشوط الثاني، انتهت، مؤجل).
- `leagueId`: 552 مصري، 649 سعودي، 8 إنجليزي، 11 إسباني، 17 إيطالي، 25 ألماني، 35 فرنسي.
  البطولات اللي ملهاش رقم متفق عليه بتاخد معرّف نصي (مثال: `ucl`).
- `priority`: رقم ترتيب البطولة (١ = الأهم للجمهور العربي، وبعدين تصاعدي). الترتيب في الملف
  مبني عليه، فمش محتاجين أرقام leagueId عشان الترتيب.

## المصادر

| البطولة | leagueId | المصدر الرسمي |
|---|---|---|
| الدوري المصري | 552 | efa.com.eg — بيانات الاتحاد الرسمية (ملف `inputs/egypt.json`) |
| الدوري السعودي | 649 | spl.com.sa (api-sdp.spl.com.sa) |
| الدوري الإنجليزي | 8 | premierleague.com (footballapi.pulselive.com) |
| الدوري الإسباني | 11 | laliga.com (apim.laliga.com) |
| الدوري الإيطالي | 17 | تغذية laliga.com لسيري آ |
| الدوري الألماني | 25 | تغذية laliga.com للبوندسليغا |
| الدوري الفرنسي | 35 | تغذية laliga.com للدوري الفرنسي |
| دوري أبطال أوروبا | ucl | uefa.com (match.uefa.com) |

الأوقات كلها بتتحول من توقيت المصدر بـUTC (matchDateUtc / kickoff.millis / kickOffTime.dateTime)
لتوقيت الرياض، مش من أي نص معروض على صفحة.

`coverage.json` يسجّل لكل بطولة: المصدر، آخر مرة نجح الجمع، وعدد المباريات.

**المصري:** موقع الاتحاد محمي بفحص بوت، فمفيش قراءة آلية. بنستخدم بس المباريات اللي
الاتحاد نفسه نشر توقيتها في بياناته الرسمية، وبتتسجل في `inputs/egypt.json` مع لينك البيان.
الوقت المذكور بتوقيت القاهرة وبيتحول للرياض. أي مباراة مفيش لها بيان رسمي بالتوقيت
مش بتنزل في الملف.

## التشغيل

```bash
python3 collect.py
```

يحدّث `fixtures.json` و`coverage.json`. لو مصدر وقع، البيانات القديمة تبقى كما هي
ويُسجّل الخطأ في `coverage.json` — لا تُختلق أي مباراة أو موعد.
