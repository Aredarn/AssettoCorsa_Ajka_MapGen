f="bridges/v103/LISTA.md"; s=open(f,encoding="utf-8",newline="").read(); nl="\r\n" if "\r\n" in s else "\n"
def row(k,v):
    global s; L=s.split(nl); i=[j for j,l in enumerate(L) if l.startswith("| "+k+" |")]; assert len(i)==1,(k,len(i)); c=L[i[0]].split("|"); c[3],c[4]=" "+v[0]+" "," "+v[1]+" "; L[i[0]]="|".join(c); s=nl.join(L)
K="notes folder v103_kepek/"
row("1",("built road against the map line: v102 453 of 2909 straights swing, boxes 0 of 1093; s_kanyar_es_hatso_ut.jpg","boxes good; count again after the full build (check_built.txt)"))
row("2",("box vc_varoslod2 against 13 photo drives: 90 % within 1.4 m (v102 2.9), six Street View points within 1.5 m, steepest 5.7 % (8.7); 8as_varoslod_magassag.png","box good; the other places after the full build"))
row("3",("rails.json 188 measured runs, 52.9 km (Balaton included), plus rule; box pictures","boxes good; metres per region from the build logs"))
row("4",("box vc_arena: link, three roundabouts, housing estate; arena_8229.jpg","box good; km without asphalt (miss.py) after the full build"))
row("5",("paint_plan.py; five back roads agree with Street View: 73121, 84104, 83124, 7339, 7311","boxes good"))
row("B, B2, 13",("on copies of v102: Ajka 24.4 -> 11.5 M triangles, Veszprem's own file 2476 -> 1586 draw calls","tools ready; not tried in the game"))
s=s.replace("## Check table",'''## F. Decided on the way
- 2026-12-22 21:20, trees measured on the aerial photo were built 1.67 times too tall (found by section-builder). Fixed in build_track.py, pictures fak_elotte_utana.jpg. Changes the look of every roadside: the coordinator may veto it before the full build (trackcfg "tree_heights": False).
- 2026-12-22 21:40, one region for Veszprem, no sixth one. Estimate: the new town parts add ~220 MB, sills and lintels left off walls no road sees save ~230 MB over all regions.

## Check table''',1).replace("\n",nl) if nl=="\n" else s
open(f,"w",encoding="utf-8",newline="").write(s); print("ok")
