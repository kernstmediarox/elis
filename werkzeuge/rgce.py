import struct
class PErr(Exception): pass
def parse(rg, cb=None):
    """walk rgce; return list of (kind, value, offset_of_value). raise PErr on unknown"""
    i=0;n=len(rg);out=[]
    while i<n:
        p=rg[i];i+=1
        base=p if p<0x20 else (p&0x1F)|0x20
        if p in (0x18,):
            e=rg[i];i+=1
            if e==0x19: # PtgList
                ixti=struct.unpack_from('<H',rg,i)[0]; out.append(('ixti',ixti,i)); i+=2+2+4+2+2
            elif e in (0x1D,): i+=4  # PtgSxName
            else: raise PErr('ext %x'%e)
            continue
        if p==0x01: i+=4
        elif p==0x02: i+=4+2
        elif 0x03<=p<=0x16: pass
        elif p==0x17: c=struct.unpack_from('<H',rg,i)[0]; i+=2+2*c
        elif p==0x19:
            sub=rg[i]; i+=1
            if sub==0x04: c=struct.unpack_from('<H',rg,i)[0]; i+=2+2*(c+1)
            else: i+=2
        elif p==0x1C or p==0x1D: i+=1
        elif p==0x1E: i+=2
        elif p==0x1F: i+=8
        elif base==0x20: i+=14
        elif base==0x21: i+=2
        elif base==0x22: i+=3
        elif base==0x23: out.append(('name',struct.unpack_from('<I',rg,i)[0],i)); i+=4
        elif base==0x24 or base==0x2A or base==0x2C: i+=6
        elif base==0x25 or base==0x2B or base==0x2D: i+=12
        elif base in (0x26,0x27,0x28): i+=6
        elif base==0x29: i+=2
        elif base==0x39:
            ixti,idx=struct.unpack_from('<HI',rg,i); out.append(('namex',(ixti,idx),i)); i+=6
        elif base in (0x3A,0x3C): out.append(('ixti',struct.unpack_from('<H',rg,i)[0],i)); i+=8
        elif base in (0x3B,0x3D): out.append(('ixti',struct.unpack_from('<H',rg,i)[0],i)); i+=14
        else: raise PErr('ptg %x at %d'%(p,i-1))
    if i!=n: raise PErr('overrun')
    return out
def cell_formula_offset(t,d):
    """return offset of CellParsedFormula (cce) in a formula record payload"""
    if t==9: return 8+8+2
    if t==8:
        c=struct.unpack_from('<I',d,8)[0]; return 8+4+2*c+2
    if t in (10,11): return 8+1+2
    if t==426: return 17  # BrtArrFmla
    if t==427: return 16  # BrtShrFmla
    return None
