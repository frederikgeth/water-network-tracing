import json, sys, collections, math, datetime
fc=json.load(open(sys.argv[1]))["features"]
def L(f):
    g=f["geometry"]; parts=[g["coordinates"]] if g["type"]=="LineString" else g["coordinates"]
    return sum(math.dist(a,b) for p in parts for a,b in zip(p,p[1:]))
tot=collections.defaultdict(float); cnt=collections.Counter()
for f in fc:
    p=f["properties"]; l=L(f); f["_L"]=l
    tot[(p["WATERLINETYPE"],p["DESCRIPT"] if p["DESCRIPT"] in ("WATER CONDUITS",) else "pipe",p["NOTINUSE"])]+=l
print("km by WATERLINETYPE/conduit/NOTINUSE:")
for k,v in sorted(tot.items()): print(" ",k,round(v/1000,1))
act=[f for f in fc if f["properties"]["NOTINUSE"]=="N" and f["properties"]["DESCRIPT"]!="WATER CONDUITS"]
print("active non-conduit features",len(act),"km",round(sum(f["_L"] for f in act)/1000,1))
def tab(key,fs,top=20):
    d=collections.defaultdict(float)
    for f in fs: d[f["properties"][key]]+=f["_L"]
    T=sum(d.values())
    for k,v in sorted(d.items(),key=lambda x:-x[1])[:top]: print(f"   {str(k):12s} {v/1000:8.1f} km {v/T:6.1%}")
print("ACTIVE by PIPE_SIZE"); tab("PIPE_SIZE",act,40)
print("ACTIVE by PIPE_MAT"); tab("PIPE_MAT",act,30)
print("ACTIVE by ACCURACY"); tab("ACCURACY",act)
print("ACTIVE by OWNERSHIP"); tab("OWNERSHIP",act)
print("conduits DESCRIPT sizes/mats:",collections.Counter((f["properties"]["PIPE_SIZE"],f["properties"]["PIPE_MAT"]) for f in fc if f["properties"]["DESCRIPT"]=="WATER CONDUITS").most_common(8))
print("WATERLINETYPE x DESCRIPT:",collections.Counter((f["properties"]["WATERLINETYPE"],f["properties"]["DESCRIPT"]) for f in fc).most_common(40))
yrs=collections.Counter()
for f in act:
    d=f["properties"]["CONST_DATE"]
    y=None if d is None else (datetime.datetime(1970,1,1)+datetime.timedelta(milliseconds=d)).year
    yrs[(y//10*10) if y else None]+=f["_L"]/1000
print("ACTIVE km by construction decade:",sorted(((k,round(v,1)) for k,v in yrs.items()),key=lambda x:(x[0] is None,x[0])))
