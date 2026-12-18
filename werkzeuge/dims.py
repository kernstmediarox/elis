import zipfile,struct,re,sys
z=zipfile.ZipFile(sys.argv[1])
def recs(b):
    i=0;n=len(b)
    while i<n:
        t=0;s=0
        for k in range(2):
            v=b[i];i+=1;t|=(v&0x7f)<<(7*k)
            if not v&0x80:break
        for k in range(4):
            v=b[i];i+=1;s|=(v&0x7f)<<(7*k)
            if not v&0x80:break
        yield t,b[i:i+s];i+=s
def xws(d,o):
    n=struct.unpack_from('<I',d,o)[0];o+=4
    return d[o:o+2*n].decode('utf-16le'),o+2*n
rels=z.read('xl/_rels/workbook.bin.rels').decode()
rmap={m[0]:m[1] for m in re.findall(r'Id="(rId\d+)"[^>]*Target="([^"]+)"',rels)}
rmap.update({m[1]:m[0] for m in re.findall(r'Target="([^"]+)"[^>]*Id="(rId\d+)"',rels)})
tot=0
for t,d in recs(z.read('xl/workbook.bin')):
    if t==156:
        state,sid=struct.unpack_from('<II',d,0)
        rid,o=xws(d,8);name,o=xws(d,o)
        tgt=rmap.get(rid,'?');path='xl/'+tgt.lstrip('/').replace('xl/','')
        b=z.read(path)
        dim=None;cells=0;forms=0
        for tt,dd in recs(b):
            if tt==148: dim=struct.unpack_from('<IIII',dd,0)
            elif 1<=tt<=12: cells+=1
            # formula cells types 8,9,10,11
            if tt in (8,9,10,11): forms+=1
        tot+=cells
        st=['','hidden','veryHidden'][state] if state<3 else state
        r=f"{dim[1]+1}x{dim[3]+1}" if dim else '-'
        print(f"{name:32} {st:10} {len(b)//1024:6}KB dim={r:12} cells={cells:8} formulas={forms:8}")
print('total cells',tot)
