import sys,pyproj
tr=pyproj.Transformer.from_crs(32633,4326,always_xy=True)
for a in sys.argv[1:]:
    x,y=map(float,a.split(",")); lon,lat=tr.transform(x+689700,y+5220500); print(a,"%.6f,%.6f"%(lat,lon))
