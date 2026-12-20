"""Hand-built visual feature extractor; no pretrained model or network calls."""
from __future__ import annotations
import hashlib

def inspect_frame(image):
    rgb = image.convert("RGB")
    pixels = list(rgb.resize((16, 12)).getdata())
    gray = [round((r*.299 + g*.587 + b*.114)/16) for r,g,b in pixels]
    spatial = bytes(max(0,min(15,v)) for v in gray)
    hist = [0]*12
    for r,g,b in pixels:
        hist[min(3,r//64)] += 1
        hist[4+min(3,g//64)] += 1
        hist[8+min(3,b//64)] += 1
    edges=[]
    for y in range(12):
        for x in range(16):
            i=y*16+x
            if x<15: edges.append(min(15,abs(gray[i]-gray[i+1])))
            if y<11: edges.append(min(15,abs(gray[i]-gray[i+16])))
    edge_avg=sum(edges)//max(1,len(edges))
    packed=spatial+bytes(min(255,n//3) for n in hist)+bytes([edge_avg])
    digest=hashlib.blake2b(packed,digest_size=12).hexdigest()
    return {"state":digest,"spatial":tuple(spatial),"histogram":tuple(hist),"edge_level":edge_avg}

def visual_change(previous,current):
    if previous is None: return 0.0
    a,b=previous["spatial"],current["spatial"]
    spatial=sum(abs(x-y) for x,y in zip(a,b))/(len(a)*15)
    ah,bh=previous["histogram"],current["histogram"]
    color=sum(abs(x-y) for x,y in zip(ah,bh))/(2*16*12)
    edge=abs(previous["edge_level"]-current["edge_level"])/15
    return max(0.0,min(1.0,spatial*.65+color*.25+edge*.10))
