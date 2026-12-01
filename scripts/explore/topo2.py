import json, sys, math, collections
exec(open(__import__("os").path.join(__import__("os").path.dirname(__file__),"topo.py")).read().split("for tol in")[0])
uf,nodes,dang=analyse(0.01)
u=UF(N); byn=collections.defaultdict(list)
for e in range(2*N): byn[uf.f(e)].append(e//2)
for ps in byn.values():
    for q in ps[1:]: u.u(ps[0],q)
km=collections.defaultdict(float); mem=collections.defaultdict(list)
for i in range(N): r=u.f(i); km[r]+=plen[i]; mem[r].append(i)
big=max(km,key=km.get)
for r in sorted(km,key=km.get,reverse=True)[1:6]:
    ps=[pipes[i][1] for i in mem[r]]
    c=collections.Counter((p["WATERLINETYPE"],p["PIPE_SIZE"],p["PIPE_MAT"]) for p in ps).most_common(3)
    names=collections.Counter(p["ASS_DESC_1"] for p in ps).most_common(3)
    x,y=pipes[mem[r][0]][0][0][:2]
    print(f"comp {km[r]/1000:.1f} km: {c} {names} at MGA55 {x:.0f},{y:.0f}; gap to main comp:",
          round(min(near_other_in(pipes[i][0][k],big,mem_big) for i in mem[r] for k in (0,-1)),1) if False else "")
# crossings: segment pairs intersecting at interior points (not at a shared node)
def inter(a,b,c,d):
    def cr(o,p,q): return (p[0]-o[0])*(q[1]-o[1])-(p[1]-o[1])*(q[0]-o[0])
    d1,d2,d3,d4=cr(c,d,a),cr(c,d,b),cr(a,b,c),cr(a,b,d)
    return (d1*d2<0) and (d3*d4<0)
seen=set(); cross=0; crossbig=0
for cell,lst in seg.items():
    for x in range(len(lst)):
        i,k=lst[x]
        for y in range(x+1,len(lst)):
            j,m=lst[y]
            if i==j: continue
            key=(min((i,k),(j,m)),max((i,k),(j,m)))
            if key in seen: continue
            seen.add(key)
            A,B=pipes[i][0][k],pipes[i][0][k+1]; C,D=pipes[j][0][m],pipes[j][0][m+1]
            if inter(A,B,C,D):
                cross+=1
                if pipes[i][1]["WATERLINETYPE"]!=104 or pipes[j][1]["WATERLINETYPE"]!=104: crossbig+=1
print("pipe crossings without a node:",cross,"(involving a non-104 main:",crossbig,")")
# point features: distance to nearest active main
def ptcheck(fn,filt):
    pts=json.load(open(fn))["features"]; ds=collections.Counter(); onnode=0
    nodeset=collections.defaultdict(list)
    for e,pt in enumerate(E): nodeset[(int(pt[0]//1),int(pt[1]//1))].append(pt)
    res=[]
    for f in pts:
        p=f["properties"]
        if not filt(p) or not f["geometry"]: continue
        pt=f["geometry"]["coordinates"]; d,_,_=near_other(pt,-1,50)
        res.append(d)
    b=[0.01,0.5,2,10,50]
    h=collections.Counter(next((x for x in b if d<=x),">50") for d in res)
    print(f"  {fn} n={len(res)}: "+", ".join(f"<={x}m:{h[x]}" for x in b+['>50']))
print("distance of point assets to nearest active main:")
ptcheck("Network_Structure.geojson",lambda p:True)
ptcheck("Regulator.geojson",lambda p:True)
ptcheck("System_Valve.geojson",lambda p:p["NOTINUSE"]=="N")
ptcheck("Hydrant.geojson",lambda p:p.get("NOTINUSE")=="N")
