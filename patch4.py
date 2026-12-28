import sys, pathlib

p = pathlib.Path('/workspace/field-log/index.html')
s = p.read_text(encoding='utf-8')

def rep(a, b):
    global s
    if s.count(a) != 1:
        print('MISS(%d):' % s.count(a), a[:100].replace('\n', '\\n')); sys.exit(1)
    s = s.replace(a, b, 1)

# 1) ship the hard block
rep("  var LOCMODE = 'warn';", "  var LOCMODE = 'block';")

# 2) actionable refusal text, different for refused permission vs no signal
rep("""    if(locBlocked()) lt = {cls: 'bad', txt: 'مفيش لوكيشن — الزيارة مش هتتحفظ من غيره. دوس «جرّب تاني»، ولو الإذن مقفول افتحه من إعدادات المتصفح.'};""",
    """    if(locBlocked()) lt = {cls: 'bad', txt: (LOC.state === 'denied' || LOC.state === 'unsupported')
      ? 'اللوكيشن مقفول للموقع ده — الزيارة مش هتتحفظ من غيره. افتحه من إعدادات المتصفح (علامة القفل جنب اللينك ← الأذونات ← الموقع) وبعدين «جرّب تاني». كل اللي كتبته محفوظ.'
      : 'مفيش لوكيشن دلوقتي — الزيارة مش هتتحفظ من غيره. روح مكان فيه شبكة (بره، أو جنب الشباك) واضغط «جرّب تاني». كل اللي كتبته محفوظ.'};""")

# 3) the save button becomes a retry while blocked, and never a dead button
rep("""    if(locBlocked()){
      b.disabled = true;
      b.textContent = 'مستني اللوكيشن...';
      b.classList.add('busy');
    } else if(!savingVisit){""",
    """    if(locBlocked()){
      b.disabled = false;                      // مش بيسجل — بيدوّر على لوكيشن
      b.textContent = 'مفيش لوكيشن — دوس لتجربة تاني';
      b.classList.add('busy');
    } else if(!savingVisit){""")

# 4) blocked attempt: tell them what to do, keep the form
rep("""    if(locBlocked()){
      toast('مفيش لوكيشن — الزيارة مش هتتحفظ من غيره');
      locRequest({force: true});
      return;
    }""",
    """    if(locBlocked()){
      toast('مفيش لوكيشن — الزيارة مش هتتحفظ من غيره. اللي كتبته محفوظ، جرّب تاني بعد شوية');
      locRequest({force: true, timeout: 12000});
      return;
    }""")

# 5) keep trying quietly while the form is open, so a rep who walks outside is picked up
rep("""  // في وضع المنع: الزرار مقفول طول ما مفيش لوكيشن""",
    """  var locTimer = null, locTries = 0;
  function stopLocWatchdog(){ if(locTimer){ clearInterval(locTimer); locTimer = null; } }
  function startLocWatchdog(){
    stopLocWatchdog(); locTries = 0;
    locTimer = setInterval(function(){
      if(!sel || locFresh() || savingVisit){ stopLocWatchdog(); return; }
      if(LOC.state === 'denied' || LOC.state === 'unsupported' || locTries >= 8){ stopLocWatchdog(); return; }
      locTries++;
      locRequest({timeout: 10000});
    }, 20000);
  }
  // في وضع المنع: الزرار مقفول طول ما مفيش لوكيشن""")

rep("""    if(!locFresh() && LOC.state !== 'denied' && LOC.state !== 'unsupported') locRequest({timeout: 12000});
    renderLoc();""",
    """    if(!locFresh() && LOC.state !== 'denied' && LOC.state !== 'unsupported') locRequest({timeout: 12000});
    startLocWatchdog();
    renderLoc();""")

rep("""    renderVisitDate(); renderLoc();
  }""",
    """    renderVisitDate(); renderLoc(); stopLocWatchdog();
  }""")

rep("""    var cnt = countToday();
    showSavedBanner(v);""",
    """    var cnt = countToday();
    stopLocWatchdog();
    showSavedBanner(v);""")

# 6) manager chip: old rows say so, anything from today with no location is a red flag
rep("""    if(!loc) return '<span class="locchip none">بدون لوكيشن</span>';""",
    """    if(!loc) return (String(r.d || '') < todayYmd())
      ? '<span class="locchip old">قبل تفعيل اللوكيشن</span>'
      : '<span class="locchip none">بدون لوكيشن</span>';""")
rep(".locchip.none{background:#FBE9E4;color:#8C2F1E;border-color:#EBC3B8}",
    ".locchip.none{background:#FBE9E4;color:#8C2F1E;border-color:#EBC3B8}\n"
    ".locchip.old{background:#F2F2F0;color:#6B6B66;border-color:#E0E0DA}")

p.write_text(s, encoding='utf-8')

m = s.replace('<title>زياراتي · Ortho_4</title>', '<title>متابعة الفريق · Ortho_4</title>').replace(
    "  var ROLE = 'rep';            // 'rep' أو 'manager' — بيتغير في نسخة المدير",
    "  var ROLE = 'manager';            // 'rep' أو 'manager' — بيتغير في نسخة المدير")
pathlib.Path('/workspace/field-log/manager.html').write_text(m, encoding='utf-8')

i = s.find('<script>\n(function(){'); j = s.find('</script>', i)
open('/tmp/app.js', 'w', encoding='utf-8').write(s[i+len('<script>'):j])
print('ok, block mode hardened')
