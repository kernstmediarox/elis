"""Build a trimmed copy of the xlsb: keep only KEEP sheets, everything else byte-identical.
usage: python3 -I build.py <in.xlsb> <out.xlsb> <libdir>
"""
import sys, zipfile, struct, re, posixpath, html
sys.path.insert(0, sys.argv[3])
from xlsb import recs, enc, xws

SRC, DST = sys.argv[1], sys.argv[2]
KEEP = ["PJP", "Listen", "Besetzungsplan", "Standard Config", "MA-Planung unproduktiv",
        "Übersicht Urlaubsplanung", "Mitarbeiterplanung2026", "Kw 53 keine Spät am 31.12.",
        "KW 01 2027", "KW02 2027"]

zin = zipfile.ZipFile(SRC)
wb = zin.read('xl/workbook.bin')
wbrels = zin.read('xl/_rels/workbook.bin.rels').decode('utf-8')
relattrs = {}
for r in re.findall(r'<Relationship [^>]*/>', wbrels):
    a = dict(re.findall(r'(\w+)="([^"]*)"', r)); relattrs[a['Id']] = a

# ---------- pass 1: collect sheets ----------
sheets = []  # (name, tabid, rid, state)
for t, d, s, e in recs(wb):
    if t == 156:
        st, tid = struct.unpack_from('<II', d, 0)
        rid, o = xws(d, 8); nm, o = xws(d, o)
        sheets.append((nm, tid, rid, st))
names = [x[0] for x in sheets]
assert all(k in names for k in KEEP), 'keep sheet missing'
old2new = {}
for i, (nm, tid, rid, st) in enumerate(sheets):
    if nm in KEEP: old2new[i] = len(old2new)
keep_rids = {sheets[i][2] for i in old2new}
del_rids = {x[2] for x in sheets} - keep_rids
keep_tabids = {sheets[i][1] for i in old2new}

# names: index of last name that is not a Print_Area -> deleted names up to here become placeholders
name_recs = []
for t, d, s, e in recs(wb):
    if t == 39:
        fl, = struct.unpack_from('<I', d, 0); itab, = struct.unpack_from('<I', d, 5)
        nm, o = xws(d, 9); name_recs.append((nm, itab))
last_ref = max(i for i, (nm, it) in enumerate(name_recs) if nm != 'Print_Area')

# pivot caches: keep only if a kept sheet owns a pivot table
def part_rels(part):
    rp = posixpath.join(posixpath.dirname(part), '_rels', posixpath.basename(part) + '.rels')
    if rp not in zin.namelist(): return rp, []
    x = zin.read(rp).decode('utf-8')
    out = []
    for r in re.findall(r'<Relationship [^>]*/>', x):
        a = dict(re.findall(r'(\w+)="([^"]*)"', r))
        if a.get('TargetMode') == 'External': continue
        tgt = a['Target']
        full = tgt.lstrip('/') if tgt.startswith('/') else posixpath.normpath(posixpath.join(posixpath.dirname(part), tgt))
        out.append(full)
    return rp, out

def sheet_part(rid):
    return posixpath.normpath(posixpath.join('xl', relattrs[rid]['Target']))

kept_pivot = False
for rid in keep_rids:
    _, tg = part_rels(sheet_part(rid))
    if any('pivotTables/' in x for x in tg): kept_pivot = True
assert not kept_pivot, 'kept sheet owns a pivot table - not handled'
pivot_rids = {i for i, a in relattrs.items() if a['Type'].endswith('/pivotCacheDefinition')}

# ---------- pass 2: rewrite workbook.bin ----------
out = bytearray(); name_i = -1; in_pivot = False; placeholder_n = 0
stats = {'names_dropped': 0, 'names_placeholder': 0, 'names_remapped': 0}
for t, d, s, e in recs(wb):
    if t == 384: in_pivot = True; continue          # BrtBeginPivotCacheIDs
    if in_pivot:
        if t == 385: in_pivot = False               # BrtEndPivotCacheIDs
        continue
    if t == 156:
        rid, o = xws(d, 8)
        if rid in del_rids: continue
    elif t == 158:                                  # BrtBookView
        d = bytearray(d)
        for off in (20, 24):
            v, = struct.unpack_from('<I', d, off)
            struct.pack_into('<I', d, off, old2new.get(v, 0))
        d = bytes(d)
    elif t == 362:                                  # BrtExternSheet
        n, = struct.unpack_from('<I', d, 0); d = bytearray(d)
        for k in range(n):
            sb, a, b = struct.unpack_from('<iii', d, 4 + 12 * k)
            if sb == 0 and a >= 0:
                assert a == b, 'sheet range in XTI'
                na = old2new.get(a, -1)
                struct.pack_into('<iii', d, 4 + 12 * k, sb, na, na)
        d = bytes(d)
    elif t == 39:                                   # BrtName
        name_i += 1
        itab, = struct.unpack_from('<I', d, 5)
        if itab != 0xFFFFFFFF:
            if itab in old2new:
                d = bytearray(d); struct.pack_into('<I', d, 5, old2new[itab]); d = bytes(d)
                stats['names_remapped'] += 1
            elif name_i > last_ref:
                stats['names_dropped'] += 1; continue
            else:
                # placeholder keeps name indices stable: hidden global name = #REF!
                nm, o = xws(d, 9)
                cce, = struct.unpack_from('<I', d, o); p = o + 4 + cce
                cb, = struct.unpack_from('<I', d, p); tail = d[p + 4 + cb:]
                placeholder_n += 1
                newname = f'_entfernt_{placeholder_n}'
                d = (struct.pack('<I', 0x1) + b'\x00' + struct.pack('<I', 0xFFFFFFFF)
                     + struct.pack('<I', len(newname)) + newname.encode('utf-16le')
                     + struct.pack('<I', 2) + b'\x1c\x17' + struct.pack('<I', 0) + tail)
                stats['names_placeholder'] += 1
    out += enc(t, d)
new_wb = bytes(out)

# ---------- workbook rels ----------
def drop_rel(xml, ids):
    def f(m):
        a = dict(re.findall(r'(\w+)="([^"]*)"', m.group(0)))
        return '' if a['Id'] in ids else m.group(0)
    return re.sub(r'<Relationship [^>]*/>', f, xml)
new_wbrels = drop_rel(wbrels, del_rids | pivot_rids)

# ---------- calcChain ----------
cc = bytearray(); cc_kept = cc_drop = 0
for t, d, s, e in recs(zin.read('xl/calcChain.bin')):
    if t == 63:
        if struct.unpack_from('<I', d, 0)[0] not in keep_tabids: cc_drop += 1; continue
        cc_kept += 1
    cc += enc(t, d)

# ---------- reachability ----------
override = {'xl/workbook.bin': new_wb, 'xl/_rels/workbook.bin.rels': new_wbrels.encode('utf-8'),
            'xl/calcChain.bin': bytes(cc)}
def rels_of(part):
    rp = posixpath.join(posixpath.dirname(part), '_rels', posixpath.basename(part) + '.rels')
    data = override.get(rp) or (zin.read(rp) if rp in zin.namelist() else None)
    if data is None: return None, []
    x = data.decode('utf-8'); res = []
    for r in re.findall(r'<Relationship [^>]*/>', x):
        a = dict(re.findall(r'(\w+)="([^"]*)"', r))
        if a.get('TargetMode') == 'External': continue
        tgt = html.unescape(a['Target'])
        full = tgt.lstrip('/') if tgt.startswith('/') else posixpath.normpath(posixpath.join(posixpath.dirname(part), tgt))
        res.append(full)
    return rp, res
keep_parts = {'[Content_Types].xml', '_rels/.rels'}
stack = [t for t in rels_of('')[1]] if False else []
_, root = None, []
x = zin.read('_rels/.rels').decode('utf-8')
for r in re.findall(r'<Relationship [^>]*/>', x):
    a = dict(re.findall(r'(\w+)="([^"]*)"', r)); stack.append(a['Target'].lstrip('/'))
while stack:
    p = stack.pop()
    if p in keep_parts: continue
    keep_parts.add(p)
    rp, tg = rels_of(p)
    if rp: keep_parts.add(rp)
    stack.extend(tg)
missing = [p for p in keep_parts if p not in zin.namelist()]
assert not missing, missing

# ---------- content types ----------
ct = zin.read('[Content_Types].xml').decode('utf-8')
def ctf(m):
    pn = re.search(r'PartName="([^"]*)"', m.group(0)).group(1).lstrip('/')
    return m.group(0) if pn in keep_parts else ''
override['[Content_Types].xml'] = re.sub(r'<Override [^>]*/>', ctf, ct).encode('utf-8')

# ---------- app.xml ----------
app = zin.read('docProps/app.xml').decode('utf-8')
titles = [html.unescape(v) for v in re.findall(r'<vt:lpstr>(.*?)</vt:lpstr>', re.search(r'<TitlesOfParts>(.*?)</TitlesOfParts>', app, re.S).group(1))]
nsheets = int(re.findall(r'<vt:i4>(\d+)</vt:i4>', app)[0])
ws_titles = titles[:nsheets]; nr_titles = titles[nsheets:]
def owner(t):
    m = re.match(r"^'?(.*?)'?!", t); return m.group(1).replace("''", "'") if m else None
new_ws = [t for t in ws_titles if t in KEEP]
new_nr = [t for t in nr_titles if owner(t) in KEEP]
esc = lambda s: s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
hp = ('<HeadingPairs><vt:vector size="4" baseType="variant"><vt:variant><vt:lpstr>Arbeitsblätter</vt:lpstr></vt:variant>'
      f'<vt:variant><vt:i4>{len(new_ws)}</vt:i4></vt:variant><vt:variant><vt:lpstr>Benannte Bereiche</vt:lpstr></vt:variant>'
      f'<vt:variant><vt:i4>{len(new_nr)}</vt:i4></vt:variant></vt:vector></HeadingPairs>')
tp = (f'<TitlesOfParts><vt:vector size="{len(new_ws)+len(new_nr)}" baseType="lpstr">'
      + ''.join(f'<vt:lpstr>{esc(t)}</vt:lpstr>' for t in new_ws + new_nr) + '</vector></TitlesOfParts>').replace('</vector>', '</vt:vector>')
app = re.sub(r'<HeadingPairs>.*?</HeadingPairs>', hp, app, flags=re.S)
app = re.sub(r'<TitlesOfParts>.*?</TitlesOfParts>', tp, app, flags=re.S)
override['docProps/app.xml'] = app.encode('utf-8')

# ---------- write ----------
with zipfile.ZipFile(DST, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zout:
    for info in zin.infolist():
        if info.filename not in keep_parts: continue
        data = override.get(info.filename, None)
        if data is None: data = zin.read(info.filename)
        zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
        zi.compress_type = zipfile.ZIP_DEFLATED
        zout.writestr(zi, data)

print('sheets kept', len(old2new), 'dropped', len(sheets) - len(old2new))
print('parts kept', len(keep_parts), 'of', len(zin.namelist()))
print('calcChain kept', cc_kept, 'dropped', cc_drop)
print(stats, 'last_ref name index', last_ref)
print('app.xml sheets', new_ws); print('app.xml named', new_nr)
