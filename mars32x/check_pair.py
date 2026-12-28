"""Regression test. Run with the two output cartridges and PicoDrive libretro on Linux."""
from pathlib import Path
from hashlib import sha256
import ctypes as c
import json
import struct
import subprocess
import sys
import tempfile

import build_pair as build

if not __debug__:
    raise SystemExit('Run tests with assertions enabled')


def run_pair(md, mars, pico):
    assert md.suffix == '.bin' and mars.suffix == '.32x'
    assert sha256(md.read_bytes()).hexdigest() == build.MD_SHA
    cart = mars.read_bytes()
    assert len(cart) == 4194304 and build.checksum(cart) == int.from_bytes(cart[398:400], 'big')
    print('PicoDrive', sha256(pico.read_bytes()).hexdigest(), flush=True)
    with tempfile.TemporaryDirectory() as work:
        for region in ('US', 'Europe'):
            for campaign in (0, 1):
                def run(path, case):
                    subprocess.run([sys.executable, Path(__file__).resolve(), path.resolve(),
                                    pico.resolve(), region, str(campaign), case],
                                   cwd=work, check=True)

                def results(path):
                    return json.loads((Path(work)/(path.suffix+'.json')).read_text())

                for case in ('game', 'lift', 'continue'):
                    for path in (md, mars):
                        run(path, case)
                a, b = results(md), results(mars)
                print(region, 'Mission' if campaign else 'Original', a, b, flush=True)
                assert a['menu'] == b['menu']
                assert a['scene'] == b['scene']
                for frame in ('menu','scene'):
                    raw = Path(work)
                    assert (raw/('.bin.'+frame)).read_bytes() == (raw/('.32x.'+frame)).read_bytes()
                assert a['renders']-2 <= b['renders'] <= a['renders']+10
            for path in (md, mars):
                run(path, 'options')
            assert (Path(work)/'.bin.opts').read_bytes() == (Path(work)/'.32x.opts').read_bytes()
    print('PASS')


def emulate(rom, core_path, region, camp, case):
    # Separate processes give each cold start its own libretro state and SRAM.
    is_mars = rom.suffix == '.32x'
    tag = rom.suffix
    core = c.CDLL(str(core_path))
    V, I, B, L, H, P = c.c_void_p, c.c_uint, c.c_bool, c.c_size_t, c.c_int16, c.c_char_p
    pad, pixels = (), b''
    opts = {b'picodrive_input1': b'6 button pad', b'picodrive_region': region.encode()}
    log = c.CFUNCTYPE(None, I, P)(lambda level, msg: None)

    class Game(c.Structure):
        _fields_ = [('path', P), ('data', P), ('size', L), ('meta', P)]

    def env(k, p):
        if k == 16:
            v = c.cast(p, c.POINTER(P))
            i = 0
            while v[i]:
                opts.setdefault(v[i], v[i+1].split(b'; ')[-1].split(b'|')[0])
                i += 2
        elif k == 15:
            v = c.cast(p, c.POINTER(P))
            v[1] = opts.get(v[0])
            return v[0] in opts
        elif k == 27:
            c.cast(p, c.POINTER(V))[0] = c.cast(log, V)
        elif k in (3, 17):
            B.from_address(p).value = False
        elif k == 10:
            return I.from_address(p).value == 2  # RGB565
        elif k in (9, 30, 31):
            c.cast(p, c.POINTER(P))[0] = b'.'
        else:
            return False
        return True

    def video(ptr, w, h, stride):
        nonlocal pixels
        if ptr and w == 320 and h >= 224:
            top = ptr + ((h-224)//2)*stride
            data = c.string_at(top, stride*224)
            pixels = data if stride == 640 else b''.join(data[y:y+640] for y in range(0,len(data),stride))

    refs = []
    for name, types, fn in [
            ('environment', (B,I,V), env),
            ('input_poll', (None,), lambda: None),
            ('input_state', (H,I,I,I,I), lambda port,d,j,k: int(port == 0 and k in pad)),
            ('video_refresh', (None,V,I,I,L), video),
            ('audio_sample_batch', (L,V,L), lambda buf,n: n),
            ('audio_sample', (None,H,H), lambda a,b: None)]:
        callback = c.CFUNCTYPE(*types)(fn)
        refs.append(callback)
        getattr(core, 'retro_set_'+name)(callback)
    for name in ('init', 'run', 'unload_game', 'deinit', 'reset', 'set_controller_port_device'):
        getattr(core, 'retro_'+name).restype = None
    core.retro_init()
    core.retro_load_game.restype = B
    core.retro_serialize_size.restype = L
    core.retro_serialize.restype = B
    core.retro_serialize.argtypes = [V,L]
    game = Game(bytes(rom), None, 0, None)
    assert core.retro_load_game(c.byref(game))
    core.retro_set_controller_port_device(0, 513)
    core.retro_get_memory_data.restype = V
    core.retro_get_memory_size.restype = L
    base = core.retro_get_memory_data(2)
    sram = core.retro_get_memory_data(0)
    size = core.retro_get_memory_size(0)
    assert base and sys.byteorder == 'little' and core.retro_get_memory_size(2) == 65536
    assert sram and size == 16384
    if case == 'continue':
        ram = Path(('.bin' if is_mars else '.32x')+'.srm').read_bytes()
        assert len(ram) == size
        c.memmove(sram, ram, size)

    def word(a):
        return c.c_uint16.from_address(base+a).value

    def wr(a, v, n=2):
        for i, x in enumerate(v.to_bytes(n,'big')):
            c.c_ubyte.from_address(base+((a+i)^1)).value = x

    def view():
        return (word(0x26b8)<<16) | word(0x26ba)

    def frames(n, *keys):
        nonlocal pad
        pad = keys
        for _ in range(n):
            core.retro_run()

    def press(key, wait=25):
        frames(9, key)
        frames(wait)

    def mars_regs():
        # Read the PicoDrive 32X register chunk, not incidental strings in cart data.
        n = core.retro_serialize_size()
        state = c.create_string_buffer(n)
        assert core.retro_serialize(state, n)
        assert state[:8] == b'PicoSEXT'
        pos = 12
        while pos+5 <= n:
            chunk, length = struct.unpack_from('<BI', state, pos)
            pos += 5
            if chunk == 32:
                words = struct.unpack_from('<8H', state, pos+32)
                assert words[:2] == (0x4d33,0x3258)
                assert words[2] in (0x5333,0,1,2,3,4,5), words
                mars_regs.jobs = words[3]
                assert words[7] == rate
                return (*words[4:7], state[pos+64][0] & 3)
            assert chunk and pos+length <= n
            pos += length
        raise AssertionError('No MARS state')

    def switch_hud(on):
        for key in (2,0,4,0,3):
            press(key, 135 if key == 3 else 45)
        assert view() == 0x2106 and bool(word(0xf18)>>8) == on

    def digest():
        assert len(pixels) == 320*224*2 and len(set(pixels)) > 8
        return sha256(pixels).hexdigest()[:16]

    def exercise():
        menu = digest()
        Path(tag+'.menu').write_bytes(pixels)
        if case == 'options':
            for _ in range(3):
                press(5)
            press(0,105)
            assert word(0xf12) == 24*256
            for _ in range(7):
                press(5)
            press(6)
            press(3,140)
            saved = c.string_at(sram, size)
            assert saved[8153:8159:2] == bytes((0x53,20,235))
            Path(tag+'.opts').write_bytes(saved)
            return
        if case == 'continue':
            press(5)
            press(5)
            press(0,425)
            assert (word(0x800), word(0x2606), view()) == (camp,2,0x2106)
            assert word(0xf04) > 5
            return
        if camp:
            press(5)
        press(0,105)
        press(0,200)
        assert view() == 0x2106 and word(0x800) == camp and word(0x2606) == 0
        if case == 'lift':
            # Staged panel, access and cursor from renderlab/gx_31.py.
            wr(0x200,0)
            wr(0x26bc,224)
            wr(0x26b8,0x8c78,4)
            frames(78)
            wr(0x26eb,255,1)
            frames(70)
            assert view() == 0x8d42
            wr(0x202a,0x5876,4)
            frames(20)
            press(0,35)
            assert word(0x7dca) == 0xb1 and word(0x218e) == 4
            frames(400)
            assert view() == 0x2106 and word(0x2606) == 2
            saved = c.string_at(sram, size)
            assert saved[8192*camp+1:8192*camp+9:2] == b'CC17'
            Path(tag+'.srm').write_bytes(saved)
            return

        frames(130)
        scene = digest()
        Path(tag+'.scene').write_bytes(pixels)
        if is_mars:
            assert mars_regs()[2:] == (0,0)
        start = word(0xf04)
        before = mars_regs.jobs if is_mars else 0
        frames(600)
        renders = (word(0xf04)-start) & 65535
        assert 20 < renders < 400
        if is_mars:
            mars_regs()
            jobs = (mars_regs.jobs-before)&65535
            assert abs(jobs-renders) <= 1, (jobs, renders)
            print(region, camp, 'renders', renders, 'accepted', jobs, flush=True)
        x, angle = word(0x441a), word(0x443a)
        frames(110,4)
        assert word(0x441a) != x
        frames(47,6)
        assert word(0x443a) != angle
        pos = (word(0x441a), word(0x441e))
        frames(100,5)
        assert (word(0x441a), word(0x441e)) != pos
        frames(140)
        switch_hud(True)
        if is_mars:
            results = []
            for _ in range(2*rate+2):
                frames(1)
                posted, tick, fps, mode = mars_regs()
                assert mode == 1 and (word(0xf04)-posted) & 65535 <= 1
                if results:
                    assert (tick-results[-1][1]) & 65535 == 1
                results.append((word(0xf04),tick,fps))
                if len(results) > rate:
                    delta = (word(0xf04)-results[-1-rate][0]) & 65535
                    assert 0 < fps <= rate and abs(fps-delta) <= 1, (fps,delta)
            assert len(set(pixels[17*640+128:17*640+256])) >= 5
        switch_hud(False)
        if is_mars:
            assert mars_regs()[2:] == (0,0)
        core.retro_reset()
        frames(910)
        press(3,120)
        if is_mars:
            assert mars_regs()[2:] == (0,0)
        assert digest() == menu
        Path(tag+'.json').write_text(json.dumps(dict(menu=menu, scene=scene, renders=renders)))

    rate = 60 if region == 'US' else 50
    frames(900)
    assert core.retro_get_region() == int(rate == 50)
    press(3,120)
    if is_mars:
        assert mars_regs()[2:] == (0,0)
    if callable(case):
        case(frames, wr, word, base, mars_regs)
    else:
        exercise()
    if is_mars:
        # Capture state before unloading while the 32X mapping is live.
        # This also releases PicoDrive's temporary CPU idle-loop patches.
        assert mars_regs()[2:] == (0,0)
    core.retro_unload_game()
    core.retro_deinit()


if __name__ == '__main__':
    if len(sys.argv) == 4:
        run_pair(*map(Path, sys.argv[1:]))
    elif len(sys.argv) == 6:
        emulate(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], int(sys.argv[4]), sys.argv[5])
    else:
        raise SystemExit('check_pair.py MD.bin MARS.32x picodrive_libretro.so')
