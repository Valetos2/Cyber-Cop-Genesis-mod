#!/usr/bin/env python3
"""Build a private walk-through scene pack from the owner's local 39t03 image."""
import argparse
import base64
from collections import Counter, deque
from hashlib import sha256
import json
from pathlib import Path
from struct import unpack_from

from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_MEM_READ
from unicorn.m68k_const import (UC_CPU_M68K_M68000, UC_M68K_REG_PC, UC_M68K_REG_A7,
                                UC_M68K_REG_SR)

SOURCE = "ae0a49ecac1bbb687ae254c826aed8d0fd497ab1de1df406e90b558f839c39a8"
SLOTS = ["5F", "4F", "3F", "2F", "1F", "G", "PARKING", "WAREHOUSE"] + [
    "L" + str(i) for i in range(1, 9)]
WIDTH, DEPTH = 80, 50
# Catalog numbers and the displayed height at full scale, not compressed sizes.
PROPS = {
    0x89: (0, 26), 0x8a: (15, 27), 0x8f: (169, 45), 0x90: (30, 14),
    0x91: (120, 32), 0x93: (181, 58), 0x94: (41, 32), 0x95: (184, 42),
    0x96: (54, 100), 0x97: (55, 100), 0x99: (129, 28), 0x9a: (174, 120),
    0x9c: (283, 42), 0x9d: (284, 19), 0x9e: (286, 19), 0x9f: (39, 41),
    0xa0: (134, 41), 0xa1: (40, 41), 0xa3: (38, 41),
}
ACTORS = {
    0x8004: ((191, 15), (199, 81)), 0x8006: ((219, 25), (230, 73)),
    0x801c: ((66, 98),), 0x8119: ((80, 80),), 0x811a: ((139, 98),),
    0x811b: ((57, 98),),
}
DOORS = (0x84, 0xc4, 0xa2, 0xe2, 0xa4, 0xe4)


def b64(data):
    return base64.b64encode(data).decode("ascii")


def load_map(rom, bank, slot):
    """Call only the setup and placement routines in a fresh emulated machine."""
    cpu = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
    cpu.ctl_set_cpu_model(UC_CPU_M68K_M68000)
    for addr, length in [(0, 0x400000), (0xffff0000, 65536), (0xa00000, 0x20000),
                         (0xc00000, 65536)]:
        cpu.mem_map(addr, length)
    cpu.mem_write(0, rom)
    cpu.reg_write(UC_M68K_REG_SR, 0x2700)
    cpu.hook_add(UC_HOOK_MEM_READ, lambda uc, *_: uc.mem_write(0xa11100, bytes(2)),
                 begin=0xa11100, end=0xa11100)

    def call(pc):
        stop, stack = 0x1efff0, 0xfffffe00
        cpu.reg_write(UC_M68K_REG_A7, stack)
        cpu.mem_write(stack, stop.to_bytes(4, "big"))
        cpu.emu_start(pc, stop, count=3_000_000)
        if cpu.reg_read(UC_M68K_REG_PC) != stop:
            raise RuntimeError(f"Unfinished call at {pc:x} on {bank}/{slot}")

    cpu.mem_write(0xffff0800, bank.to_bytes(2, "big"))
    call(0x2360)
    call(0x2944)
    cpu.mem_write(0xffff2606, slot.to_bytes(2, "big"))
    for entry in (0x4882, 0x685e, 0x3fb2):
        call(entry)
    return bytes(cpu.mem_read(0xffff0000, 65536))


def open_air(grid):
    seen = bytearray(len(grid))
    todo = [grid.index(0x9a)]
    while todo:
        n = todo.pop()
        if seen[n] or grid[n] in (0x81, 0x84, 0xc4):
            continue
        assert 0 < n // WIDTH < DEPTH-1 and 0 < n % WIDTH < WIDTH-1
        seen[n] = 1
        todo.extend((n-1, n+1, n-WIDTH, n+WIDTH))
    assert all(seen[n] for n, t in enumerate(grid) if t == 0x9a)
    return bytes(seen)


def palette(rom, bank, slot):
    ptr = unpack_from(">I", rom, (0x10b8c, 0x22850c)[bank]+4*slot)[0]
    return ["".join(f"{round(255*((color >> shift) & 14)/14):02x}"
                    for shift in (0, 4, 8))
            for color in unpack_from(">23H", rom, ptr)]


def sprite_reader(rom):
    catalog = unpack_from(">288I", rom, 0x34adc)
    offsets = sorted(set(catalog))
    counts = {p: (q-p)//4 for p, q in zip(offsets, offsets[1:]+[0xc38cc])}
    assert set(counts.values()) == {16, 32}

    def frame(index, height):
        addr = catalog[index]
        cols = unpack_from(f">{counts[addr]}I", rom, addr)
        assert all(off+height <= len(rom) for off in cols)
        return [bytes(c for off in cols for c in (rom[off+y] >> 4, rom[off+y] & 15))
                for y in range(height)]

    def compose(parts):
        rows = [row for part in parts for row in frame(*part)]
        width = max(map(len, rows))
        pixels = b"".join(row.center(width, bytes(1)) for row in rows)
        assert len(pixels) == width*len(rows) and any(pixels)
        return [width, len(rows), b64(pixels)]
    return compose


def floor_data(rom, bank, slot, register):
    state = load_map(rom, bank, slot)
    grid = state[0x305a:0x305a+WIDTH*DEPTH]
    sky = open_air(grid) if slot == 6 else bytes(len(grid))
    objects, actors = [], []
    for n, kind in enumerate(grid):
        x, z = n % WIDTH + .5, n // WIDTH + .5
        if kind in PROPS:
            pic = register(PROPS[kind])
            objects.append([x, z, pic, 128-PROPS[kind][1] if kind in (0x89, 0x90) else 0])
        elif 37 <= kind <= 63:
            objects.append([x, z, register((26, 16)), 0])
        if kind == 0x91:
            objects.append([x, z, register((58, 100)), 0])

    def word(addr):
        return unpack_from(">H", state, addr)[0]

    for addr in range(0x4468, 0x4f7e, 0x56):
        kind = word(addr+2)
        if kind:
            x, z = word(addr+8)/256, DEPTH-word(addr+12)/256
            assert 0 <= x < WIDTH and 0 <= z < DEPTH
            actors.append([x, z, register(*ACTORS[kind]), 0])
    occupied = {int(z)*WIDTH+int(x) for x, z, _, _ in actors+objects}
    # Tours sample reachable clear tiles with a view along a cardinal axis.
    sx, sz, angle = {6: (3, 23, 0), 7: (16, 46, 90)}.get(slot, (6, 6, 90))
    start = sz*WIDTH+sx
    assert grid[start] in (0, 0x82) and start not in occupied, (bank, slot)
    steps = (-WIDTH, 1, WIDTH, -1)
    # Some floors have disconnected sections served by different lifts.
    entries = {start} | {i for i, t in enumerate(grid) if t == 0x0c}
    if bank == 1 and slot in (7, 8, 9):
        entries.update(i for i, t in enumerate(grid) if t == 0x8e)
    visited, queue = set(entries), deque(sorted(entries))
    while queue:
        p = queue.popleft()
        for d in steps:
            n = p+d
            if (0 <= n < len(grid) and abs(n%WIDTH-p%WIDTH) <= 1
                    and n not in visited and grid[n] != 0x81):
                visited.add(n)
                queue.append(n)
    # Enemies created by the spawn timer aren't part of the initial RAM list.
    # A separate, explicitly labelled tour stop illustrates a possible mission
    # robot at the exit of a real spawn corridor, without changing the saved initial actors.
    demo = []
    landmarks, views = [], []
    special = bank == 1 and slot in (7, 8, 9)
    if special:
        targets = {n+4*WIDTH for n, t in enumerate(grid) if t == 0x8e
                   and grid[n+3*WIDTH] == 0x84 and grid[n+4*WIDTH] == 0x43}
    else:
        targets = {int(z)*WIDTH+int(x) for x, z, _, _ in actors}
    for p in sorted(visited):
        if grid[p] not in (0, 0x82) or p in occupied:
            continue
        for direction, delta in enumerate(steps):
            side = steps[(direction+1) % 4]
            visible, score = None, 0
            for dist in range(1, 12):
                n = p+dist*delta
                if n not in visited or abs(n%WIDTH - p%WIDTH) > dist:
                    break
                if visible is None and n in targets and dist in (2, 3, 4):
                    visible = (n, dist)
                if visible is None and (grid[n] in DOORS or n in occupied):
                    visible = False
                score += 1 + (grid[n] in DOORS) + .5*(grid[n] == 0x82)
                for k in (n-side, n, n+side):
                    if k in occupied:
                        score += (5 if k != n else 1) * (1 if dist > 1 else -1)
            landmarks.append((score, p, 90*direction))
            if visible:
                target, distance = visible
                views.append((score-abs(distance-3)*20, p, 90*direction, target))
    points = [[sx+.5, sz+.5, angle]]
    if views:
        _, p, yaw, target = max(views)
        points.append([p%WIDTH+.5, p//WIDTH+.5, yaw])
        if special:
            demo.append([target%WIDTH+.5, target//WIDTH+.5, register((257, 98)), 0])
    assert not special or demo, slot
    for _, n, yaw in sorted(landmarks, reverse=True):
        x, z = n%WIDTH+.5, n//WIDTH+.5
        if all((px-x)**2+(pz-z)**2 >= 49 for px, pz, _ in points):
            points.append([x, z, yaw])
        if len(points) == 7:
            break
    return dict(name=SLOTS[slot], grid=b64(grid), sky=b64(sky) if any(sky) else "",
                palette=palette(rom, bank, slot), stops=points, props=objects, actors=actors, demo=demo)


def extract(rom):
    if sha256(rom).hexdigest() != SOURCE:
        raise ValueError(f"Expected a local 39t03 image with SHA-256 {SOURCE}")
    compose = sprite_reader(rom)
    ids, sprites = {}, []

    def register(*parts):
        if parts not in ids:
            ids[parts] = len(sprites)
            sprites.append(compose(parts))
        return ids[parts]

    levels = [floor_data(rom, b, s, register) for b in range(2) for s in range(16)]
    return dict(version=1, levels=levels, sprites=sprites)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.suffix != ".ccvr" or args.output.resolve() == args.rom.resolve():
        parser.error("Choose a separate private .ccvr output file")
    data = extract(args.rom.read_bytes())
    totals = Counter()
    for floor in data["levels"]:
        totals.update({k: len(floor[k]) for k in ("stops", "props", "actors")})
    payload = json.dumps(data, separators=(",", ":")).encode("ascii")
    args.output.write_bytes(payload)
    print(len(data["levels"]), "levels,", len(data["sprites"]), "images,", dict(totals))
    print("Scene pack SHA-256:", sha256(payload).hexdigest())


if __name__ == "__main__":
    main()
