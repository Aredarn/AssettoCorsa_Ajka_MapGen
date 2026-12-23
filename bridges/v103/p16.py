f="bridges/v103/terrlod.py"; s=open(f,encoding="utf-8").read()
def rep(a,b):
    global s; assert s.count(a)==1,(s.count(a),a[:80]); s=s.replace(a,b)
rep('G_ROAD, G_LAND, ROAD_M = 12.0, 32.0, 45.0','G_ROAD, G_LAND, G_WILD, ROAD_M, WILD_M = 13.0, 32.0, 60.0, 45.0, 300.0')
rep('points about 30 m apart\n(12 m near roads)','points about 30 m apart\n(13 m near roads, 60 m where no road is within 300 m)')
rep('''    # clusters over every material alike''','''    R2 = np.unique(key(np.vstack(road), WILD_M / 2)) if road else np.zeros(0, np.int64)
    base = np.floor(X / (WILD_M / 2)).astype(np.int64) + 200000
    land = np.zeros(len(X), bool)
    for a in (-2, -1, 0, 1, 2):
        for b in (-2, -1, 0, 1, 2):
            k = (base[:, 0] + a) * 1000003 + base[:, 1] + b
            if len(R2):
                land |= R2[np.clip(np.searchsorted(R2, k), 0, len(R2) - 1)] == k
    # clusters over every material alike''')
rep('''    ck = np.where(nearroad, key(X, G_ROAD) * 2 + 1, key(X, G_LAND) * 2)''','''    ck = np.where(nearroad, key(X, G_ROAD) * 4 + 1, np.where(land, key(X, G_LAND) * 4, key(X, G_WILD) * 4 + 2))''')
open(f,"w",encoding="utf-8").write(s); compile(s,f,"exec"); print("ok")
