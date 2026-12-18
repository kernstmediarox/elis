import struct
def recs(b):
    """yield (type, payload, start, end) for each record"""
    i=0;n=len(b)
    while i<n:
        st=i;t=0;s=0
        for k in range(2):
            v=b[i];i+=1;t|=(v&0x7f)<<(7*k)
            if not v&0x80:break
        for k in range(4):
            v=b[i];i+=1;s|=(v&0x7f)<<(7*k)
            if not v&0x80:break
        yield t,b[i:i+s],st,i+s;i+=s
def enc(t,payload):
    out=bytearray()
    v=t
    while True:
        b=v&0x7f;v>>=7
        out.append(b|(0x80 if v else 0))
        if not v:break
    v=len(payload)
    while True:
        b=v&0x7f;v>>=7
        out.append(b|(0x80 if v else 0))
        if not v:break
    return bytes(out)+payload
def xws(d,o):
    n=struct.unpack_from('<I',d,o)[0];o+=4
    if n==0xFFFFFFFF: return None,o
    return d[o:o+2*n].decode('utf-16le'),o+2*n
