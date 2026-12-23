p='trackcfg.py'; b=open(p,'rb').read(); nl=b'\r\n' if b.count(b'\r\n')>b.count(b'\n')/2 else b'\n'; s=b.decode('utf8').replace('\r\n','\n')
def rep(a,c):
    global s
    assert s.count(a)==1,(s.count(a),a[:60]); s=s.replace(a,c)
rep("""        # the works road's bridge over the Padrag - Tosok road: the road runs under it in a cutting (the driver)
""","""        # the works road's bridge over the Padrag - Tosok road (73129): the street stays on the ground (Street View 238 / 234 /
        # 229 m), the works road climbs over it. Up to v103 the street was sunk 5.5 m instead, a dip the driver felt; v103's
        # finished files were corrected by bridges/v103/lift.py. For the next build of Ajka, NOT tried on a test box yet.
""")
rep("underpasses=[dict(bridge=424764399, road=98861840, depth=5.5, reach=75.0)],","underpasses=[dict(bridge=424764399, road=98861840, **{\"raise\": True}, clearance=6.4, reach=160.0)],")
open(p,'wb').write(s.encode('utf8').replace(b'\n',nl))
