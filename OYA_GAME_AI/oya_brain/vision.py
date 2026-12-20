"""Hand-built visual features and coarse state abstraction; no pretrained model/network calls."""
from __future__ import annotations


def inspect_frame(image):
    rgb = image.convert("RGB")
    small = rgb.resize((16, 12))
    pixels = list(small.getdata())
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

    # Coarse red/blue HUD color signals. This reports color presence only;
    # it does not identify players, infer teams, or select targets.
    red_signal = 0
    blue_signal = 0
    for r, g, b in pixels:
        if r >= 150 and r >= g * 1.45 and r >= b * 1.30:
            red_signal += 1
        if b >= 130 and b >= r * 1.25 and b >= g * 1.10:
            blue_signal += 1

    pooled=[]
    for gy in range(3):
        for gx in range(4):
            block=[gray[y*16+x] for y in range(gy*4,(gy+1)*4)
                   for x in range(gx*4,(gx+1)*4)]
            pooled.append(min(7, sum(block)//(len(block)*2)))
    total=max(1,sum(hist))
    colors=tuple(min(3, int((sum(hist[i:i+4])/total)*12)) for i in (0,4,8))
    state="".join(format(v,"x") for v in pooled)+"-"+ "".join(map(str,colors)) + f"-{min(7,edge_avg//2)}"
    return {
        "state": state,
        "spatial": tuple(spatial),
        "histogram": tuple(hist),
        "edge_level": edge_avg,
        "red_signal": red_signal,
        "blue_signal": blue_signal,
    }


def visual_change(previous,current):
    if previous is None: return 0.0
    a,b=previous["spatial"],current["spatial"]
    spatial=sum(abs(x-y) for x,y in zip(a,b))/(len(a)*15)
    ah,bh=previous["histogram"],current["histogram"]
    color=sum(abs(x-y) for x,y in zip(ah,bh))/(2*16*12)
    edge=abs(previous["edge_level"]-current["edge_level"])/15
    return max(0.0,min(1.0,spatial*.65+color*.25+edge*.10))
