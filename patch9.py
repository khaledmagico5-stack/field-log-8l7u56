import pathlib, sys

p = pathlib.Path('/workspace/field-log/index.html')
s = p.read_text(encoding='utf-8')
n = 0
def rep(old, new):
    global s, n
    assert s.count(old) == 1, (s.count(old), old[:80])
    s = s.replace(old, new)
    n += 1

# A) constants
rep("  var START_KIND = 'بداية اليوم';",
"""  var START_KIND = 'بداية اليوم';
  // حذف الزيارة: المندوب بيمسحها من عنده، والقرار بيتسجل كسطر «حذف زيارة» في نفس مسار الزيارات،
  // عشان المدير يشوف الزيارة متشالة ومين شالها وامتى. السطر الأصلي بيفضل في الشيت زي ما هو.
  // بداية اليوم مالهاش حذف بأي طريق.
  var DEL_KIND = 'حذف زيارة';
  var DEL_TAG_RE = /\\[\\[حذف:([^\\]]*)\\]\\]/;""")

# B) payload + matching helpers
rep("  // ---------- الطابور: زيارة محفوظة على الموبايل لحد ما الشيت يأكدها ----------",
"""  function delPayloadOf(d){
    return payloadOf({id: 'del_' + d.id, d: d.d, c: d.c || new Date().toISOString(), rep: d.rep || ST.rep,
      type: 'del', name: d.name, kind: DEL_KIND, prod: [], req: 'none', next: '', appt: 0,
      note: '[[حذف:' + String(d.vkind || '') + ']]', feedback: '', docs: '', area: '', spec: '', loc: null});
  }
  // ---------- الطابور: زيارة محفوظة على الموبايل لحد ما الشيت يأكدها ----------""")

# C) verifySent must not treat a «حذف زيارة» row as a sent visit
rep("""        var kd = String(r.kind || '');
        if(kd === PLAN_KIND || kd === START_KIND) return;
        var lc = locOfRow(r.note);""",
"""        var kd = String(r.kind || '');
        if(kd === PLAN_KIND || kd === START_KIND || kd === DEL_KIND) return;
        var lc = locOfRow(r.note);""")

# D) queue deletions alongside visits
rep("""    var q = ST.visits.filter(function(v){ return !v.synced && !v.rejected; });
    var sq = (ST.starts || []).filter(function(s){ return !s.synced && !s.rejected; });
    var pday = pendingPlanDay();
    if(!q.length && !sq.length && !pday){""",
"""    var q = ST.visits.filter(function(v){ return !v.synced && !v.rejected; });
    var sq = (ST.starts || []).filter(function(s){ return !s.synced && !s.rejected; });
    var dq = (ST.dels || []).filter(function(x){ return !x.synced && !x.rejected; });
    var pday = pendingPlanDay();
    if(!q.length && !sq.length && !dq.length && !pday){""")

rep("""    var body = { token: SYNC.token, rep: ST.rep, visits: q.map(payloadOf).concat(sq.map(startPayloadOf)) };""",
"""    var body = { token: SYNC.token, rep: ST.rep, visits: q.map(payloadOf).concat(sq.map(startPayloadOf)).concat(dq.map(delPayloadOf)) };""")

rep("""    var sids = sq.map(function(s){ return s.id; });""",
"""    var sids = sq.map(function(s){ return s.id; });
    var dids = dq.map(function(x){ return x.id; });""")

rep("""          (ST.starts||[]).forEach(function(s){ if(sids.indexOf(s.id)>=0){ s.synced = true; delete s.rejected; } });
          syncMetaReset();""",
"""          (ST.starts||[]).forEach(function(s){ if(sids.indexOf(s.id)>=0){ s.synced = true; delete s.rejected; } });
          (ST.dels||[]).forEach(function(x){ if(dids.indexOf(x.id)>=0){ x.synced = true; delete x.rejected; } });
          syncMetaReset();""")

rep("""          batch.forEach(function(v){ v.rejected = {reason: why, at: Date.now()}; });""",
"""          batch.forEach(function(v){ v.rejected = {reason: why, at: Date.now()}; });
          dq.forEach(function(x){ x.rejected = {reason: why, at: Date.now()}; });""")

# pending badge counts queued deletions too
rep("""  function pendingCount(){ return ST.visits.filter(function(v){ return !v.synced && !v.rejected; }).length +
    (ST.starts||[]).filter(function(s){ return !s.synced && !s.rejected; }).length; }""",
"""  function pendingCount(){ return ST.visits.filter(function(v){ return !v.synced && !v.rejected; }).length +
    (ST.starts||[]).filter(function(s){ return !s.synced && !s.rejected; }).length +
    (ST.dels||[]).filter(function(x){ return !x.synced && !x.rejected; }).length; }""")

# E) the rep's delete control: two taps, never on a START row
rep("""      row.appendChild(left);
      var b = el('button','chip sm','حذف');
      b.type='button';
      b.addEventListener('click', function(){
        ST.visits = ST.visits.filter(function(x){ return x.id!==v.id; });
        save(ST); renderLog(); renderHeader(); renderMonth(); renderPlan(); toast('اتحذفت');
      });
      row.appendChild(b);
      box.appendChild(row);""",
"""      row.appendChild(left);
      // الحذف للزيارات بس. بداية اليوم مالهاش زرار حذف بأي طريق.
      if(String(v.kind || '') !== START_KIND){
        var b = el('button','chip sm','حذف');
        b.type='button';
        var armed = false;
        b.addEventListener('click', function(){
          if(String(v.kind || '') === START_KIND) return;
          if(!armed){
            armed = true; b.textContent = 'متأكد؟';
            setTimeout(function(){ if(armed){ armed = false; b.textContent = 'حذف'; } }, 4000);
            return;
          }
          ST.dels = ST.dels || [];
          ST.dels.push({id: 'd' + Date.now() + Math.floor(Math.random()*1000), d: v.d,
                        c: new Date().toISOString(), rep: v.rep || ST.rep, name: v.name,
                        vkind: String(v.kind || ''), synced: false});
          ST.visits = ST.visits.filter(function(x){ return x.id!==v.id; });
          save(ST); renderLog(); renderHeader(); renderMonth(); renderPlan(); renderStart();
          toast('اتحذفت من عندك — المدير هيشوفها متشالة');
          syncNow(true);
        });
        row.appendChild(b);
      }
      box.appendChild(row);""")

# F) team view: read the deletion rows, mark the visit they point at, never count them as visits
rep("""  function teamCounts(rows){
    var by = {};
    rows.forEach(function(r){
      var k = r.rep || 'من غير اسم';""",
"""  function teamCounts(rows){
    var by = {};
    rows.forEach(function(r){
      if(r.__del) return;
      var k = r.rep || 'من غير اسم';""")

rep("""  function teamVisits(rows){
    if(!Array.isArray(rows)) return [];
    return rows.filter(function(r){ var k = String(r.kind || ''); return k !== PLAN_KIND && k !== START_KIND; });
  }""",
"""  // سطر «حذف زيارة» بيدل على الزيارة اللي اتشالت: نفس المندوب ونفس اليوم ونفس العميل ونفس النوع.
  // بنعلّم الزيارة (__del) فبتظهر للمدير متشالة ومين شالها وامتى، وبتخرج من الأرقام.
  function teamVisits(rows){
    if(!Array.isArray(rows)) return [];
    var dels = [];
    rows.forEach(function(r){
      if(String(r.kind || '') !== DEL_KIND) return;
      var mm = String(r.note || '').match(DEL_TAG_RE);
      dels.push({rep: r.rep || '', d: r.d || '', name: normName(r.name || ''),
                 kind: mm ? mm[1] : '', by: r.rep || '', at: r.at || ''});
    });
    var vis = rows.filter(function(r){
      var k = String(r.kind || '');
      return k !== PLAN_KIND && k !== START_KIND && k !== DEL_KIND;
    });
    dels.forEach(function(t){
      var cand = vis.filter(function(r){
        return !r.__del && (r.rep || '') === t.rep && (r.d || '') === t.d &&
               normName(r.name || '') === t.name && (!t.kind || String(r.kind || '') === t.kind);
      });
      if(!cand.length) return;
      cand.sort(function(a, b){ return String(b.at || '').localeCompare(String(a.at || '')); });
      cand[0].__del = {by: t.by, at: t.at};
    });
    return vis;
  }""")

# G) plan vs actual must not count a deletion row as a visit
rep("""    var visits = rows.filter(function(r){ var k = String(r.kind || ''); return k !== PLAN_KIND && k !== START_KIND; });""",
"""    var visits = rows.filter(function(r){ var k = String(r.kind || ''); return k !== PLAN_KIND && k !== START_KIND && k !== DEL_KIND; });""")

# H) buildRefs must ignore deletion rows
rep("""      var kd = String(r.kind || '');
      if(kd === PLAN_KIND || kd === START_KIND) return;
      var loc = rowLoc(r); if(!loc) return;""",
"""      var kd = String(r.kind || '');
      if(kd === PLAN_KIND || kd === START_KIND || kd === DEL_KIND) return;
      var loc = rowLoc(r); if(!loc) return;""")

# I) manager list: show it as deleted, with who and when
rep("""        return '<div class="logrow t-' + t3 + '"><div><div>' + r.name + ' <span class="tag">' + (r.rep || '—') + '</span>' +""",
"""        return '<div class="logrow t-' + t3 + (r.__del ? ' deleted' : '') + '"><div><div>' + r.name + ' <span class="tag">' + (r.rep || '—') + '</span>' +""")

rep("""          (lateOf(r) ? '<div class="lateLine">متأخر <span class="lbadge">اتسجلت بعد يوم الزيارة</span></div>' : '') +""",
"""          (r.__del ? '<div class="delline">اتشالت بواسطة ' + esc(r.__del.by || '—') + (r.__del.at ? ' · ' + esc(r.__del.at) : '') + '</div>' : '') +
          (lateOf(r) ? '<div class="lateLine">متأخر <span class="lbadge">اتسجلت بعد يوم الزيارة</span></div>' : '') +""")

# J) styles
rep(""".logrow .tlab{margin-inline-start:4px}""",
""".logrow .tlab{margin-inline-start:4px}
.logrow.deleted{opacity:.6}
.logrow.deleted > div:first-child > div:first-child{text-decoration:line-through}
.logrow.deleted .locrow,.logrow.deleted .fbline{display:none}
.delline{color:#8C2F1E;font-size:12.5px;font-weight:600;margin-top:3px}""")

p.write_text(s, encoding='utf-8')
print('patched index.html, edits:', n)

# manager.html is the same file with two lines different
mgr = s.replace('<title>زياراتي · Ortho_4</title>', '<title>متابعة الفريق · Ortho_4</title>', 1)
mgr = mgr.replace("  var ROLE = 'rep';", "  var ROLE = 'manager';", 1)
assert '<title>متابعة الفريق' in mgr and "var ROLE = 'manager';" in mgr
pathlib.Path('/workspace/field-log/manager.html').write_text(mgr, encoding='utf-8')
print('manager.html written')
