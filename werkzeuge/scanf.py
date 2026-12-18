import sys,zipfile,struct,re,collections
sys.path.insert(0,sys.argv[2]); from xlsb import *; from rgce import *
z=zipfile.ZipFile(sys.argv[1]); b=z.read('xl/workbook.bin')
rels=z.read('xl/_rels/workbook.bin.rels').decode()
rmap=dict(re.findall(r'Id="(rId\d+)"[^>]*Target="([^"]+)"',rels))
sheets=[];xti=None
for t,d,s,e in recs(b):
    if t==156:
        rid,o=xws(d,8); nm,o=xws(d,o); sheets.append((nm,'xl/'+rmap[rid].lstrip('/').replace('xl/','')))
    if t==362:
        n=struct.unpack_from('<I',d,0)[0]; xti=[struct.unpack_from('<iii',d,4+12*k) for k in range(n)]
KEEP=["PJP","Listen","Besetzungsplan","Standard Config","MA-Planung unproduktiv","Übersicht Urlaubsplanung","Mitarbeiterplanung2026","Kw 53 keine Spät am 31.12.","KW 01 2027","KW02 2027"]
keepidx={i for i,(n,p) in enumerate(sheets) if n in KEEP}
assert len(keepidx)==10
alltypes=collections.Counter()
for i,(n,p) in enumerate(sheets):
    if i not in keepidx: continue
    data=z.read(p); nf=0; fail=collections.Counter(); names=collections.Counter(); bad=collections.Counter(); ext=0
    for t,d,s,e in recs(data):
        alltypes[t]+=1
        o=cell_formula_offset(t,d)
        if o is None: continue
        nf+=1
        cce=struct.unpack_from('<I',d,o)[0]; rg=d[o+4:o+4+cce]
        try: toks=parse(rg)
        except PErr as ex: fail[str(ex)]+=1; continue
        for k,v,off in toks:
            if k=='name': names[v]+=1
            elif k=='namex': names[('x',)+v]+=1
            elif k=='ixti':
                sb,a,bb=xti[v]
                if sb==0 and a>=0 and not (a in keepidx): bad[sheets[a][0]]+=1
                if sb!=0: ext+=1
    print(f'{n}: formulas={nf} parsefail={dict(fail)} names={dict(names)} refs_to_deleted={dict(bad)} external={ext}')
