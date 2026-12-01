import json, sys, math, collections
fc=json.load(open(sys.argv[1]))["features"]
incl_conduits = len(sys.argv)>2 and sys.argv[2]=="conduits"
pipes=[]
for f in fc:
    p=f["properties"]
    if p["NOTINUSE"]!="N": continue
    if p["DESCRIPT"]=="WATER CONDUITS" and not incl_conduits: continue
    if p["DESCRIPT"]=="WATER SCOUR PIPE": continue
    g=f["geometry"]; parts=[g["coordinates"]] if g["type"]=="LineString" else g["coordinates"]
    for c in parts:
        if len(c)>=2: pipes.append((c,p))
N=len(pipes); print("pipes",N, "conduits included" if incl_conduits else "")
plen=[sum(math.dist(a,b) for a,b in zip(c,c[1:])) for c,_ in pipes]
class UF:
    def __init__(s,n): s.p=list(range(n))
    def f(s,x):
        while s.p[x]!=x: s.p[x]=s.p[s.p[x]]; x=s.p[x]
        return x
    def u(s,a,b): s.p[s.f(a)]=s.f(b)
# endpoints: index 2i (start), 2i+1 (end)
E=[]
for c,_ in pipes: E+= [tuple(c[0][:2]),tuple(c[-1][:2])]
# segment index (5 m cells)
CELL=5.0
seg=collections.defaultdict(list)
for i,(c,_) in enumerate(pipes):
    for k,(a,b) in enumerate(zip(c,c[1:])):
        x0,x1=sorted((a[0],b[0])); y0,y1=sorted((a[1],b[1]))
        for gx in range(int(x0//CELL),int(x1//CELL)+1):
            for gy in range(int(y0//CELL),int(y1//CELL)+1):
                seg[(gx,gy)].append((i,k))
def pdseg(p,a,b):
    ax,ay=a[0],a[1]; bx,by=b[0],b[1]; dx,dy=bx-ax,by-ay; L2=dx*dx+dy*dy
    t=0 if L2==0 else max(0,min(1,((p[0]-ax)*dx+(p[1]-ay)*dy)/L2))
    return math.hypot(p[0]-ax-t*dx,p[1]-ay-t*dy), t
def near_other(pt,i,r):
    """nearest distance from pt to any segment of a pipe != i; also whether nearest is at that pipe's endpoint"""
    best=(1e9,None,False)
    gx,gy=int(pt[0]//CELL),int(pt[1]//CELL); R=int(r//CELL)+1
    for X in range(gx-R,gx+R+1):
        for Y in range(gy-R,gy+R+1):
            for j,k in seg.get((X,Y),()):
                if j==i: continue
                c=pipes[j][0]; d,t=pdseg(pt,c[k],c[k+1])
                if d<best[0]:
                    atend=(k==0 and t==0) or (k==len(c)-2 and t==1)
                    best=(d,j,atend)
    return best
def analyse(tol):
    uf=UF(2*N)
    grid=collections.defaultdict(list)
    for e,pt in enumerate(E):
        grid[(int(pt[0]//max(tol,1e-3)),int(pt[1]//max(tol,1e-3)))].append(e)
    for (gx,gy),es in grid.items():
        for X in (gx-1,gx,gx+1):
            for Y in (gy-1,gy,gy+1):
                for e in es:
                    for e2 in grid.get((X,Y),()):
                        if e2>e and math.dist(E[e],E[e2])<=tol: uf.u(e,e2)
    deg=collections.Counter(uf.f(e) for e in range(2*N))
    nodes=len(deg); dang=[e for e in range(2*N) if deg[uf.f(e)]==1]
    return uf,nodes,dang
for tol in (0.001,0.01,0.1,0.5,1.0):
    uf,nodes,dang=analyse(tol)
    print(f"endpoint-snap tol {tol:>5} m: nodes {nodes:6d}  dangling endpoints {len(dang):6d} ({len(dang)/(2*N):.1%})")
# detailed at 0.01 m
uf,nodes,dang=analyse(0.01)
bins=[0.001,0.01,0.1,0.5,1,2,5,10]; hist=collections.Counter(); interior=collections.Counter()
links=[]
for e in dang:
    i=e//2; d,j,atend=near_other(E[e],i,10)
    b=next((x for x in bins if d<=x),">10")
    hist[b]+=1
    if not atend: interior[b]+=1
    if d<=0.5 and j is not None: links.append((i,j))
print("dangling endpoints by distance to nearest OTHER pipe (any point on it):")
for b in bins+[">10"]: print(f"   <= {b}: {hist[b]:6d}   (of which touching mid-line: {interior[b]})")
# components: pipes joined by shared endpoint nodes (0.01) + endpoint-on-line links (0.5m)
def comps(extra):
    u=UF(N)
    byn=collections.defaultdict(list)
    for e in range(2*N): byn[uf.f(e)].append(e//2)
    for ps in byn.values():
        for q in ps[1:]: u.u(ps[0],q)
    for a,b in extra: u.u(a,b)
    km=collections.defaultdict(float); n=collections.Counter()
    for i in range(N): r=u.f(i); km[r]+=plen[i]; n[r]+=1
    s=sorted(km.values(),reverse=True); T=sum(s)
    print(f"   components {len(s)}; largest {s[0]/1000:.1f} km ({s[0]/T:.1%}); top5 km {[round(x/1000,1) for x in s[:5]]}; comps<100m: {sum(1 for x in s if x<100)}")
print("connectivity, endpoint-to-endpoint only (0.01 m):"); comps([])
print("connectivity, plus endpoint-on-line within 0.5 m:"); comps(links)
