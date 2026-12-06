"""Minimal reader for Natural Earth shapefiles (.shp polygons + .dbf attributes).

No third-party packages: shapefile and dBASE formats are simple enough to read by hand.
"""
import struct


def read_dbf(path, encoding='utf-8'):
    with open(path, 'rb') as f:
        data = f.read()
    num_records, header_len, record_len = struct.unpack('<IHH', data[4:12])
    fields = []
    pos = 32
    while data[pos] != 0x0D:
        raw = data[pos:pos + 32]
        name = raw[:11].split(b'\x00')[0].decode('ascii')
        ftype = chr(raw[11])
        length = raw[16]
        fields.append((name, ftype, length))
        pos += 32
    rows = []
    for i in range(num_records):
        start = header_len + i * record_len
        rec = data[start:start + record_len]
        if rec[:1] == b'*':  # deleted
            rows.append(None)
            continue
        off = 1
        row = {}
        for name, ftype, length in fields:
            value = rec[off:off + length].decode(encoding, errors='replace').replace('\x00', '').strip()
            off += length
            if ftype in 'NF':
                try:
                    value = float(value) if value else None
                except ValueError:
                    value = None
            row[name] = value
        rows.append(row)
    return fields, rows


def read_shp(path):
    """Return a list of shapes; each shape is a list of rings; each ring a list of (lon, lat)."""
    with open(path, 'rb') as f:
        data = f.read()
    shapes = []
    pos = 100
    while pos < len(data):
        _, content_words = struct.unpack('>ii', data[pos:pos + 8])
        content = data[pos + 8:pos + 8 + content_words * 2]
        pos += 8 + content_words * 2
        shape_type = struct.unpack('<i', content[:4])[0]
        if shape_type == 0:
            shapes.append([])
            continue
        if shape_type not in (5, 15, 25):
            raise ValueError('unexpected shape type %d' % shape_type)
        num_parts, num_points = struct.unpack('<ii', content[36:44])
        parts = list(struct.unpack('<%di' % num_parts, content[44:44 + 4 * num_parts]))
        pts_off = 44 + 4 * num_parts
        coords = struct.unpack('<%dd' % (2 * num_points), content[pts_off:pts_off + 16 * num_points])
        points = list(zip(coords[0::2], coords[1::2]))
        parts.append(num_points)
        shapes.append([points[parts[k]:parts[k + 1]] for k in range(num_parts)])
    return shapes
