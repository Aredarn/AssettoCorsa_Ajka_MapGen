s=open("ajka_landmarks.py",encoding="utf-8").read()
o1='''def handles(osm_id):
    try:
        return int(osm_id) in SPECS
    except (TypeError, ValueError):
        return False
'''
n1='''def handles(osm_id):
    try:
        import plant_yard as PY_                  # v101: the woodchip hall and store by the Gyar utca crossing
        return int(osm_id) in SPECS or PY_.handles(osm_id)
    except (TypeError, ValueError):
        return False
'''
o2='''def build_building(B, osm_id, P, tags):
    sp = SPECS.get(int(osm_id))
    if sp is None:
        return False
'''
n2='''def build_building(B, osm_id, P, tags):
    import plant_yard as PY_
    if PY_.handles(osm_id):
        return PY_.build_building(B, osm_id, _ccw(P))
    sp = SPECS.get(int(osm_id))
    if sp is None:
        return False
'''
o3='''    B.notes["ajka_landmark_extras"] = n
'''
n3='''    B.notes["ajka_landmark_extras"] = n
    try:                                         # v101: the power plant's side of the Gyar utca crossing (plant_yard.py)
        import plant_yard as PY_
        PY_.build(B, elements, to_local)
    except Exception as e:  # noqa
        import traceback
        print("[track] plant yard failed:", e)
        traceback.print_exc()
'''
for o,n in ((o1,n1),(o2,n2),(o3,n3)):
    assert s.count(o)==1,o[:40]; s=s.replace(o,n)
open("ajka_landmarks.py","w",encoding="utf-8").write(s); print("ok")
