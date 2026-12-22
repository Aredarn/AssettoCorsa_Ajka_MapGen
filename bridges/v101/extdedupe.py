"""extdedupe.py <in.ini> <out.ini>: ext_config.ini carries each region's whole block once more (merge_regions.py appends them), so
grass, lamp and material settings stood there five times. A block that says exactly the same as an earlier one of the same name is
left out, with the comment lines above it; one that differs stays, and is named here."""
import re
import sys

t = open(sys.argv[1], encoding="utf-8", newline="").read().replace("\r\n", "\n")
parts, cur = [], [[], None, []]                         # [comment lines above, name, body lines]
for ln in t.split("\n"):
    if re.match(r"^\[[^\]]+\]", ln):
        up = []                                         # the comments right above a header belong to it
        b = cur[2] if cur[1] is not None else cur[0]
        while b and (b[-1].startswith(";") or not b[-1].strip()):
            up.insert(0, b.pop())
        parts.append(cur); cur = [up, ln.strip(), []]
    elif cur[1] is None:
        cur[0].append(ln)
    else:
        cur[2].append(ln)
parts.append(cur)
key = lambda b: tuple(x.split(";")[0].strip() for x in b if x.split(";")[0].strip())      # noqa: E731
seen, out, gone, differ = {}, [], 0, []
# [INCLUDE: ...] and [INCLUDE] count too: one of each kind is enough
for up, nm, body in parts:
    if nm is None:
        out += up; continue
    k = key(body)
    if k in seen.get(nm, ()):
        gone += 1; continue
    if nm in seen:
        differ.append(nm)
    seen.setdefault(nm, []).append(k)
    out += up + [nm] + body
open(sys.argv[2], "w", encoding="utf-8", newline="\n").write(re.sub(r"\n{3,}", "\n\n", "\n".join(out)))
print("ext_config: %d blocks -> %d, %d repeated ones left out; same name but other content: %s" % (len(parts) - 1, len(parts) - 1 - gone, gone, differ or "none"))
