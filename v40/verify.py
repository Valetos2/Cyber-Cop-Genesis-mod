"""Frame-driven smoke and regression tests, with local 39t06 and 40t01 inputs."""
import csv, json, itertools, argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from probe import BASIS, compile_probe, run
from build import sha,checksum,w

RU='40;snap select;video select;10 136;125;snap memorial;video memorial;'
MENU=RU+'685;9 8;125;snap menu;'
PICK=MENU+'9 1;100;'
PLAY=PICK+'9 1;300;snap play;'
MISSION=MENU+'8 32;30;9 1;100;9 1;300;snap play;'
GO_CARD=PICK+'8 32;35;8 1;140;'
BREAK=';230;snap killed;video killed;550;snap again;video again;'
CELL='set 2f50 0b07;set 2f92 8;240;snap capture;video capture;560;snap cell;set 2fa2 10'+BREAK
ESCAPE='set 2f50 1e07;set 441a 700;set 441e 2420;set 441c 0;set 3470 1b1b;set 34c0 1b1b;10 16;240;snap ending;video ending;1130;snap credits;650;snap credits2;'
SCAN='set 2f76 ff1c;set 2f5a ff1b;set 202a 0;set 202c 56a8;set 270a 0;set 270e 0;set 26e2 0;set 2714 0;set 2740 27;set 21ba 1c;set 10 2;set 12 0;set 26ba 72ac;70;ram open;snap open;12 1;90;snap scan;ram scan;80;snap extra;video scan'
KEYS=[(2,64),(1,16),(256,32),(8,128)]
SLEEP=('set 26ba 6fb2;40;snap sleep;ram sleep;10 1;40;snap opts;ram opts;'
       +';'.join('7 32;13;snap o%d;ram r%d'%(i,i) for i in range(1,16))
       +';10 8;70;snap wake')
IDLE=RU+'3050;snap mid;2350;snap last;1200;snap tail;500;snap menu;2950;snap after'
def english(script):
    return script.replace('10 136;','10 8;')

def cases():
    scripts={}
    def add(name,s,region='US'):
        assert name not in scripts
        scripts[name]=(s,region)
    for region,t in [('US',''),('Europe','_pal')]:
        add('story'+t,IDLE,region)
        add('cold'+t,'40;snap select;video select;245;snap memorial;video memorial',region)
        add('spring'+t,'40;snap select;video select;245 128;snap stay;video stay;120;snap return;video return;130;snap memorial',region)
        add('keys'+t,';reset;'.join('45;110 '+str(key+direction)+';20' for direction in (0,128) for key,pad in KEYS),region)
        add('reset'+t,PLAY+'reset;60;snap again;video again;24 128;snap rus;reset;80 136;snap held;10 128;20 136;125;snap mem',region)
    add('en_idle',english(IDLE))
    add('reset_mid',RU+'3550;snap mid;reset;60;snap again;video again;10 8;810;9 8;125;snap english')
    add('pause',PLAY+SLEEP)
    psi='set 890 0100;35;snap psi;video psi;set 892 0102;set 894 0202;35;snap lower;video lower;set 890 0;35;snap exit;video exit'
    add('eyes',PLAY+psi)
    add('en_eyes',english(PLAY)+psi)
    add('options',MENU+'8 32;30;8 32;30;8 32;30;8 1;90;snap opts;ram opts;8 1;35;snap off;8 1;40;snap on;8 32;40;8 32;40;8 32;40;8 128;40;snap dith')
    add('password',MENU+'8 32;30;8 32;30;8 1;80;snap password')
    add('cards',GO_CARD+';'.join('snap agent%d;ram agent%d;8 1;145'%(i,i) for i in range(6)))
    add('shop',GO_CARD+'8 64;20;8 1;200;snap shop;8 32;36;snap buy;8 1;50;snap selection')
    add('items',PLAY+'snap clear;video clear;set 2a2e 7f;set 272c 3;set 272e 3;'+
        ';'.join('set 21ba %x;set 0138 ff00;15;video n%d;snap n%d'%(i,i,i) for i in range(35))+';130;video cleared')
    for scenario,prefix in [('orig',PLAY),('mission',MISSION)]:
        add('scan_'+scenario,prefix+SCAN)
        for label,addr in [('energy','2a2a 0'),('head','2f92 8'),('body','2fa2 10')]:
            add(label+'_'+scenario,prefix+'set '+addr+BREAK)
        add('jail_'+scenario,prefix+CELL)
        end=ESCAPE+('1990;' if scenario=='orig' else '30 1;160;')+'snap again;video again'
        add('win_'+scenario,prefix+end)
        for key,tail in [('death','set 2a2a 0'+BREAK),('win',ESCAPE+'30 1;160;snap again;video again')]:
            add('en_'+key+'_'+scenario,english(prefix)+tail)
        add('en_jail_'+scenario,english(prefix)+CELL)
    for english_first in (True,False):
        first,second=(english(PLAY),PLAY) if english_first else (PLAY,english(PLAY))
        add('switch_'+('en' if english_first else 'ru'),first+'set 2a2a 0'+BREAK+
            second[second.index('10 '):].replace('snap play','snap play2')+'set 2fa2 10'+BREAK.replace('killed','second').replace('again','back'))
    for k,(s,_) in list(scripts.items()):
        if k.startswith(('head_','body_','energy_','jail_','win_')):
            add('pal_'+k,s,'Europe')
    return scripts

def rows(d):
    with (d/'frames.csv').open() as f:
        return [{k:(v if k=='rgb' else int(v)) for k,v in row.items()} for row in csv.DictReader(f)]

def collect(workspace,out,runs,workers):
    out.mkdir(exist_ok=True,parents=True)
    compile_probe(out)
    def one(spec):
        platform,key,script,region=spec
        file=out/BASIS[platform][2]
        name=('x_' if platform else 'md_')+key
        if not (out/name/'complete').is_file():
            d=run(out,file,name,script,region)
            (d/'complete').write_text(sha(file.read_bytes()),encoding='ascii')
        print(name,flush=True)
    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(one,[(p,k,s,r) for k,(s,r) in runs.items() for p in (0,1)]))

def reference(workspace,out,workers):
    # Fixed screens in the English path should be pixel-identical to 39t06.
    def one(spec):
        platform,mission,kind=spec
        file=workspace/BASIS[platform][0]
        assert sha(file.read_bytes())==BASIS[platform][1]
        name=('x_' if platform else 'md_')+'ref_'+kind+('_mission' if mission else '_orig')
        prefix='125;video memorial;775;9 8;125;video menu;'+('8 32;30;' if mission else '')+'9 1;100;9 1;300;'
        script=prefix+{'death':'set 2a2a 0;230;video killed','win':ESCAPE.split(';1130')[0],
            'capture':'set 2f50 0b07;set 2f92 8;240;video capture'}[kind]
        if not (out/name/'complete').is_file():
            d=run(out,file,name,script)
            (d/'complete').write_text(sha(file.read_bytes()),encoding='ascii')
    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(one,[(p,m,k) for k in ('death','win','capture') for m in (0,1) for p in (0,1)]))

def video(d,key):
    b=(d/(key+'.rgb565')).read_bytes()
    assert len(b)==320*224*2,(d,key)
    return b

def check(workspace,out,runs):
    from struct import iter_unpack
    summary={'cases':{},'platforms':{},'frames':0,'selector_frames':0,'entries':0}
    zero=sha(bytes(320*224*2)).upper()
    target={v:video(out/'md_spring',n) for v,n in [(0,'select'),(8,'stay')]}
    hashes={k:sha(v).upper() for k,v in target.items()}
    fades={}
    for v,n in ((0,'md_cold'),(8,'md_story')):
        fades[v]=[r['rgb'] for r in rows(out/n) if r['active']==2][:8][1:]
        assert len(set(fades[v]))==7
    summary['rgb565']=hashes
    # The complete visible frame is compared, not just the two words.
    pixels=lambda b:{(i%320,i//320):x for i,(x,) in enumerate(iter_unpack('<H',b)) if x}
    memorial=video(out/'md_ref_death_orig','memorial')
    white={c for (x,y),c in pixels(memorial).items() if x<176}
    assert len(white)==1
    labels=[]
    for k,b in target.items():
        nonzero=pixels(b)
        words={p for p,c in nonzero.items() if c in white}
        cursor=set(nonzero)-words
        assert len(words)==164 and len(cursor)==18
        assert all(96<=y<=102 and (112<=x<136 or 176<=x<200) for x,y in words)
        assert all(136+k*8<=x<144+k*8 and 96<=y<=102 for x,y in cursor)
        assert len({nonzero[p] for p in cursor})==1 and max(nonzero[p] for p in cursor)<min(white)
        labels.append(words)
    assert labels[0]==labels[1]
    art=(workspace/'private/hud2003/HUD_RU_32.4bpp').read_bytes()[-192:]
    indices=[art[x//8*32+y*4+x%8//2]>>(0 if x%2 else 4)&15 for y in range(8) for x in range(48)]
    for prefix,(inp,basehash,file) in zip(('md_','x_'),BASIS):
        rom=(out/file).read_bytes()
        source=(workspace/inp).read_bytes()
        assert sha(source)==basehash and len(rom)==0x400000 and checksum(rom)==w(rom,398)
        assert source[0x200000:0x220000]==rom[0x200000:0x220000]
        assert source[0x3f0200:]==rom[0x3f0200:]
        assert rom[0x103f3:0x103f3+45*12]==source[0x103f3:0x103f3+45*12]
        summary['platforms'][file]=dict(sha256=sha(rom),checksum='%04X'%checksum(rom))
        for key,(script,region) in runs.items():
            name=prefix+key
            d=out/name
            assert (d/'complete').read_text()==sha(rom),name
            assert (d/'input.txt').read_text()==script.replace(';','\n'),name
            data=rows(d)
            secs=180 if region=='US' else 150
            states=[(k,list(v)) for k,v in itertools.groupby(data,key=lambda a:a['active'])]
            entries=[g for k,g in states if k==1]
            accepts=[g for k,g in states if k==2]
            detail=summary['cases'][name]=dict(frames=len(data),entries=[g[0]['frame'] for g in entries])
            summary['frames']+=len(data)
            summary['entries']+=len(entries)
            assert entries,name
            for g in entries:
                assert g[0]['lang']==0 and g[0]['timer']==secs and g[0]['rgb'] in (zero,hashes[0]),name
                for a,b in zip(g,g[1:]):
                    assert b['rgb']==hashes[a['lang']],(name,b)
                    assert b['timer']==(secs if b['lang'] or a['lang'] else a['timer']-1),(name,b)
                summary['selector_frames']+=len(g)
            for g in accepts:
                choice=g[0]['lang']
                assert len(g)==8 and [r['rgb'] for r in g[1:]]==fades[choice],(name,g)
                assert all(r['lang']==choice for r in g)
            for stem in ('select','again','back','return'):
                if (d/(stem+'.rgb565')).exists():
                    if stem=='again' and key=='pal_win_orig':
                        # Full PAL credits plus 1990 frames includes all 150
                        # selector frames and the next memorial's fade-in.
                        assert len(entries[-1])==secs and accepts[-1][0]['timer']==0
                        assert video(d,stem)==memorial
                    else:assert video(d,stem)==target[0],(name,stem)
            if 'memorial' in script and 'cold' not in key and (d/'memorial.rgb565').exists():
                assert video(d,'memorial')==memorial,name
            if key.startswith(('cold','spring')):
                assert len(accepts)==1 and accepts[0][0]['timer']==0
                assert len(entries[0])>=secs and all(r['lang']==0 for r in entries[0][-secs:])
                if key.startswith('spring'):
                    assert len([r for r in entries[0] if r['lang']])==245
                    assert video(d,'stay')==target[8] and accepts[0][0]['frame']==286+secs
                else: assert len(entries[0])==secs
            if key.startswith('keys'):
                assert [(g[0]['lang'],g[0]['held']) for g in accepts]==[(v,p) for v in (0,8) for _,p in KEYS]
                for i in range(8):
                    assert data[i*175+154]['intro']==0 and data[i*175+173]['intro']==0xff00
            if key.startswith('reset'):
                assert len(entries)==(2 if key=='reset_mid' else 3),name
                if key=='reset_mid':
                    assert any(r['story']>10 for r in data) and data[-1]['lang']==0 and data[-1]['intro']==255
                else:
                    assert entries[-1][-1]['lang']==8 and len(entries[-1])>55
                    assert len(accepts)==2 and accepts[-1][0]['frame']==1587,name
            if key.startswith('story') or key=='en_idle':
                assert len(entries)==2 and len(entries[1])==secs,name
                story=[r for r in data if r['stage'] and r['intro']==0xff00]
                assert abs(len(story)-91*56)<=1,(name,len(story))
                menu=next(r['frame'] for r in data if r['stage'] and r['intro']==255)
                assert story[-1]['frame']<menu<entries[1][0]['frame']
                assert (d/'main.png').exists()
                detail.update(first=story[0]['frame'],last=story[-1]['frame'],menu=menu)
                if key!='en_idle':
                    assert [i for i,g in itertools.groupby(r['story'] for r in story) if i]==list(range(1,92))
                    last_text=next(r['frame'] for r in story if r['story']==57)
                    assert story[-1]['frame']-last_text>=34*56
                    assert all((d/('row%d.png'%i)).is_file() for i in (58,82,91))
                    detail.update(last_text=last_text)
                else:assert not any(r['story'] for r in story)
            if key.endswith(('_orig','_mission')):
                camp=int(key.endswith('_mission'))
                assert data[1400]['camp']==camp and data[1400]['view']==0x2106,name
                if key.startswith('scan'):
                    assert data[-1]['view']==0x87c8
                    ram=(d/'scan.ram').read_bytes()
                    assert int.from_bytes(ram[0x2178:0x217c],'big')==(0x2483dc if camp else 0x792f4)
                    assert w(ram,0x217e)==20
                    assert video(d,'scan')==video(out/'md_scan_orig','scan')
                else:
                    assert len(entries)==2 and data[-1]['lang']==0,name
                    assert data[-1]['active']==(0 if key=='pal_win_orig' else 1),name
                    for stem,refkey in [('killed','death'),('capture','capture'),('ending','win')]:
                        if not (d/(stem+'.rgb565')).exists():continue
                        ref=out/(prefix+'ref_'+refkey+('_mission' if camp else '_orig'))
                        assert (ref/'complete').read_text()==basehash
                        same=video(d,stem)==video(ref,stem)
                        assert same==key.startswith('en_'),(name,stem)
                        if not same:
                            sample={'killed':'energy_orig','capture':'jail_orig','ending':key.removeprefix('pal_')}[stem]
                            assert video(d,stem)==video(out/('md_'+sample),stem)
            if key.startswith('switch'):
                assert len(entries)==3 and data[-1]['active']==1,name
                en=video(out/(prefix+'ref_death_orig'),'killed')
                ru=video(out/(prefix+'energy_orig'),'killed')
                assert [video(d,s) for s in ('killed','second')]==([en,ru] if key=='switch_en' else [ru,en])
            if key=='cards':
                assert sorted(w(p.read_bytes(),0x2a38) for p in d.glob('agent*.ram'))==list(range(6))
            if key=='pause':
                assert any(a['view']==0x7070 for a in data) and data[-1]['view']==0x2106
            if key.endswith('eyes'):
                def read_label(stem):
                    b=video(d,stem)
                    return b''.join(b[i*640+528:i*640+624] for i in range(136,144))
                label=read_label('psi')
                assert label==read_label('lower') and label!=read_label('exit')
                palette={}
                for c,(v,) in zip(indices,iter_unpack('<H',label)):
                    palette.setdefault(c,set()).add(v)
                match=all(len(s)==1 for s in palette.values()) and len(set.union(*palette.values()))==len(palette)
                assert match==(key=='eyes')
            if key=='items':
                def area(buf):
                    return b''.join(buf[i*640+240:i*640+464] for i in range(144,152))
                clear=video(d,'clear')
                pictures=[video(d,'n%d'%i) for i in range(35)]
                assert len({area(buf) for buf in pictures})==35
                assert all(buf[152*640:168*640]==clear[152*640:168*640] for buf in pictures)
                assert area(video(d,'cleared'))==area(clear)
    (out/'checks.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print('PASS',len(summary['cases']),'runs',summary['frames'],'frames',summary['entries'],'entries',summary['selector_frames'],'selector frames')

if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions must be enabled')
    parser=argparse.ArgumentParser()
    parser.add_argument('workspace',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--check-only',action='store_true')
    parser.add_argument('--workers',type=int,default=4)
    args=parser.parse_args()
    scripts=cases()
    if not args.check_only:
        collect(args.workspace,args.out,scripts,args.workers)
        reference(args.workspace,args.out,args.workers)
    check(args.workspace,args.out,scripts)
