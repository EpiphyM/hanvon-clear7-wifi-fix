#!/usr/bin/env python3
"""
Zero-dependency extractor for Hanvon Clear7 / Android A/B OTA packages.
Supports:
  - payload.bin directly
  - merged-*-ota.zip (containing payload.bin)
  - update.zip (containing update/merged-*-ota.zip -> payload.bin)

Usage:
  python3 extract_init_boot.py <update.zip|merged.zip|payload.bin> <output_dir> [partitions...]

Default partitions extracted: init_boot, boot
"""

import bz2
import lzma
import os
import shutil
import struct
import sys
import tempfile
import zipfile


def read_varint(buf, pos):
    val = 0
    shift = 0
    while True:
        b = buf[pos]
        pos += 1
        val |= (b & 0x7F) << shift
        if not (b & 0x80):
            return val, pos
        shift += 7


def parse_pb(buf):
    fields = {}
    pos = 0
    end = len(buf)
    while pos < end:
        tag, pos = read_varint(buf, pos)
        fn = tag >> 3
        wt = tag & 7
        if wt == 0:
            v, pos = read_varint(buf, pos)
        elif wt == 1:
            v = struct.unpack("<Q", buf[pos : pos + 8])[0]
            pos += 8
        elif wt == 2:
            ln, pos = read_varint(buf, pos)
            v = buf[pos : pos + ln]
            pos += ln
        elif wt == 5:
            v = struct.unpack("<I", buf[pos : pos + 4])[0]
            pos += 4
        else:
            raise ValueError(f"Unsupported protobuf wire type {wt}")
        fields.setdefault(fn, []).append(v)
    return fields


def extract_from_payload(payload_path, targets, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    with open(payload_path, "rb") as f:
        magic = f.read(4)
        if magic != b"CrAU":
            raise ValueError(f"Not a valid Android payload.bin (magic={magic!r})")
        ver, manifest_len, meta_sig_len = struct.unpack(">QQI", f.read(20))
        if ver != 2:
            raise ValueError(f"Unsupported payload version: {ver}")
        manifest_bytes = f.read(manifest_len)
        f.seek(meta_sig_len, 1)
        data_offset = f.tell()

        m = parse_pb(manifest_bytes)
        block_size = m.get(3, [4096])[0]
        partitions = m.get(13, [])
        print(f"Payload v{ver}, block_size={block_size}, total_partitions={len(partitions)}")

        found = set()
        for p_bytes in partitions:
            p = parse_pb(p_bytes)
            name = p[1][0].decode("utf-8")
            if name not in targets:
                continue
            found.add(name)
            out_path = os.path.join(out_dir, f"{name}.img")
            ops = p.get(8, [])
            print(f"Extracting {name} ({len(ops)} ops) -> {out_path}")
            with open(out_path, "wb") as out:
                for op_bytes in ops:
                    op = parse_pb(op_bytes)
                    op_type = op[1][0]
                    d_off = op.get(2, [0])[0]
                    d_len = op.get(3, [0])[0]
                    dst_ext = parse_pb(op[6][0])
                    start_block = dst_ext.get(1, [0])[0]
                    num_blocks = dst_ext.get(2, [0])[0]
                    out.seek(start_block * block_size)
                    if op_type == 6:  # ZERO
                        out.write(b"\x00" * (num_blocks * block_size))
                        continue
                    f.seek(data_offset + d_off)
                    raw = f.read(d_len)
                    if op_type == 0:  # REPLACE
                        data = raw
                    elif op_type == 1:  # REPLACE_BZ
                        data = bz2.decompress(raw)
                    elif op_type == 8:  # REPLACE_XZ
                        data = lzma.decompress(raw)
                    else:
                        raise ValueError(f"Unsupported op_type {op_type} in partition {name}")
                    out.write(data)
            print(f"  Done: {os.path.getsize(out_path):,} bytes")

        missing = targets - found
        if missing:
            print(f"Warning: partitions not found in payload: {sorted(missing)}")


def resolve_payload(input_path, tmp_dir):
    if not zipfile.is_zipfile(input_path):
        return input_path

    with zipfile.ZipFile(input_path, "r") as zf:
        names = zf.namelist()
        if "payload.bin" in names:
            print(f"Unpacking payload.bin from {os.path.basename(input_path)}...")
            dst = os.path.join(tmp_dir, "payload.bin")
            with zf.open("payload.bin") as src, open(dst, "wb") as out:
                shutil.copyfileobj(src, out, length=4 * 1024 * 1024)
            return dst

        nested = [n for n in names if n.endswith(".zip")]
        if nested:
            inner_name = nested[0]
            print(f"Unpacking nested archive {inner_name} from {os.path.basename(input_path)}...")
            inner_path = os.path.join(tmp_dir, os.path.basename(inner_name))
            with zf.open(inner_name) as src, open(inner_path, "wb") as out:
                shutil.copyfileobj(src, out, length=4 * 1024 * 1024)
            return resolve_payload(inner_path, tmp_dir)

    raise ValueError(f"Could not find payload.bin inside {input_path}")


def main():
    if len(sys.argv) < 3:
        print(f"Usage: {sys.argv[0]} <update.zip|merged.zip|payload.bin> <output_dir> [partitions...]")
        print("Example: python3 extract_init_boot.py update.zip ./extracted init_boot boot")
        sys.exit(1)

    input_path = sys.argv[1]
    out_dir = sys.argv[2]
    targets = set(sys.argv[3:]) if len(sys.argv) > 3 else {"init_boot", "boot"}

    if not os.path.exists(input_path):
        print(f"Error: file not found: {input_path}")
        sys.exit(1)

    with tempfile.TemporaryDirectory(prefix="hanvon_ota_") as tmp_dir:
        payload_path = resolve_payload(input_path, tmp_dir)
        extract_from_payload(payload_path, targets, out_dir)


if __name__ == "__main__":
    main()
