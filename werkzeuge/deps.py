import zipfile,re,sys,html,collections
z=zipfile.ZipFile(sys.argv[1])
wb=z.read('xl/workbook.xml').decode()
rels=z.read('xl/_rels/workbook.xml.rels').decode()
rmap=dict(re.findall(r'Id="(rId\d+)"[^>]*Target="([^"]+)"',rels))
sheets=[]
for m in re.finditer(r'<sheet ([^>]*)/>',wb):
    a=m.group(1)
    name=html.unescape(re.search(r'name="([^"]*)"',a).group(1))
    rid=re.search(r'r:id="([^"]*)"',a).group(1)
    sheets.append((name,'xl/'+rmap[rid].replace('/xl/','').lstrip('/')))
names=[s[0] for s in sheets]
def refs(f):
    out=set()
    for q in re.findall(r"'((?:[^']|'')+)'!",f): out.add(q.replace("''","'"))
    for u in re.findall(r"(?<![\w'\]])([A-Za-zÄÖÜäöüß_][\w\.äöüÄÖÜß&]*)!",f): out.add(u)
    return out
dn=re.findall(r'<definedName ([^>]*)>(.*?)</definedName>',wb,re.S)
print('== defined names (non-print) ==')
for a,v in dn:
    n=re.search(r'name="([^"]*)"',a).group(1)
    if 'Print_Area' in n or 'Print_Titles' in n: continue
    print(' ',n,'=',html.unescape(v)[:120])
deps=collections.defaultdict(collections.Counter)
indirect=collections.Counter(); ext=collections.Counter()
for name,p in sheets:
    x=z.read(p).decode('utf-8','replace')
    for f in re.findall(r'<f[^>]*>(.*?)</f>',x,re.S):
        f=html.unescape(f)
        if 'INDIRECT' in f.upper(): indirect[name]+=1
        if re.search(r'\[\d+\]',f): ext[name]+=1
        for r in refs(f):
            r2=re.sub(r'^\[\d+\]','',r)
            if r2!=name: deps[name][r2]+=1
print('== deps ==')
for name in names:
    d=deps.get(name)
    print(f'{name}: ', dict(d) if d else '-', f' INDIRECT={indirect[name]}' if indirect[name] else '', f' EXT={ext[name]}' if ext[name] else '')
