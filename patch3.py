import sys, pathlib

p = pathlib.Path('/workspace/field-log/index.html')
s = p.read_text(encoding='utf-8')

def rep(a, b):
    global s
    if s.count(a) != 1:
        print('MISS(%d):' % s.count(a), a[:90].replace('\n', '\\n')); sys.exit(1)
    s = s.replace(a, b, 1)

# 1) mode switch next to the other constants
rep("  var START_KIND = 'بداية اليوم';",
    "  var START_KIND = 'بداية اليوم';\n"
    "  // وضع اللوكيشن في الزيارة:\n"
    "  //   'warn'  = الزيارة بتتحفظ من غير لوكيشن ومتعلمة «بدون لوكيشن» باللون الأحمر عند المدير\n"
    "  //   'block' = مفيش حفظ خالص من غير لوكيشن (الزرار مقفول + رسالة)\n"
    "  var LOCMODE = 'warn';")

# 2) row location: prefer real sheet columns when the script starts sending them
rep("""  function locOfRow(note){""",
    """  function rowLoc(r){
    if(r && r.lat != null && r.lon != null && r.lat !== '' && r.lon !== ''){
      var la = parseFloat(r.lat), lo = parseFloat(r.lon), ac = parseFloat(r.acc);
      if(isFinite(la) && isFinite(lo)) return {lat: la, lon: lo, acc: isFinite(ac) ? ac : null};
    }
    return locOfRow(r && r.note);
  }
  function locOfRow(note){""")

# 3) strip text + save button state for block mode
rep("""  function renderLoc(){
    var lt = locStateText(), s = $('locStrip');
    var retry = (LOC.state === 'denied' || LOC.state === 'unavailable' || LOC.state === 'timeout');
    if(s){
      s.className = 'locline ' + lt.cls;
      s.innerHTML = '<span>' + lt.txt + '</span>' +
        (retry ? ' <button type="button" class="mini" id="locRetry">جرّب تاني</button>' : '');
      var r = $('locRetry');
      if(r) r.onclick = function(){ locRequest({force: true}); };
    }""",
    """  function locBlocked(){ return LOCMODE === 'block' && !(LOC.state === 'ok' && LOC.lat != null); }
  function renderLoc(){
    var lt = locStateText(), s = $('locStrip');
    var retry = (LOC.state === 'denied' || LOC.state === 'unavailable' || LOC.state === 'timeout' || LOC.state === 'idle');
    if(locBlocked()) lt = {cls: 'bad', txt: 'مفيش لوكيشن — الزيارة مش هتتحفظ من غيره. دوس «جرّب تاني»، ولو الإذن مقفول افتحه من إعدادات المتصفح.'};
    if(s){
      s.className = 'locline ' + lt.cls;
      s.innerHTML = '<span>' + lt.txt + '</span>' +
        (retry ? ' <button type="button" class="mini" id="locRetry">جرّب تاني</button>' : '');
      var r = $('locRetry');
      if(r) r.onclick = function(){ locRequest({force: true}); };
    }
    syncSaveGate();""")

# 4) the save gate itself
rep("""  function renderRefHint(){""",
    """  // في وضع المنع: الزرار مقفول طول ما مفيش لوكيشن
  function syncSaveGate(){
    var b = $('saveBtn'); if(!b || !sel) return;
    if(locBlocked()){
      b.disabled = true;
      b.textContent = 'مستني اللوكيشن...';
      b.classList.add('busy');
    } else if(!savingVisit){
      b.disabled = false;
      b.classList.remove('busy');
      updateVisitDateHint();
    }
  }
  function renderRefHint(){""")

# 5) block guard inside saveVisit + keep the button in sync when a client is picked
rep("""    if(!ST.rep){ renderGate(); window.scrollTo(0,0); toast('اختار اسمك الأول'); return; }
    savingVisit = true;""",
    """    if(!ST.rep){ renderGate(); window.scrollTo(0,0); toast('اختار اسمك الأول'); return; }
    if(locBlocked()){
      toast('مفيش لوكيشن — الزيارة مش هتتحفظ من غيره');
      locRequest({force: true});
      return;
    }
    savingVisit = true;""")

rep("""    $('saveBtn').disabled = false;
    var ph = $('pickHint'); if(ph) ph.classList.add('hide');""",
    """    $('saveBtn').disabled = false;
    syncSaveGate();
    var ph = $('pickHint'); if(ph) ph.classList.add('hide');""")

# 6) START follows the same rule in block mode
rep("""    if(locFresh()){ write(locCurrent()); return; }
    if(LOC.state === 'denied' || LOC.state === 'unsupported'){ write(null); return; }""",
    """    if(locFresh()){ write(locCurrent()); return; }
    if(LOCMODE === 'block' && (LOC.state === 'denied' || LOC.state === 'unsupported')){
      if(btn){ btn.disabled = false; btn.textContent = 'START · ابدأ يومك'; }
      toast('مفيش لوكيشن — البداية مش هتتسجل من غيره');
      return;
    }
    if(LOC.state === 'denied' || LOC.state === 'unsupported'){ write(null); return; }""")

# 7) manager chip: red «بدون لوكيشن»
rep("""    if(!loc) return '<span class="locchip none">مفيش لوكيشن</span>';""",
    """    if(!loc) return '<span class="locchip none">بدون لوكيشن</span>';""")
rep(".locchip.none{background:#F2F2F0;color:#6B6B66;border-color:#E0E0DA}",
    ".locchip.none{background:#FBE9E4;color:#8C2F1E;border-color:#EBC3B8}")

# 8) manager row uses rowLoc so real columns win when they exist
rep("""  function locChipHTML(r){
    var loc = locOfRow(r.note);""",
    """  function locChipHTML(r){
    var loc = rowLoc(r);""")
rep("""      var loc = locOfRow(r.note); if(!loc) return;
      var k = normName(r.name); if(!k) return;""",
    """      var loc = rowLoc(r); if(!loc) return;
      var k = normName(r.name); if(!k) return;""")
rep("""      var loc = locOfRow(s.note);
      var acc = (loc && loc.acc != null) ? Math.round(loc.acc) : null;""",
    """      var loc = rowLoc(s);
      var acc = (loc && loc.acc != null) ? Math.round(loc.acc) : null;""")

p.write_text(s, encoding='utf-8')

m = s.replace('<title>زياراتي · Ortho_4</title>', '<title>متابعة الفريق · Ortho_4</title>').replace(
    "  var ROLE = 'rep';            // 'rep' أو 'manager' — بيتغير في نسخة المدير",
    "  var ROLE = 'manager';            // 'rep' أو 'manager' — بيتغير في نسخة المدير")
pathlib.Path('/workspace/field-log/manager.html').write_text(m, encoding='utf-8')

i = s.find('<script>\n(function(){'); j = s.find('</script>', i)
open('/tmp/app.js', 'w', encoding='utf-8').write(s[i+len('<script>'):j])
print('ok, LOCMODE added')
