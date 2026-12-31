"""Frame, audio and pixel regression suite for the two 40t03 images."""
from pathlib import Path
import argparse, itertools, json
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from build import l,w,word,sha,checksum
from assets import enc
from build_03 import FILES
from probe_03 import compile03,run
from verify import PLAY,MENU,PICK,GO_CARD,english,rows,video
import verify_02 as previous
from diagnostics_03 import diagnostics

def scenarios():
    qr='40;10 136;835;snap qr;video qr;1111;snap early;video early;'
    pw=MENU+2*'8 32;30;'+'9 1;90;snap pass;'+3*'7 32;24;'
    pw+='snap first;ram prev;8 128;20;snap second;8 128;25;snap third;8 1;50;snap confirm;'
    shop=GO_CARD+'8 64;20;8 1;200;snap shop;video shop;8 64;36;'
    specific=shop+''.join(f'set 4412 {i-1:x};6 1;38;ram t{i};snap t{i};video t{i};'
                         for i in (10,17,25,26,27,39,40,44))
    sweep=shop+''.join(f'6 1;38;ram t{i};video t{i};' for i in range(44))
    sweep+='8 8;330;snap play;ram play;set 2a2a 0;900;snap memorial;8 8;130;snap title;'
    def panel(addr):
        return (PLAY+f'set 200 0;set 26bc e0;set 26b8 {addr>>16:x};set 26ba {addr&65535:x};'
                '78;snap panel;ram panel;video panel;set 26ea ff;70;snap open;ram open;video open;')
    lift=panel(0x8c78)+('set 218e c;set 2190 e;set 2700 ff00;37;snap lower;ram lower;'
                         'set 218e a;set 2190 a;set 2700 ff00;30;snap zero;'
                         'set 218e 2;set 2190 2;set 2700 ff00;30;snap floor;')
    hold=PICK+'snap pick;8 32;35;snap create;'
    jobs=[(0,'qr',qr),(0,'qren',english(qr)),(1,'qr32',qr),(0,'pw',pw),(0,'prices',specific),
          (1,'xprices',specific),(0,'en',english(specific)),(0,'allitems',sweep),(0,'floors',lift),
          (0,'fen',english(lift)),(0,'title',hold+'210 65;120;snap screen;ram state;'),
          (0,'enitems',english(PLAY)+'set 2a2e 7f;set 21ba 0;set 138 ff00;15;snap n0;'
           'set 21ba 19;set 138 ff00;15;snap n25;')]
    for key in (1,2,8,256):jobs.append((1,'held'+str(key),hold+f'210 {key};120;snap screen;ram state;'))
    for name,addr in [('alarm',0x7b90),('lock',0x944c),('bomb',0x184ab0),('gate',0x7726),('scan',0x8732)]:
        jobs.append((0,name,panel(addr)))
    return jobs

def additional(out,workers=4):
    # Extra upper dots and breve explicitly exercised in a throwaway copy.
    a=bytearray((out/FILES[0][2]).read_bytes())
    p=l(a,0x244fc8)
    a[p:p+12]=enc(' Ё Й  ЁЙ  1 ')
    a[398:400]=word(checksum(a))
    test=out/'font-test.bin'
    test.write_bytes(a)
    jobs=scenarios()+[(None,'upper',GO_CARD+'8 64;20;8 1;200;snap shop;video shop;')]
    def task(job):
        i,key,script=job
        cart=out/FILES[i][2] if i is not None else test
        if not (out/key/'complete').is_file():
            d=run(out,cart,key,script)
            (d/'complete').write_text(sha(cart.read_bytes()))
    with ThreadPoolExecutor(workers) as pool:list(pool.map(task,jobs))

def check(out,old=None,even_offset=0):
    info=dict(stories={},effects={},accents={})
    for i,key,script in scenarios():
        d=out/key
        assert (d/'complete').read_text()==sha((out/FILES[i][2]).read_bytes())
        assert (d/'input.txt').read_text()==script.replace(';','\n')
    for i,(_,_,filename) in enumerate(FILES):
        a=(out/filename).read_bytes()
        assert checksum(a)==w(a,398)
        prefix='x_' if i else 'md_'
        for part in ('story','story_pal'):
            key=prefix+part
            story=rows(out/key)
            passes=[list(g) for k,g in itertools.groupby(story,key=lambda r:r['stage'] and r['intro']==65280) if k]
            assert len(passes)==2
            for seq in passes:
                assert not any(r['top'] for r in seq if r['story']<32)
                assert [r['top'] for r in seq[7:]]==[r['second'] for r in seq[:-7]]
                assert [r['top'] for r in seq[14:]]==[r['bright'] for r in seq[:-14]]
            info['stories'][key]=[len(seq) for seq in passes]
        folder=out/(prefix+'items')
        def strip(stem):return np.frombuffer(video(folder,stem),'<u2').reshape(224,320)[144:152]
        clear=strip('clear')
        assert np.array_equal(clear[:,120:256],strip('cleared')[:,120:256])
        for item in range(35):
            line=strip(f'n{item}')
            pos=np.where(line[:,100:]!=clear[:,100:])[1]+100
            assert min(pos)>=120 and max(pos)<256,(item,min(pos),max(pos))
            if item==0:assert min(pos)==144+even_offset and max(pos)==254+even_offset
            if item in (25,26,27):assert min(pos)==136+even_offset and max(pos)<232+even_offset
        for key,english_key,stem,expected in [('energy_orig','en_death_orig','killed',476),
                ('jail_orig','en_jail_orig','capture',0),('win_orig','en_win_orig','ending',559),
                ('win_mission','en_win_mission','ending',308)]:
            img=video(out/(prefix+key),stem)
            if old:
                assert video(out/(prefix+english_key),stem)==video(old/(prefix+english_key),stem)
                before=np.frombuffer(video(old/(prefix+key),stem),'<u2')
                after=np.frombuffer(img,'<u2')
                changes=before!=after
                assert int(changes.sum())==expected,(prefix,key,changes.sum())
                assert np.all(after[changes]==0xef7d)
                cells=changes.reshape(28,8,40,8).any(axis=(1,3))
                expected_cells=np.zeros_like(cells)
                for row,x,count in {'win_orig':[(19,14,12),(23,8,5),(23,14,3)],
                        'win_mission':[(20,14,11)],'energy_orig':[(23,4,11),(23,29,5)],
                        'jail_orig':[]}[key]:
                    expected_cells[row,x:x+count]=True
                assert np.array_equal(cells,expected_cells),key
                info['accents'][prefix+key]=int(changes.sum())
    assert video(out/'qr','qr')[32*640:]==video(out/'qren','qr')[32*640:]
    assert video(out/'qr','qr')==video(out/'qr32','qr')
    menu=(out/'both/menu.ram').read_bytes()
    assert [w(menu,0x840+2*j) for j in range(6)]==list(range(6))
    for k in ('title','held2','held1','held256','held8'):
        data=(out/k/'state.ram').read_bytes()
        assert w(data,0x802)==1 and w(data,0x2a38)==3,k
    image=(out/FILES[0][2]).read_bytes()
    seen=set()
    for folder in ('prices','xprices','allitems','upper'):
        for file in (out/folder).glob('*.rgb565'):
            if file.stem!='shop' and not file.stem.startswith('t'):continue
            label=0 if file.stem=='shop' else w(file.with_suffix('.ram').read_bytes(),0x4412)
            p=l(image,0x244fc8+label*12)
            text=enc(' Ё Й  ЁЙ  1 ') if folder=='upper' else image[p:p+12]
            seen.add(label)
            pix=np.frombuffer(file.read_bytes(),'<u2').reshape(224,320)[95:104,16:112]
            assert not np.any(pix[8])
            for j,c in enumerate(text):
                a=0x4784c+(c-128)*32
                raw=image[a:a+32] if c!=32 else bytes(32)
                values=np.array([v for b in raw for v in (b>>4,b&15)]).reshape(8,8)
                assert np.array_equal(pix[:8,j*8:j*8+8]==0xef7d,values==15),(file,label,j)
                if c==128+6:assert np.all(pix[:8,j*8:j*8+8][values==13]==0xad55)
    assert len(seen)==31 and {10,17,39,40}.issubset(seen)
    info['shop']=sorted(seen)
    for region in ('US','Europe'):
        t=rows(out/('pwm'+region))
        assert not any(r['peak'] for r in t[:180]+t[-460:-360])
        assert all(r['samples']==(735 if region=='US' else 882) for r in t[:180])
        peaks=[max(r['peak'] for r in part) for part in (t[-360:-180],t[-180:])]
        assert min(peaks)>1000 and max(peaks)<1.05*min(peaks),peaks
        info[region]=peaks
        t=rows(out/('all'+region))
        levels={}
        for i in reversed([*range(36,52),53,54,55,56]):
            n=245 if i==45 else 120
            a,t=t[-n:],t[:-n]
            assert all(r['view']==0x2106 for r in a)
            level=max(r['peak'] for r in a)
            assert i==56 or 1000<level<16384
            assert (max(r['peak'] for r in a[-15:])>100)==(i==55)
            levels[i]=level
        info['effects'][region]=levels
    (out/'extra.json').write_text(json.dumps(info,indent=2))
    print('PASS 8 complete story scrolls, 35 HUD and',len(seen),'shop labels, QR, cards, 19 SFX + stop per region')

if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions required')
    p=argparse.ArgumentParser()
    p.add_argument('out',type=Path)
    p.add_argument('--previous',type=Path)
    p.add_argument('--workers',type=int,default=5)
    p.add_argument('--check-only',action='store_true')
    args=p.parse_args()
    previous.v1.compile_probe=compile03
    previous.FILES=FILES
    if not args.check_only:
        previous.collect(args.out,args.workers)
        additional(args.out,args.workers)
        diagnostics(args.out)
        from diagnostics_03 import all_effects
        all_effects(args.out)
    previous.check(args.out)
    check(args.out,args.previous)
