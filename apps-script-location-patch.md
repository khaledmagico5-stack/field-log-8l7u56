# Apps Script patch — real location columns + dedupe on visit id

Prepared offline on Dec 28 2026 while the laptop was busy.

REBASED AGAINST BUILD 1863 (commit 02ee916, Dec 28 19:12). At that head the app still has, verified
by grep: `LOCMODE = 'block'`, `locTagOf`, `START_KIND`, `rowLoc`, the 50 m visit tolerance, `locBlocked`,
`renderStarts` and the red «بدون لوكيشن» chip. The leave tab was added on top of that work without
touching any of it. The script's live GET still returns the same row keys (rep, d, name, kind, at,
prod, quality, mark, startTime) plus the visit fields, so nothing on the script side has changed yet.

Apply only after the leave-balance work is finished, and re-read the live Code.gs from the editor at
that moment — never from a copy held here.

## What the app already expects (so the app needs no change when this ships)

- `manager.html` / `index.html` build 1861 read a row's location with `rowLoc(r)`: it uses
  `r.lat`, `r.lon`, `r.acc` when they are present and falls back to the `[[loc:lat,lon,acc]]`
  tag inside `r.note`. So the moment `doGet` returns `lat/lon/acc`, the manager view switches
  to the real columns with no further deploy.
- Nothing reads column letters directly on the app side; the app only uses the JSON keys.

## 1. Sheet header (one-time)

`زيارات` currently has 19 columns, A..S (S = الدكاترة اللي اتزروا). Add three:

| Column | Header |
| --- | --- |
| T | خط العرض |
| U | خط الطول |
| V | دقة اللوكيشن |

Can be written from the agent side with `google-sheets write-range` on `'زيارات'!T1:V1` when
the script change is ready, so the columns never sit empty and unexplained.

## 2. `doPost` — visit append

Where the visit row array is built (the existing 19 values, ending with `v.docs`), append three
more values and add the id guard. The id column is P (16th), header `رقم الزيارة`.

```js
// قبل اللوب: اقرا الأرقام الموجودة مرة واحدة
function visitIds_(sh){
  var last = sh.getLastRow();
  if(last < 2) return {};
  var ids = sh.getRange(2, 16, last - 1, 1).getValues();  // العمود P
  var seen = {};
  for(var i = 0; i < ids.length; i++){
    var id = String(ids[i][0] || '').trim();
    if(id) seen[id] = true;
  }
  return seen;
}

// جوّه doPost، قبل ما تضيف سطر الزيارة:
var seenIds = visitIds_(visitsSheet);
...
if(seenIds[v.id]) continue;          // نفس الزيارة اتسجلت قبل كده — متضيفهاش تاني
seenIds[v.id] = true;

// والسطر بقى 22 خانة بدل 19:
row.push(lat, lon, acc);             // T, U, V
```

`lat` / `lon` / `acc` come from the payload (`v.lat`, `v.lon`, `v.acc`). For rows written by an
older app build that only has the note tag, parse it as a fallback:

```js
var m = String(v.note || '').match(/\[\[loc:(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)(?:,(\d+))?\]\]/);
var lat = (v.lat != null) ? Number(v.lat) : (m ? Number(m[1]) : '');
var lon = (v.lon != null) ? Number(v.lon) : (m ? Number(m[2]) : '');
var acc = (v.acc != null) ? Number(v.acc) : (m && m[3] ? Number(m[3]) : '');
```

## 3. `doGet` — row mapping

Add the three fields to the object it returns per row, so the manager view gets them:

```js
lat: r[19] === '' || r[19] == null ? '' : Number(r[19]),   // T
lon: r[20] === '' || r[20] == null ? '' : Number(r[20]),   // U
acc: r[21] === '' || r[21] == null ? '' : Number(r[21])    // V
```

If the row map is built from the header row rather than fixed indexes, just make sure the three
new headers are included; the app reads the JSON keys, not positions.

## 4. Deploy without changing the URL

Deploy → Manage deployments → (the existing deployment) → Edit → Version: **New version** → Deploy.
The `/exec` URL must stay the same; every rep's phone and both pages point at it.

## 5. Verify after deploy (marked rows only, then delete)

1. `GET <exec>?token=...&from=<today>&to=<today>` → rows come back with `lat/lon/acc` keys.
2. Post one obviously marked visit (`rep: 'اختبار-Instinct'`) with `lat/lon/acc`, read the sheet
   row: T/U/V filled, and a second identical POST with the same `id` adds **no** second row.
3. Delete the test row from `'زيارات'` (clear the range, then confirm the tab's last row), and
   confirm `doGet` no longer returns it.
4. Reload `manager.html`: the same visit that used to show "مرجع العميل" from the note tag now
   shows the same chip from the columns.

## 6. After that ships

- The app can stop writing the `[[loc:...]]` tag into `ملاحظة` (a one-line change in
  `noteWithTag`), keeping the note column clean. Do it only after the columns are live and
  verified, and keep the tag parser for the rows written before the switch.
- `START` rows still ride in the visits tab with نوع الزيارة = بداية اليوم. If a dedicated tab
  is wanted later, that is a separate change; the app already filters them out of every count.
