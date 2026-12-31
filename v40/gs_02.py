"""Compare old/new scenes using only the supplied 40t01 Fusion GST files."""
import argparse, ctypes as c, hashlib, json, struct, sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from build import sha, w
from build_02 import FILES
from verify import PLAY,english,video
from probe import compile_probe,run

GST=('5c5ca22be7efb738b8a8b22535df7873c14e9d6b3b79a5a2c8e670e69585ed2e',
     'f110725d5275b5597677da8acc288299ceb461029036c45d20966f0daa17964f')

def state(folder,i):
    data=(folder/(Path(FILES[0][0]).stem+'.gs'+str(i))).read_bytes()
    assert len(data)==140408 and sha(data)==GST[i]
    return data[0x2478:0x12478],data[0x474:0x2474]

def scene(workspace,out,gs1):
    if not (out/'Trace.exe').is_file():compile_probe(out)
    # Enter the map normally. Preserve live stack, interrupts, sound driver,
    # VDP and 32X state. Replay just the saved world, actors and camera.
    areas=[(0x305a,0x3ffa),(0x4412,0x4f7e),(0x1ba0,0x1c20),(0x260c,0x260e),(0x2622,0x2628)]
    cmds=''.join('set %x %x;'%(j,w(gs1,j)) for a,z in areas for j in range(a,z,2))
    script=english(PLAY)+cmds+'set 23b0 ffff;ram init;'+''.join(
        '4;snap a%d;ram a%d;video a%d;'%(i,i,i) for i in range(13))
    def task(pair):
        p,patch=pair
        nm=('x' if p else 'md')+('new' if patch else 'old')
        cart=(out/FILES[p][2]) if patch else (workspace/FILES[p][0])
        digest=sha(cart.read_bytes())
        if not patch:assert digest==FILES[p][1]
        d=out/nm
        if not (d/'complete').is_file():
            run(out,cart,nm,script)
            (d/'complete').write_text(digest)
        assert (d/'complete').read_text()==digest
        assert (d/'input.txt').read_text()==script.replace(';','\n')
        ram=(d/'init.ram').read_bytes()
        assert all(ram[a:b]==gs1[a:b] for a,b in areas)
        cells=[(d/('a%d.ram'%i)).read_bytes()[0x3230] for i in range(13)]
        assert cells[:1]==[0x86 if patch else 0x87]
        assert cells[-7:]==[0x84 if patch else 0x87]*7
        return nm,cells
    with ThreadPoolExecutor(4) as pool:
        report=dict(pool.map(task,[(p,t) for p in (0,1) for t in (0,1)]))
    for k in ('md','x'):
        a,b=[video(out/(k+rev),'a4') for rev in ('old','new')]
        def diff(x0,x1,y0,y1):
            return sum(a[i:i+2]!=b[i:i+2] for y in range(y0,y1) for x in range(x0,x1)
                       for i in [2*(320*y+x)])
        report[k]=dict(head=diff(186,205,54,63),door=diff(141,154,53,73))
        assert report[k]==dict(head=10,door=143),(k,report[k])
        assert diff(0,320,0,224)==153
    print('GS1',report['md'],report['x'])
    (out/'scene.json').write_text(json.dumps(report,indent=2))

def doors(workspace,out,save):
    # Exercise near, far and off-screen cases around both orientations.
    sys.path.insert(0,str(workspace/'private/pan39'))
    import engine as gx
    g=gx.Lab((out/FILES[0][2]).read_bytes())
    totals={'checked':0,'steps':0}
    try:
        for cell in (0x87,0x86,0x85,0x84,0xc7,0xc6,0xc5,0xc4,8,0x48):
            m=bytearray(save)
            m[0x3230]=cell
            for z0 in (17,20,23,24,27,28,29,30,31,32,33,36,39,41):
                for yaw in (0,6,24,48,96,460,980,1022):
                    d=gx.pose(m,z=(z0<<8)+128,y=yaw,styles=None)
                    _,b=g.test(d)
                    step=cell-b[0x3230]
                    closing=(cell&0xbf) in (0x85,0x86,0x87)
                    assert step in ((0,1) if closing else (0,)),(cell,z0,yaw,step)
                    totals['checked']+=1
                    totals['steps']+=step
    finally:
        g.stop()
    assert totals==dict(checked=1120,steps=516)
    (out/'doors.json').write_text(json.dumps(totals,indent=2))
    print('GS1',totals)

def sound(workspace,out,save):
    # Local, instrumented Genesis Plus GX lab. Only register diagnostics and
    # hashes of the output stream are retained. The GST is never executed.
    sys.path.insert(0,str(workspace/'private/pan39'))
    import engine as gx
    from build import checksum,word
    assert sha((gx.ROOT/'gx/gx_profile.dll').read_bytes())=='49bb453f9ddbf9cb62cee4fb81f8bebd21b49bf73d9c19cdcdd5be81abb144d7'
    old=(workspace/FILES[0][0]).read_bytes()
    assert sha(old)==FILES[0][1]
    new=(out/FILES[0][2]).read_bytes()
    ram,zram=save
    control=bytearray(new)
    for a,b in [(0x1537a,0x15388),(0x1f8000,0x1f9400)]:control[a:b]=old[a:b]
    control[398:400]=word(checksum(control))
    def one(cart,kind):
        g=gx.Lab(cart,replay=False)
        core=g.core
        digest=hashlib.sha256()
        def mix(buf,n):
            digest.update(c.string_at(buf,n*4))
            return n
        cb=c.CFUNCTYPE(gx.L,gx.V,gx.L)(mix)
        core.retro_set_audio_sample_batch(cb)
        buf=c.create_string_buffer(8192)
        def fm():
            assert core.YM2612SaveContext(buf)>=2400
            return buf.raw
        def levels(b):
            # Attenuation of the three carriers in algorithm 6.
            assert b[2320]==6
            return [struct.unpack_from('<I',b,o+60)[0] for o in (2080,2160,2240)]
        z=c.addressof(gx.I.in_dll(core,'zram'))
        g.frames(40)
        g.frames(10,3)
        g.frames(810)
        g.press(3,125)
        g.press(0,100)
        g.press(0,300)
        g.frames(1490)
        size=core.retro_serialize_size()
        snap=c.create_string_buffer(size)
        for f in [core.retro_serialize,core.retro_unserialize]:
            f.argtypes=[gx.V,gx.L]
            f.restype=gx.B
        assert core.retro_serialize(snap,size)
        g.frames(610)
        result=dict(sha256=sha(cart),no_fx=digest.hexdigest(),injections=[])
        if kind!='control':
            for delay in (0,8,16):
                assert core.retro_unserialize(snap,size)
                g.frames(delay)
                g.wr(0x7d46,39+1)
                g.frames(1927-1490-delay)
                a=g.machine()
                assert a[0x7d2c:0x7d9c]==ram[0x7d2c:0x7d9c]
                if kind=='old':assert c.string_at(z+0xe00,0x6e)==zram[0xe00:0xe6e]
                first=levels(fm())
                g.frames(180)
                last=levels(fm())
                assert all((min(lv)<256)==(kind=='old') for lv in [first,last])
                assert not g.rd(0x7d40)
                result['injections'].append([delay,first,last])
        if kind=='fixed':
            # Real commands, no simulated bus. Confirm key-off after a one-shot,
            # then that a fresh song can play on the same channel.
            assert core.retro_unserialize(snap,size)
            g.wr(0x7d46,40)
            g.frames(30)
            assert g.rd(0x7d40)
            for _ in range(120):
                if not g.rd(0x7d40):break
                g.frames(1)
            assert g.rd(0x7d40)==0
            g.frames(3)
            assert all(fm()[j+74]==0 for j in range(2000,2320,80))
            g.wr(0x7d2c,2)  # encoded as song + 1, song 0 is silence
            for t in range(1800):
                g.frames(1)
                row=fm()
                if (row[2314] and struct.unpack_from('<I',row,2396)[0]&2047 and
                        struct.unpack_from('<I',row,2300)[0]<300):break
            else:raise AssertionError('Channel 6 did not resume')
            result['resume_ticks']=t+1
            result['effects']={}
            for effect in range(36,54):
                assert core.retro_unserialize(snap,size)
                g.wr(0x7d46,effect+1)
                started=False
                for frame in range(480):
                    g.frames(1)
                    if g.rd(0x7d40):started=True
                    elif started:break
                else:raise AssertionError(('effect',effect))
                g.frames(1)
                row=fm()
                assert all(row[j+74]==0 for j in range(2000,2320,80))
                assert c.string_at(z+0xe4a,5)==bytes.fromhex('00000040ff')
                result['effects'][effect]=frame+1
        g.stop()
        print(kind,result,flush=True)
        return result
    report={k:one(b,k) for k,b in [('old',old),('control',bytes(control)),('fixed',new)]}
    assert report['control']['no_fx']==report['fixed']['no_fx']
    assert report['fixed']['no_fx']!=hashlib.sha256().hexdigest()
    (out/'sound.json').write_text(json.dumps(report,indent=2))

if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions must be enabled')
    p=argparse.ArgumentParser()
    p.add_argument('workspace',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('saves',type=Path)
    p.add_argument('--gx',action='store_true',help='Also run the local instrumented GX lab')
    args=p.parse_args()
    scene(args.workspace,args.out,state(args.saves,1)[0])
    if args.gx:
        sound(args.workspace,args.out,state(args.saves,0))
        doors(args.workspace,args.out,state(args.saves,1)[0])
