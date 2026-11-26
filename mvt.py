"""
mvt.py - minimal Mapbox Vector Tile (protobuf) decoder, enough for Mapillary coverage / detection tiles.
decode(data, z, x, y) -> {layer name: [dict(type, coords=[(lon, lat), ...], props={...}, id)]}
"""
import math
import struct


def _varint(b, i):
    r = s = 0
    while True:
        c = b[i]
        i += 1
        r |= (c & 0x7F) << s
        if not c & 0x80:
            return r, i
        s += 7


def _fields(b):
    """yield (field number, wire type, value) of one protobuf message"""
    i = 0
    n = len(b)
    while i < n:
        key, i = _varint(b, i)
        f, wt = key >> 3, key & 7
        if wt == 0:
            v, i = _varint(b, i)
        elif wt == 1:
            v = b[i:i + 8]
            i += 8
        elif wt == 2:
            ln, i = _varint(b, i)
            v = b[i:i + ln]
            i += ln
        elif wt == 5:
            v = b[i:i + 4]
            i += 4
        else:
            raise ValueError("unsupported wire type %d" % wt)
        yield f, wt, v


def _packed(b):
    out = []
    i = 0
    while i < len(b):
        v, i = _varint(b, i)
        out.append(v)
    return out


def _zz(n):
    return (n >> 1) ^ -(n & 1)


def _value(b):
    for f, wt, v in _fields(b):
        if f == 1:
            return bytes(v).decode("utf-8", "replace")
        if f == 2:
            return struct.unpack("<f", v)[0]
        if f == 3:
            return struct.unpack("<d", v)[0]
        if f in (4, 5):
            return v
        if f == 6:
            return _zz(v)
        if f == 7:
            return bool(v)
    return None


def decode(data, z, tx, ty):
    out = {}
    n = 2 ** z
    for f, wt, layer in _fields(data):
        if f != 3:
            continue
        name, feats, keys, vals, extent = "", [], [], [], 4096
        for lf, lwt, lv in _fields(layer):
            if lf == 1:
                name = bytes(lv).decode()
            elif lf == 2:
                feats.append(lv)
            elif lf == 3:
                keys.append(bytes(lv).decode())
            elif lf == 4:
                vals.append(_value(lv))
            elif lf == 5:
                extent = lv
        res = []
        for fb in feats:
            fid, tags, gtype, geom = None, [], 0, []
            for ff, fwt, fv in _fields(fb):
                if ff == 1:
                    fid = fv
                elif ff == 2:
                    tags = _packed(fv)
                elif ff == 3:
                    gtype = fv
                elif ff == 4:
                    geom = _packed(fv)
            props = {keys[tags[k]]: vals[tags[k + 1]] for k in range(0, len(tags) - 1, 2)}
            coords = []
            cx = cy = 0
            i = 0
            while i < len(geom):
                cmd, cnt = geom[i] & 7, geom[i] >> 3
                i += 1
                if cmd in (1, 2):
                    for _ in range(cnt):
                        cx += _zz(geom[i])
                        cy += _zz(geom[i + 1])
                        i += 2
                        X = (tx + cx / extent) / n
                        Y = (ty + cy / extent) / n
                        lon = X * 360.0 - 180.0
                        lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * Y))))
                        coords.append((lon, lat))
            res.append(dict(id=fid, type=gtype, coords=coords, props=props))
        out[name] = res
    return out
