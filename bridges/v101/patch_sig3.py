f="town_extras.py"; s=open(f,encoding="utf8").read()
old='''    step = B.c["step"]
    placed = []
    for v, a, b in mly_local or ():
        if not v or not v.startswith("object--traffic-light"):
            continue
        i, d = B.nearest(a, b)
        if d > 16.0 or any(math.hypot(a - p[0], b - p[1]) < 5.0 for p in placed):
            continue'''
new='''    step = B.c["step"]
    placed = []
    # v101: where city.signals builds the junction (the streets' approaches), no second set of posts from here
    city_ = []
    S_ = getattr(B, "S", None)
    if S_ is not None and S_.get("net") is not None:
        try:
            import junctions as JN_
            city_ = [ap["node"] for ap in JN_.signal_approaches(S_)]
        except Exception:  # noqa
            city_ = []

    def by_city(a, b):
        return any(math.hypot(a - p[0], b - p[1]) < 45.0 for p in city_)
    for v, a, b in mly_local or ():
        if not v or not v.startswith("object--traffic-light"):
            continue
        i, d = B.nearest(a, b)
        if d > 16.0 or any(math.hypot(a - p[0], b - p[1]) < 5.0 for p in placed) or by_city(a, b):
            continue'''
assert s.count(old)==1; s=s.replace(old,new)
old2='''        p = _node(e, to_local)
        i, d = B.nearest(*p)
        if d > 12.0 or any(math.hypot(B.cx[i] - q[0], B.cy[i] - q[1]) < 30.0 for q in placed):
            continue'''
new2='''        p = _node(e, to_local)
        i, d = B.nearest(*p)
        if d > 12.0 or any(math.hypot(B.cx[i] - q[0], B.cy[i] - q[1]) < 30.0 for q in placed) or by_city(*p):
            continue'''
assert s.count(old2)==1; s=s.replace(old2,new2)
open(f,"w",encoding="utf8").write(s); print("ok")
