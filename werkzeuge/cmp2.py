import zipfile,re,sys,html
def load(path):
    z=zipfile.ZipFile(path); wb=z.read('xl/workbook.xml').decode()
    rm=dict(re.findall(r'Id="(rId\d+)"[^>]*Target="([^"]+)"',z.read('xl/_rels/workbook.xml.rels').decode()))
    ss=[html.unescape(''.join(re.findall(r'<t[^>]*>(.*?)</t>',si,re.S))) for si in re.findall(r'<si>(.*?)</si>',z.read('xl/sharedStrings.xml').decode(),re.S)]
    st=z.read('xl/styles.xml').decode()
    xfs=re.findall(r'<xf [^>]*?(?:/>|>.*?</xf>)',re.search(r'<cellXfs[^>]*>(.*?)</cellXfs>',st,re.S).group(1),re.S)
    fonts=re.findall(r'<font>.*?</font>|<font/>',re.search(r'<fonts[^>]*>(.*?)</fonts>',st,re.S).group(1),re.S)
    fills=re.findall(r'<fill>.*?</fill>',re.search(r'<fills[^>]*>(.*?)</fills>',st,re.S).group(1),re.S)
    borders=re.findall(r'<border[ >].*?</border>|<border/>',re.search(r'<borders[^>]*>(.*?)</borders>',st,re.S).group(1),re.S)
    nf=dict(re.findall(r'<numFmt numFmtId="(\d+)" formatCode="([^"]*)"',st))
    dx=re.findall(r'<dxf>.*?</dxf>',st,re.S)
    def style(i):
        x=xfs[int(i)]; g=lambda k: (re.search(k+r'="(\d+)"',x) or [None,'0'])[1]
        return (nf.get(g('numFmtId'),g('numFmtId')),fonts[int(g('fontId'))],fills[int(g('fillId'))],borders[int(g('borderId'))],re.sub(r'<xf [^>]*>','',x))
    res={}
    for a in re.findall(r'<sheet ([^>]*)/>',wb):
        n=html.unescape(re.search(r'name="([^"]*)"',a).group(1)); p='xl/'+rm[re.search(r'r:id="([^"]*)"',a).group(1)]
        x=z.read(p).decode(); vals={}; sty={}
        for m in re.finditer(r'<c r="([A-Z]+\d+)"([^>]*?)(?:/>|>(.*?)</c>)',x,re.S):
            r,attrs,body=m.group(1),m.group(2),m.group(3) or ''
            f=re.search(r'<f[^>]*>(.*?)</f>',body,re.S); v=re.search(r'<v>(.*?)</v>',body,re.S); v=v.group(1) if v else None
            if v is not None and 't="s"' in attrs: v=ss[int(v)]
            vals[r]=(html.unescape(f.group(1)) if f else None, v)
            s=re.search(r's="(\d+)"',attrs); sty[r]=style(s.group(1) if s else 0)
        cfs=[re.sub(r'dxfId="(\d+)"',lambda m:dx[int(m.group(1))],c) for c in re.findall(r'<conditionalFormatting.*?</conditionalFormatting>',x,re.S)]
        meta=dict(merges=sorted(re.findall(r'<mergeCell ref="([^"]+)"',x)),cf=cfs,dv=re.findall(r'<dataValidation .*?</dataValidation>',x,re.S),
                  cols=re.sub(r' style="\d+"','',(re.search(r'<cols>.*?</cols>',x,re.S) or [''])[0]),
                  rows=re.findall(r'<row r="(\d+)"[^>]*?(ht="[^"]*")',x),view=re.findall(r'<sheetView [^>]*>',x),
                  pm=re.findall(r'<(?:pageMargins|pageSetup|headerFooter)[^>]*>',x),pb=re.findall(r'<(?:rowBreaks|colBreaks).*?</(?:rowBreaks|colBreaks)>',x,re.S))
        res[n]=(vals,sty,meta)
    return res
A=load(sys.argv[1]); B=load(sys.argv[2])
T=[0,0,0]
for n,(vb,sb,mb) in B.items():
    va,sa,ma=A[n]
    dv=[k for k in set(va)|set(vb) if va.get(k)!=vb.get(k)]
    ds=[k for k in set(sa)|set(sb) if sa.get(k)!=sb.get(k)]
    dm=[k for k in mb if ma[k]!=mb[k]]
    T[0]+=len(dv);T[1]+=len(ds);T[2]+=len(dm)
    print(f'{n:28} Zellen={len(vb):6} Wert/Formel-Abw={len(dv)} Format-Abw={len(ds)} Layout-Abw={dm}')
    for k in sorted(dv)[:3]: print('    ',k,va.get(k),'->',vb.get(k))
print('TOTAL',T)
