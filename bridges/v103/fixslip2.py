p='mainroads.py'; s=open(p,encoding='utf8').read()
a="    mask, z = _slips(ways, off, mask, z, zc, log)\n"; assert s.count(a)==1; s=s.replace(a,"")
a="def _slips(ways, off, mask, z, zc, log=print, gap=5.0, most=2.0):"; assert s.count(a)==1; s=s.replace(a,"def slips(S, pins, log=print, gap=5.0, most=3.0):")
a='surface the ground stood 1.3 m askew between them (road 73 south of Veszprem, (31716,-2638))"""\n'; assert s.count(a)==1
s=s.replace(a,'surface the ground stood 1.3 m askew between them (road 73 south of Veszprem, (31716,-2638)). Called with the finished heights -> pins for one more solve, or None"""\n    if not on():\n        return None\n    ways = S["ways"]\n    off = np.cumsum([0] + [len(w["P"]) for w in ways])\n    mask, z = np.array(pins[0], bool), np.array(pins[1], float)\n    zc = np.concatenate([np.asarray(w["z"], float) for w in ways])\n')
i=s.index("def slips("); j=s.index("def heights(",i); q=s[i:j]
q=q.replace("        return mask, z\n    R = ","        return None\n    R = ").replace("    RZ = np.concatenate([np.where(mask[off[n]:off[n + 1]], z[off[n]:off[n + 1]], zc[off[n]:off[n + 1]]) for n in ring])","    RZ = np.concatenate([zc[off[n]:off[n + 1]] for n in ring])").replace("        z0 = np.where(mask[off[n]:off[n + 1]], z[off[n]:off[n + 1]], zc[off[n]:off[n + 1]])\n","        z0 = zc[off[n]:off[n + 1]]\n")
q=q.replace("    if cnt:\n        log(","    if not cnt:\n        return None\n    log(").replace("is not None else \"\"))\n    return mask, z","is not None else \"\"))\n    return mask, z")
s=s[:i]+q+s[j:]; open(p,'w',encoding='utf8',newline='').write(s)
p='build_track.py'; s=open(p,encoding='utf8',newline='').read()
a="""                                  lam=float(TC.T.get("street_lambda", 400.0)), log=log, planes=planes_, obs=obs_,
                                  w_obs=5.0, pins=pins_)
"""; assert s.count(a)==1
s=s.replace(a,a+"""                try:
                    import mainroads as _MR2
                    ps_ = _MR2.slips(S_st, pins_, log=log)            # (v103: slip lanes beside a roundabout at its height)
                    if ps_ is not None:
                        pins_ = ps_
                        _ST.solve_heights(S_st, zfun_st, lambda P_: nearest_many(kd, np.asarray(P_, float)), hw,
                                          lam=float(TC.T.get("street_lambda", 400.0)), log=log, planes=planes_, obs=obs_,
                                          w_obs=5.0, pins=pins_)
                except Exception as e:  # noqa
                    log("slip lanes beside roundabouts skipped:", e)
"""); open(p,'w',encoding='utf8',newline='').write(s)
