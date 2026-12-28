import sys, pathlib

p = pathlib.Path('/workspace/field-log/index.html')
s = p.read_text(encoding='utf-8')

def rep(a, b):
    global s
    if s.count(a) != 1:
        print('MISS(%d):' % s.count(a), a[:100].replace('\n', '\\n')); sys.exit(1)
    s = s.replace(a, b, 1)

# 1) visit tolerance is 50 m now
rep("    var near = m <= 200;", "    var near = m <= 50;      // زيارة: الحد 50 متر من مرجع العميل")
rep("            <div class=\"muted\" style=\"margin-top:4px\">المرجع = أول زيارة للعميل فيها لوكيشن. لو أول زيارة اتسجلت من مكان غلط، دوس «خُد مرجع» على الزيارة الصح.</div>",
    "            <div class=\"muted\" style=\"margin-top:4px\">المرجع = أول زيارة للعميل فيها لوكيشن، والحد 50 متر: أي زيارة أبعد من كده بتظهر «بعيد». لو أول زيارة اتسجلت من مكان غلط، دوس «خُد مرجع» على الزيارة الصح.</div>")

# 2) START: keep every start of the day, and judge a restart against the first one at 200 m
rep("""    var byRep = {};
    (TEAM.rows || []).forEach(function(r){
      if(String(r.kind || '') !== START_KIND) return;
      if(normDay(r.d) !== day) return;
      var k = r.rep || '—';
      if(!byRep[k] || String(r.at || '') < String(byRep[k].at || '')) byRep[k] = r;
    });""",
    """    var byRep = {};
    (TEAM.rows || []).forEach(function(r){
      if(String(r.kind || '') !== START_KIND) return;
      if(normDay(r.d) !== day) return;
      var k = r.rep || '—';
      (byRep[k] = byRep[k] || []).push(r);
    });
    Object.keys(byRep).forEach(function(k){
      byRep[k].sort(function(a, b){ return String(a.at || '').localeCompare(String(b.at || '')); });
    });""")

rep("""    REPS.forEach(function(rep){
      var s = byRep[rep];
      if(!s){""",
    """    REPS.forEach(function(rep){
      var arr = byRep[rep] || [];
      var s = arr[0];
      if(!s){""")

rep("""      var mins = minutesSince(s.d, s.at);
      h += '<div class="startrow ok"><div class="n">' + esc(rep) + '</div>' +
           '<div class="m">' + (loc ? ('📍 دقة ±' + (acc == null ? '?' : acc) + 'م') : 'من غير مكان') +
           (mins == null ? '' : ' · ' + durText(mins * 60000)) + '</div>' +
           '<div class="v">' + esc(s.at || '—') + '</div></div>';""",
    """      var mins = minutesSince(s.d, s.at);
      var extra = '';
      if(arr.length > 1){
        var last = arr[arr.length - 1];
        var l1 = rowLoc(arr[0]), l2 = rowLoc(last);
        extra = ' · أعاد البدء ' + esc(last.at || '');
        if(l1 && l2){
          var dm = haversine(l1.lat, l1.lon, l2.lat, l2.lon);
          extra += (dm <= 200) ? ' في نفس المكان' : (' بعيد ' + distText(dm) + ' عن مكان البداية');
        }
      }
      h += '<div class="startrow ok"><div class="n">' + esc(rep) + '</div>' +
           '<div class="m">' + (loc ? ('📍 دقة ±' + (acc == null ? '?' : acc) + 'م') : 'من غير مكان') +
           (mins == null ? '' : ' · ' + durText(mins * 60000)) + extra + '</div>' +
           '<div class="v">' + esc(s.at || '—') + '</div></div>';""")

# 3) rep side: a restart says whether it is where the day started
rep("""      renderStart(); renderSyncBtn(); syncNow(true);
      toast((st ? 'اتسجلت إعادة بدء ' : 'بدأ اليوم ✓ ') + hhmmOf(pressed) + (loc ? ' · المكان اتسجل' : ' · من غير مكان'));""",
    """      renderStart(); renderSyncBtn(); syncNow(true);
      var msg = (st ? 'اتسجلت إعادة بدء ' : 'بدأ اليوم ✓ ') + hhmmOf(pressed) + (loc ? ' · المكان اتسجل' : ' · من غير مكان');
      var first = st ? rowLoc(st) : null;
      if(st && first && loc){
        var dm = haversine(first.lat, first.lon, loc.lat, loc.lon);
        msg += (dm <= 200) ? ' · في نفس مكان البداية' : (' · بعيد ' + distText(dm) + ' عن مكان البداية');
      }
      toast(msg);""")

p.write_text(s, encoding='utf-8')

m = s.replace('<title>زياراتي · Ortho_4</title>', '<title>متابعة الفريق · Ortho_4</title>').replace(
    "  var ROLE = 'rep';            // 'rep' أو 'manager' — بيتغير في نسخة المدير",
    "  var ROLE = 'manager';            // 'rep' أو 'manager' — بيتغير في نسخة المدير")
pathlib.Path('/workspace/field-log/manager.html').write_text(m, encoding='utf-8')

i = s.find('<script>\n(function(){'); j = s.find('</script>', i)
open('/tmp/app.js', 'w', encoding='utf-8').write(s[i+len('<script>'):j])
print('ok, 50m visits + 200m start restart')
