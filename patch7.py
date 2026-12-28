import sys, pathlib

p = pathlib.Path('/workspace/field-log/index.html')
s = p.read_text(encoding='utf-8')

def rep(a, b):
    global s
    if s.count(a) != 1:
        print('MISS(%d):' % s.count(a), a[:110].replace('\n', '\\n')); sys.exit(1)
    s = s.replace(a, b, 1)

# ---------- 1) queue helpers + offline-safe sync ----------
old_sync_start = "  function syncNow(quiet){"
i = s.find(old_sync_start)
j = s.find("\n  }\n", s.find("if(syncQueued){ syncQueued = false;", i))
assert i > 0 and j > i
new_sync = """  // ---------- الطابور: زيارة محفوظة على الموبايل لحد ما الشيت يأكدها ----------
  function syncMeta(){ ST.syncMeta = ST.syncMeta || {fails: 0, nextAt: 0}; return ST.syncMeta; }
  function syncMetaFail(){
    var m = syncMeta();
    m.fails = (m.fails || 0) + 1;
    var waits = [30, 60, 120, 300, 600, 900];
    m.nextAt = Date.now() + waits[Math.min(m.fails - 1, waits.length - 1)] * 1000;
    save(ST);
  }
  function syncMetaReset(){ ST.syncMeta = {fails: 0, nextAt: 0}; save(ST); }
  // لو الاتصال قطع بعد ما بعتّ ومش عارفين الشيت استلم ولا لأ: بنقرا الشيت ونتأكد قبل أي إعادة إرسال،
  // عشان مايتكتبش نفس السطر مرتين قبل ما يجي الـdedupe من ناحية السكريبت.
  function verifySent(batch){
    if(!batch || !batch.length) return Promise.resolve(0);
    var u = SYNC.url + '?token=' + encodeURIComponent(SYNC.token) +
            '&from=' + todayYmd() + '&to=' + todayYmd() + '&_=' + Date.now();
    return fetch(u, {cache: 'no-store'}).then(function(r){ return r.json(); }).then(function(res){
      if(!res || !res.ok || !Array.isArray(res.rows)) return 0;
      var got = {};
      res.rows.forEach(function(r){
        var kd = String(r.kind || '');
        if(kd === PLAN_KIND || kd === START_KIND) return;
        var lc = locOfRow(r.note);
        got[(r.rep || '') + '|' + (r.d || '') + '|' + normName(r.name || '') + '|' +
            (lc ? lc.lat.toFixed(5) + ',' + lc.lon.toFixed(5) : '')] = 1;
      });
      var n = 0;
      batch.forEach(function(v){
        var lc = v.loc;
        var k = (v.rep || '') + '|' + (v.d || '') + '|' + normName(v.name || '') + '|' +
                (lc ? Number(lc.lat).toFixed(5) + ',' + Number(lc.lon).toFixed(5) : '');
        if(got[k] && !v.synced){ v.synced = true; delete v.rejected; n++; }
      });
      if(n) save(ST);
      return n;
    }).catch(function(){ return 0; });
  }
  function syncNow(quiet){
    if(!SYNC.url || !SYNC.token){ if(!quiet) setSyncBar('المزامنة لسه مش متظبطة، الزيارات محفوظة على الموبايل'); return; }
    if(syncing){ syncQueued = true; return; }
    var q = ST.visits.filter(function(v){ return !v.synced && !v.rejected; });
    var sq = (ST.starts || []).filter(function(s){ return !s.synced && !s.rejected; });
    var pday = pendingPlanDay();
    if(!q.length && !sq.length && !pday){ if(!quiet) setSyncBar('كله متزامن ✓', true); else setSyncBar(''); return; }
    var meta = syncMeta();
    if(quiet && meta.nextAt && Date.now() < meta.nextAt){
      setSyncBar((q.length + sq.length) + ' زيارة محفوظة على الموبايل — هتتبعت لوحدها أول ما الشبكة ترجع');
      return;
    }
    if(navigator.onLine === false){
      setSyncBar((q.length + sq.length) + ' زيارة محفوظة على الموبايل — هتتبعت لوحدها أول ما الشبكة ترجع');
      return;
    }
    syncing = true;
    setSyncBar((q.length + sq.length) ? ('بيبعت ' + (q.length + sq.length) + ' زيارة...') : 'بيبعت الخطة...');
    var ids = q.map(function(v){ return v.id; });
    var sids = sq.map(function(s){ return s.id; });
    var batch = q.slice();
    var body = { token: SYNC.token, rep: ST.rep, visits: q.map(payloadOf).concat(sq.map(startPayloadOf)) };
    if(pday){
      body.plans = (ST.plans[pday]||[]).map(function(e){ return planPayloadOf(e, ST.rep); });
      body.planClear = pday;
      body.planIntent = PLANINTENT[pday] ? 'clear' : 'save';
    }
    fetch(SYNC.url, {
      method:'POST',
      headers:{'Content-Type':'text/plain;charset=utf-8'},
      body: JSON.stringify(body)
    }).then(function(r){ return r.json(); })
      .then(function(res){
        if(res && res.ok){
          if(res.rep) applyServerRep(res.rep);
          ST.visits.forEach(function(v){ if(ids.indexOf(v.id)>=0){ v.synced = true; delete v.rejected; } });
          (ST.starts||[]).forEach(function(s){ if(sids.indexOf(s.id)>=0){ s.synced = true; delete s.rejected; } });
          syncMetaReset();
          if(pday && res && res.plansOk){
            (ST.plans[pday]||[]).forEach(function(e){ e.synced = true; });
            ST.planDirty = ST.planDirty || {};
            delete ST.planDirty[pday];
            delete PLANINTENT[pday];
          } else if(pday && res && !res.plansOk){
            delete ST.planDirty[pday];
            save(ST);
            setSyncBar('الخطة مش اتحفظت: ' + (res.plansError || 'السيرفر رفضها'));
          }
          save(ST);
          if(pendingPlanDay()) setTimeout(function(){ syncNow(true); }, 80);
          markBannerSent(ids);
          setSyncBar(ids.length ? ('اتسجلت في الشيت ✓ (' + ids.length + ')')
            : (sids.length ? 'بداية اليوم اتسجلت في الشيت ✓' : 'الخطة اتزامنت ✓'), true);
          setTimeout(function(){ if(pendingCount()===0) setSyncBar(''); }, 2500);
        } else {
          // رفض حقيقي من الشيت: بنعلّم السطور ونوقف المحاولة التلقائية لحد ما المندوب يدوس «زامن دلوقتي»
          var why = String((res && (res.error || res.message)) || 'رفض من الشيت').slice(0, 140);
          batch.forEach(function(v){ v.rejected = {reason: why, at: Date.now()}; });
          (ST.starts||[]).forEach(function(s){ if(sids.indexOf(s.id)>=0) s.rejected = {reason: why, at: Date.now()}; });
          save(ST);
          setSyncBar('الشيت رفض ' + batch.length + ' زيارة: ' + why + ' — محفوظة في «سجلي»، دوس «زامن دلوقتي» تجربها تاني');
        }
      })
      .catch(function(){
        // الشبكة قطعت ومش عارفين وصلت ولا لأ
        syncMetaFail();
        verifySent(batch).then(function(n){
          if(n){ setSyncBar('اتأكدنا إن ' + n + ' زيارة وصلت الشيت ✓', true); }
          else { setSyncBar((q.length + sq.length) + ' زيارة محفوظة على الموبايل — هتتبعت لوحدها أول ما الشبكة ترجع'); }
        });
      })
      .then(function(){
        syncing = false; renderLog(); renderSyncBtn(); renderHeader(); renderStart();
        if(syncQueued){ syncQueued = false; setTimeout(function(){ syncNow(true); }, 60); }
      });
  }"""
s = s[:i] + new_sync + s[j + len("\n  }") :]

# ---------- 2) pendingCount skips rejected ----------
rep("""  function pendingCount(){ return ST.visits.filter(function(v){ return !v.synced; }).length +
    (ST.starts||[]).filter(function(s){ return !s.synced; }).length; }""",
    """  function pendingCount(){ return ST.visits.filter(function(v){ return !v.synced && !v.rejected; }).length +
    (ST.starts||[]).filter(function(s){ return !s.synced && !s.rejected; }).length; }
  function rejectedCount(){ return ST.visits.filter(function(v){ return !!v.rejected; }).length +
    (ST.starts||[]).filter(function(s){ return !!s.rejected; }).length; }""")

# ---------- 3) the save banner: queued vs confirmed ----------
rep("""  function showSavedBanner(v){
    var w = $('savedBanner'); if(!w) return;
    var n = $('savedName'), sub = $('savedSub'), cnt = countOn(v.d);
    if(n) n.textContent = v.name;
    var locNote = v.loc ? (' · المكان اتسجل' + (v.loc.acc != null ? ' ±' + Math.round(v.loc.acc) + 'م' : '')) : ' · من غير لوكيشن';
    if(sub) sub.textContent = (isLateVisit(v)
      ? ('زيارة يوم ' + ddmmOf(v.d) + ' — متأخرة · ' + cnt + ' زيارة في اليوم ده')
      : ('اتسجلت النهاردة · ' + cnt + ' زيارة النهاردة')) + locNote;
    w.classList.remove('hide');
  }""",
    """  var bannerVisit = '';
  function showSavedBanner(v){
    var w = $('savedBanner'); if(!w) return;
    var n = $('savedName'), sub = $('savedSub'), cnt = countOn(v.d);
    bannerVisit = v.id || '';
    if(n) n.textContent = v.name;
    var locNote = v.loc ? (' · المكان اتسجل' + (v.loc.acc != null ? ' ±' + Math.round(v.loc.acc) + 'م' : '')) : '';
    var queued = !v.synced;
    w.classList.toggle('queued', queued);
    var ic = w.querySelector('.sb-ic'); if(ic) ic.textContent = queued ? '⏳' : '✓';
    if(sub) sub.textContent = queued
      ? ('محفوظة على الموبايل — لسه ما وصلتش الشيت. هتتبعت لوحدها أول ما النت يرجع' + locNote)
      : ((isLateVisit(v) ? ('زيارة يوم ' + ddmmOf(v.d) + ' — متأخرة · ' + cnt + ' زيارة في اليوم ده')
          : ('اتسجلت في الشيت ✓ · ' + cnt + ' زيارة النهاردة')) + locNote);
    w.classList.remove('hide');
  }
  function markBannerSent(ids){
    var w = $('savedBanner');
    if(!w || w.classList.contains('hide') || !bannerVisit || !ids || ids.indexOf(bannerVisit) < 0) return;
    w.classList.remove('queued');
    var ic = w.querySelector('.sb-ic'); if(ic) ic.textContent = '✓';
    var sub = $('savedSub');
    if(sub) sub.textContent = 'وصلت الشيت ✓ — اتسجلت';
    setTimeout(function(){ hideSavedBanner(); }, 4000);
  }""")

# ---------- 4) header shows the queue ----------
rep("""  function renderHeader(){
    $('repLine').textContent = ST.rep ? ST.rep + ' · ' + (ST.visits.length) + ' زيارة مسجلة' : 'اختار اسمك من الإعدادات';
    $('todayPill').textContent = countToday() + ' زيارة النهاردة';
  }""",
    """  function renderHeader(){
    $('repLine').textContent = ST.rep ? ST.rep + ' · ' + (ST.visits.length) + ' زيارة مسجلة' : 'اختار اسمك من الإعدادات';
    var p = pendingCount();
    $('todayPill').textContent = countToday() + ' زيارة النهاردة' + (p ? ' · ' + p + ' مستنية' : '');
  }""")

# ---------- 5) per-row state in سجلي ----------
rep("""      var dline = el('div','d', v.d + ' · ' + vKind + (v.prod.length? ' · '+v.prod.join('، ') : '') + (isQuality(v)?' · جودة':'') + (v.synced? '' : ' · مش متزامن'));""",
    """      var dline = el('div','d', v.d + ' · ' + vKind + (v.prod.length? ' · '+v.prod.join('، ') : '') + (isQuality(v)?' · جودة':'') +
        (v.rejected ? ' · مرفوضة من الشيت' : (v.synced ? ' · في الشيت ✓' : ' · محفوظة على الموبايل — مستنية نت')));
      if(v.rejected) dline.style.color = '#8C2F1E';""")

# ---------- 6) settings card + retry ----------
rep("""  function renderSyncBtn(){
    var b = $('syncState'); if(!b) return;
    if(!SYNC.url || !SYNC.token){ b.textContent = 'المزامنة مش متظبطة. كل زيارة محفوظة على الموبايل ومش بتضيع.'; return; }
    var p = pendingCount();
    b.textContent = p ? (p + ' زيارة لسه ما اتزامنتش. هتتبعت لوحدها أول ما يبقى فيه نت.') : 'كل الزيارات اتزامنت ✓';
  }""",
    """  function renderSyncBtn(){
    var b = $('syncState'); if(!b) return;
    if(!SYNC.url || !SYNC.token){ b.textContent = 'المزامنة مش متظبطة. كل زيارة محفوظة على الموبايل ومش بتضيع.'; return; }
    var p = pendingCount(), rj = rejectedCount();
    b.textContent = rj
      ? (rj + ' زيارة الشيت رفضها. محفوظة في «سجلي» — دوس «زامن دلوقتي» تجربها تاني.')
      : (p ? (p + ' زيارة محفوظة على الموبايل ومستنية نت. هتتبعت لوحدها أول ما الشبكة ترجع.')
           : 'كل الزيارات وصلت الشيت ✓');
  }""")

rep("""  $('syncBtn').addEventListener('click', function(){ syncNow(false); renderSyncBtn(); });""",
    """  $('syncBtn').addEventListener('click', function(){
    ST.visits.forEach(function(v){ if(v.rejected) delete v.rejected; });
    (ST.starts||[]).forEach(function(s){ if(s.rejected) delete s.rejected; });
    syncMetaReset(); save(ST); renderLog();
    syncNow(false); renderSyncBtn();
  });""")

# ---------- 7) amber banner while queued ----------
rep("#savedBanner .sb-ic{width:34px;height:34px;flex:0 0 34px;border-radius:50%;background:#fff;color:var(--mid);",
    "#savedBanner.queued{background:#B4552B}\n#savedBanner.queued .sb-ic{color:#B4552B}\n"
    "#savedBanner .sb-ic{width:34px;height:34px;flex:0 0 34px;border-radius:50%;background:#fff;color:var(--mid);")

# ---------- 8) START card says whether it is only on the phone ----------
rep("""               (isNaN(when) ? '' : ' · ' + durText(Date.now() - when)) + '</div></div>' +""",
    """               (isNaN(when) ? '' : ' · ' + durText(Date.now() - when)) +
               (st.synced ? '' : (st.rejected ? ' · الشيت رفضها — جرّب تاني من الإعدادات' : ' · محفوظة على الموبايل — مستنية نت')) + '</div></div>' +""")

p.write_text(s, encoding='utf-8')

m = s.replace('<title>زياراتي · Ortho_4</title>', '<title>متابعة الفريق · Ortho_4</title>').replace(
    "  var ROLE = 'rep';            // 'rep' أو 'manager' — بيتغير في نسخة المدير",
    "  var ROLE = 'manager';            // 'rep' أو 'manager' — بيتغير في نسخة المدير")
pathlib.Path('/workspace/field-log/manager.html').write_text(m, encoding='utf-8')

i2 = s.find('<script>\n(function(){'); j2 = s.find('</script>', i2)
open('/tmp/app.js', 'w', encoding='utf-8').write(s[i2+len('<script>'):j2])
print('offline queue patched')
