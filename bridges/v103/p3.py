import sys; sys.path[:0]=['bridges/v103']
def edit(f,pairs):
    s=open(f,encoding="utf-8",newline="").read(); nl="\r\n" if "\r\n" in s else "\n"
    for a,b in pairs:
        a,b=a.replace("\n",nl),b.replace("\n",nl); assert s.count(a)==1,(f,s.count(a),a[:70]); s=s.replace(a,b)
    compile(s,f,"exec"); open(f,"w",encoding="utf-8",newline="").write(s); print(f,"ok")
edit("detail_build.py",[('''            if ctx.get("survey_rails"):                        # the guardrails where they really stand (survey)
''','''            import mainroads as MRg_
            if MRg_.on():                                      # v103: measured rails AND the rules (rails.py)
                import rails as RL_
                RL_.build(B, B.S)
            elif ctx.get("survey_rails"):                      # the guardrails where they really stand (survey)
'''),
('''        stream = np.zeros((self.N, 2), bool)
        for i in check:
''','''        stream = np.zeros((self.N, 2), bool)
        bank_, none_ = np.zeros(self.N, bool), np.zeros(self.N, bool)
        import mainroads as MRg_
        if MRg_.on():                                          # v103: a road the photos have well above the ground model; no rail where photos show none
            import rails as RL_
            import road_heights as RH_
            bank_ = RH_.dz_line(np.c_[self.cx, self.cy])[0] > 2.0
            nn_ = RL_._Near(22.0)
            nn_.add(RL_.load()["none"])
            none_[::4] = nn_.hit(np.c_[self.cx, self.cy][::4])
            none_ |= np.roll(none_, 1) | np.roll(none_, 2) | np.roll(none_, 3)
        for i in check:
'''),
('''                n_stream += int(stream[i, si])
''','''                if bank_[i] and drop[i, si] > 0.6:
                    flag[i] = True
                elif none_[i] and drop[i, si] < 3.0:
                    flag[i] = False
                n_stream += int(stream[i, si])
''')])
edit("touge.py",[('''def _rail_run(B, P, out, z=None):
    g = B.g
''','''def _rail_run(B, P, out, z=None):
    g = B.g
    if getattr(B, "rails_put", None) is not None:          # (rails.py: nothing twice at one place)
        B.rails_put.append(np.asarray(P, float))
''')])
