f="trackcfg.py"; s=open(f,encoding="utf-8",newline="").read(); nl="\r\n" if "\r\n" in s else "\n"
a="T = TRACKS[NAME]"+nl; assert s.count(a)==1
s=s.replace(a,'if NAME in ("ajka", "ajka_ext", "bakony2", "papa"):                    # v103: v102\'s rules for main roads and signs, photo heights, rails, paint everywhere'+nl+'    TRACKS[NAME].setdefault("main_roads", True)'+nl+'    TRACKS[NAME].setdefault("sign_plan", True)'+nl+a)
compile(s,f,"exec"); open(f,"w",encoding="utf-8",newline="").write(s); print("ok")
