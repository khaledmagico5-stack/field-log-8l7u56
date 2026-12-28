import sys, pathlib

p = pathlib.Path('/workspace/field-log/index.html')
s = p.read_text(encoding='utf-8')

def rep(a, b):
    global s
    if s.count(a) != 1:
        print('MISS(%d):' % s.count(a), a[:110].replace('\n', '\\n')); sys.exit(1)
    s = s.replace(a, b, 1)

# helpers: the rep sees the same distance the manager sees, in a calmer colour
rep("""  function renderLog(){""",
    """  // المسافة للمندوب: نفس حساب المدير، بس بلون هادي — رقم وحقيقة، مش حكم.
  function refOfClient(name){
    var k = normName(name);
    var rows = (ST.visits || []).filter(function(v){ return v.loc && normName(v.name) === k; });
    if(!rows.length) return null;
    rows.sort(function(a, b){ return String((a.d || '') + (a.c || '')).localeCompare(String((b.d || '') + (b.c || ''))); });
    return rows[0];
  }
  function repLocChip(v){
    if(!v || !v.loc) return '';
    var accTxt = (v.loc.acc != null ? ' · ±' + Math.round(v.loc.acc) + 'م' : '');
    var ref = refOfClient(v.name);
    if(!ref || ref.id === v.id) return '<span class="locchip ref">مكان مرجع العميل' + accTxt + '</span>';
    var m = haversine(v.loc.lat, v.loc.lon, ref.loc.lat, ref.loc.lon);
    var near = m <= 50;
    var weak = (v.loc.acc != null && v.loc.acc > 150);
    return '<span class="locchip ' + (near ? 'near' : 'farsoft') + '">' +
      (near ? 'قريب' : 'بعيد') + ' · ' + (weak ? '≈' : '') + distText(m) + accTxt + '</span>';
  }
  function renderLog(){""")

# render the chip on each of his own rows
rep("""      if(v.rejected) dline.style.color = '#8C2F1E';""",
    """      if(v.rejected) dline.style.color = '#8C2F1E';
      var lc = repLocChip(v);
      if(lc){ var lw = el('div', 'locrow'); lw.innerHTML = lc; }""")

# append the chip + keep the row layout
rep("""      left.appendChild(dline);""",
    """      left.appendChild(dline);
      if(typeof lw !== 'undefined' && lw) left.appendChild(lw);""")

# a calm explanatory line under the existing hint in سجلي
rep("""      <div class="muted" id="logHint">كل زيارة بتتحفظ على الموبايل ده بس.</div>""",
    """      <div class="muted" id="logHint">كل زيارة بتتحفظ على الموبايل ده بس.</div>
      <div class="muted" style="margin-top:4px">المسافة بتتحسب من مكان أول زيارة للعميل، عشان تشوف لو زيارة اتسجلت من مكان تاني.</div>""")

# calmer far chip for the rep (the manager keeps the red one)
rep(".locchip.near{background:#E7F1EA;color:#1F5B3C;border-color:#BFD9C8}",
    ".locchip.near{background:#E7F1EA;color:#1F5B3C;border-color:#BFD9C8}\n"
    ".locchip.farsoft{background:#FBF0DF;color:#8A4B12;border-color:#EBD3AC}")

p.write_text(s, encoding='utf-8')

m = s.replace('<title>زياراتي · Ortho_4</title>', '<title>متابعة الفريق · Ortho_4</title>').replace(
    "  var ROLE = 'rep';            // 'rep' أو 'manager' — بيتغير في نسخة المدير",
    "  var ROLE = 'manager';            // 'rep' أو 'manager' — بيتغير في نسخة المدير")
pathlib.Path('/workspace/field-log/manager.html').write_text(m, encoding='utf-8')

i = s.find('<script>\n(function(){'); j = s.find('</script>', i)
open('/tmp/app.js', 'w', encoding='utf-8').write(s[i+len('<script>'):j])
print('rep distance chip added')
