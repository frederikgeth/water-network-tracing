import json, sys, collections
fc=json.load(open(sys.argv[1]))["features"]
n=len(fc); print("features",n)
keys=list(fc[0]["properties"].keys())
for k in keys:
    vals=[f["properties"].get(k) for f in fc]
    empty=sum(1 for v in vals if v in (None,""," ",0) )
    c=collections.Counter(vals)
    print(f"{k:16s} empty/0/null={empty/n:6.1%}  distinct={len(c):6d}  top={c.most_common(6)}")
geomtypes=collections.Counter(f["geometry"]["type"] if f["geometry"] else None for f in fc)
print("geom",geomtypes)
