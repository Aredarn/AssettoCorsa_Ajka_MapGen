p='bridges/v103/LISTA.md'; s=open(p,encoding='utf8').read(); a="- trackcfg underpasses (fent)."; assert s.count(a)==1
s=s.replace(a,"- trackcfg underpasses (fent): ÁTÍRVA 2026-12-23 (raise=True, clearance 6.4, reach 160; régi: bridges/bak103/trackcfg.py.0), próbadobozon MÉG NEM próbálva: Ajka építése előtt doboz (2850,-4350,3350,-3900).")
a="- 16:11 Két hegyi"; assert s.count(a)==1; s=s.replace("  A forrásban MÉG NEM: ajka","  A forrásban akkor még nem (lásd H): ajka")
s=s.replace("# v103 list. STARTED","# v103 list. INSTALLED 2026-12-23 17:00 (the user: \"Igen, telepítsd\"). STARTED",1); open(p,'w',encoding='utf8',newline='\n').write(s)
p='HANDOFF.md'; h=open(p,encoding='utf8').read().rstrip('\n')+"""

**2026-12-23 17:00: v103 INSTALLED** (coordinator, the user: "Igen, telepítsd") from `out_merged/ajka_bakony_v103_draw`: 551 files, 58 kn5s by hard link. That folder and `out_merged/ajka_bakony_v103` are READ ONLY from now on. Backup of v102: `out_merged/installed_backup_v102_20261223`.
trackcfg `underpasses` changed to raise=True for the next build of Ajka (copy `bridges/bak103/trackcfg.py.0`), not tried on a test box. No v104 build started: the list is part H of `bridges/v103/LISTA.md`, it waits for the user's word. Nothing heavy while the user drives; the Windows memory test is still to come.
"""
open(p,'w',encoding='utf8',newline='\n').write(h)
