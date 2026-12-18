import sys,zipfile,struct,re,posixpath,html
sys.path.insert(0,sys.argv[3]); from xlsb import *; from rgce import *
A=zipfile.ZipFile(sys.argv[1]); B=zipfile.ZipFile(sys.argv[2])
assert B.testzip() is None
def info(z):
    sh=[];names=[];xti=None;bv=None
    for t,d,s,e in recs(z.read('xl/workbook.bin')):
        if t==156: st,tid=struct.unpack_from('<II',d,0); rid,o=xws(d,8); nm,o=xws(d,o); sh.append((nm,tid,rid,st))
        if t==39: itab,=struct.unpack_from('<I',d,5); nm,o=xws(d,9); names.append((nm,itab))
        if t==362: n,=struct.unpack_from('<I',d,0); xti=[struct.unpack_from('<iii',d,4+12*k) for k in range(n)]
        if t==158: bv=struct.unpack_from('<II',d,20)
    return sh,names,xti,bv
sa,na,xa,_=info(A); sb,nb,xb,bv=info(B)
print('sheets',[s[0] for s in sb]); print('bookview',bv)
assert len(xa)==len(xb)
# XTI: every entry must point to the same sheet NAME (or deleted)
for (s1,a1,_),(s2,a2,_) in zip(xa,xb):
    if s1==0 and a1>=0:
        exp=sa[a1][0] if sa[a1][0] in [x[0] for x in sb] else None
        got=sb[a2][0] if a2>=0 else None
        assert exp==got,(exp,got)
    else: assert (s1,a1)==(s2,a2)
print('XTI ok')
for i in range(22):
    assert na[i][0]==nb[i][0] or nb[i][0].startswith('_entfernt'),(i,na[i],nb[i])
print('names 0..21 same position; first 22:',[n for n,_ in nb[:22]])
for nm,it in nb:
    assert it==0xFFFFFFFF or it<len(sb)
    if it!=0xFFFFFFFF: print('  local name',nm,'->',sb[it][0])
# rels & content types
ct=B.read('[Content_Types].xml').decode()
defaults=set(re.findall(r'Default Extension="([^"]+)"',ct)); ovr=set(p.lstrip('/') for p in re.findall(r'PartName="([^"]+)"',ct))
names_b=set(B.namelist())
for p in names_b:
    assert p in ovr or p.rsplit('.',1)[-1] in defaults or p=='[Content_Types].xml',p
assert ovr<=names_b, ovr-names_b
for p in names_b:
    if p.endswith('.rels'):
        base=posixpath.dirname(posixpath.dirname(p))
        for r in re.findall(r'<Relationship [^>]*/>',B.read(p).decode()):
            a=dict(re.findall(r'(\w+)="([^"]*)"',r))
            if a.get('TargetMode')=='External': continue
            t=html.unescape(a['Target']); full=t.lstrip('/') if t.startswith('/') else posixpath.normpath(posixpath.join(base,t))
            assert full in names_b,(p,full)
print('rels + content types ok')
# kept sheet parts byte-identical
ra=dict(re.findall(r'Id="(rId\d+)"[^>]*Target="([^"]+)"',A.read('xl/_rels/workbook.bin.rels').decode()))
rb=dict(re.findall(r'Id="(rId\d+)"[^>]*Target="([^"]+)"',B.read('xl/_rels/workbook.bin.rels').decode()))
for (nm,tid,rid,st) in sb:
    oa=[x for x in sa if x[0]==nm][0]
    assert (tid,rid,st)==oa[1:]
    assert A.read('xl/'+ra[rid])==B.read('xl/'+rb[rid])
same=sum(1 for p in names_b if p in A.namelist() and A.read(p)==B.read(p))
print('kept sheets byte-identical; identical parts',same,'of',len(names_b),'changed:',sorted(p for p in names_b if A.read(p)!=B.read(p)))
