s=open("city.py",encoding="utf-8").read()
old='''            main = side.get((n, 0 if end == 0 else 1)) if w["prio"] >= 3 and w["w"] >= 4.4 else None
            if main is not None:
'''
new='''            main = side.get((n, 0 if end == 0 else 1)) if w["prio"] >= 3 and w["w"] >= 4.4 else None
            if main is not None and (w.get("dual") or S["ways"][main].get("dual") or (
                    w.get("oneway") and w.get("name") and w.get("name") == S["ways"][main].get("name"))):
                # v101: one carriageway of a divided road where it parts from (or joins) its own road is no side road:
                # no give-way line across it (road 8's 2x2 start east of Ajka and at Herend)
                B.notes["carriageway_split_no_line"] = B.notes.get("carriageway_split_no_line", 0) + 1
                continue
            if main is not None:
'''
assert s.count(old)==1; s=s.replace(old,new)
open("city.py","w",encoding="utf-8").write(s); print("ok")
