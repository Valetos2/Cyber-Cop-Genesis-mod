"""Frame-level tests for the 40t02 language lifecycle, art and gameplay."""
import argparse, itertools, json
from pathlib import Path
import verify as v1
from build import sha,checksum,w
from build_02 import FILES

PANEL=('set 200 0;set 26bc e0;set 26b8 0;set 26ba 8c78;78;set 26ea ff;70;'
       'snap panel;ram panel;set 202a 0;set 202c 5876;20;9 1;35;snap lift;ram lift;'
       '400;snap next;ram next')
STORY=(v1.RU+'3050;snap mid;video mid;2350;snap last;1200;snap tail;video tail;'
       '200;video sky;300;snap menu;video menu;2450;snap repeat;video repeat;'
       '7100;snap menu2;video menu2')

def cases():
    cases={}
    for key,(script,region) in v1.cases().items():
        if key.startswith(('switch_','scan_')):continue
        if key.startswith('story') or key=='en_idle':
            script=STORY if key!='en_idle' else v1.english(STORY)
        if key.endswith(('_orig','_mission')):
            if 'win' not in key:script=script.replace('550;snap again','630;snap again')
            elif '1990;' in script:script=script.replace('1990;','1930;')
            script+=';ram again'
        cases[key]=script,region
    cases['en_pal']=v1.english(STORY),'Europe'
    cases['lift']=v1.PLAY+PANEL,'US'
    cases['restart']=v1.PLAY+'set 2a2a 0'+v1.BREAK.replace('550;','630;')+(
        'reset;60;snap once;video once;'+v1.english(v1.PLAY)[len('40;snap select;video select;'):].replace('memorial','enmem')+
        'set 2fa2 10'+v1.BREAK.replace('550;','630;').replace('again','back').replace('killed','second')),'US'
    return cases

def collect(folder,workers):
    v1.BASIS=FILES
    v1.collect(None,folder,cases(),workers)

def check(out,previous=None):
    video=v1.video
    mem={8:video(out/'md_story','memorial'),0:video(out/'md_en_idle','memorial')}
    assert mem[0]!=mem[8]
    # The portrait is untouched, including the surrounding black.
    def right(b):return b''.join(b[i*640+352:i*640+640] for i in range(224))
    assert right(mem[0])==right(mem[8])
    target={v:video(out/'md_spring',n) for v,n in [(0,'select'),(8,'stay')]}
    hashes={k:sha(v).upper() for k,v in target.items()}
    zero=sha(bytes(320*224*2)).upper()
    fades={v:[r['rgb'] for r in v1.rows(out/n) if r['active']==2][:8][1:]
           for v,n in [(0,'md_cold'),(8,'md_story')]}
    assert all(len(set(g))==7 for g in fades.values())
    if previous:
        assert mem[0]==video(previous/'md_en_idle','memorial')
        assert target[0]==video(previous/'md_spring','select')
        assert target[8]==video(previous/'md_spring','stay')
    summary=dict(cases={},platforms={},frames=0,selector_frames=0,selectors=0,returns=0,
                 memorial={k:sha(b) for k,b in mem.items()})
    for prefix,(_,_,file) in zip(('md_','x_'),FILES):
        rom=(out/file).read_bytes()
        assert len(rom)==0x400000 and checksum(rom)==w(rom,398)
        digest=sha(rom)
        summary['platforms'][file]=dict(sha256=digest,checksum='%04X'%checksum(rom))
        for key,(script,region) in cases().items():
            name=prefix+key
            d=out/name
            assert (d/'complete').read_text()==digest,name
            assert (d/'input.txt').read_text()==script.replace(';','\n'),name
            data=v1.rows(d)
            secs=180 if region=='US' else 150
            states=[(k,list(v)) for k,v in itertools.groupby(data,key=lambda a:a['active'])]
            entries=[g for k,g in states if k==1]
            accepts=[g for k,g in states if k==2]
            detail=summary['cases'][name]=dict(frames=len(data),entries=[g[0]['frame'] for g in entries])
            summary['frames']+=len(data)
            summary['selectors']+=len(entries)
            assert len(entries)==script.count('reset')+1,name
            for g in entries:
                assert g[0]['lang']==0 and g[0]['timer']==secs and g[0]['rgb'] in (zero,hashes[0]),name
                for a,b in zip(g,g[1:]):
                    assert b['rgb']==hashes[a['lang']],(name,b)
                    assert b['timer']==(secs if b['lang'] or a['lang'] else a['timer']-1),(name,b)
                summary['selector_frames']+=len(g)
            for g in accepts:
                choice=g[0]['lang']
                assert len(g)==8 and [r['rgb'] for r in g[1:]]==fades[choice],name
                assert all(r['lang']==choice for r in g)
            if key.startswith(('cold','spring')):
                assert len(accepts)==1 and accepts[0][0]['timer']==0
                assert len(entries[0])>=secs and all(r['lang']==0 for r in entries[0][-secs:])
                if key.startswith('spring'):
                    assert len([r for r in entries[0] if r['lang']])==245
                    assert video(d,'stay')==target[8] and accepts[0][0]['frame']==286+secs
                else:assert len(entries[0])==secs
            if key.startswith('keys'):
                assert [(g[0]['lang'],g[0]['held']) for g in accepts]==[(v,p) for v in (0,8) for _,p in v1.KEYS]
            if key.startswith('reset'):
                assert video(d,'again')==target[0]
                assert data[-1]['lang']==(0 if key=='reset_mid' else 8)
            if key=='restart':
                assert video(d,'again')==mem[8] and video(d,'once')==target[0]
                assert video(d,'back')==video(d,'enmem')==mem[0]
                assert data[-1]['lang']==0 and video(d,'killed')!=video(d,'second')
                summary['returns']+=2
            if 'reset' not in script:
                language=accepts[0][0]['lang']
                assert all(r['lang']==language for r in data[accepts[0][-1]['frame']:]),name
                if (d/'memorial.rgb565').exists():assert video(d,'memorial')==mem[language],name
            if key in ('story','story_pal','en_idle','en_pal'):
                repeats=[list(g) for k,g in itertools.groupby(data,key=lambda r:r['stage'] and r['intro']==0xff00) if k]
                assert len(repeats)==2 and data[-1]['intro']==255,name
                for story in repeats:
                    assert abs(len(story)-91*56)<=1,(name,len(story))
                    if language:
                        assert [i for i,g in itertools.groupby(r['story'] for r in story) if i]==list(range(1,92))
                        last=next(r['frame'] for r in story if r['story']==57)
                        assert story[-1]['frame']-last>=34*56
                    else:assert not any(r['story'] for r in story)
                assert video(d,'repeat')==mem[language],name
                assert video(d,'sky')==video(out/'md_en_idle','sky')
                ref=out/('md_story' if language else 'md_en_idle')
                for stem in ('menu','menu2'):assert video(d,stem)==video(ref,stem),name
                # Above the text the entire picture is unobstructed.
                other=out/(prefix+('en_idle' if region=='US' else 'en_pal'))
                assert video(d,'mid')[:64*640]==video(other,'mid')[:64*640]
                detail['story']=[(g[0]['frame'],g[-1]['frame']) for g in repeats]
                summary['returns']+=1
            if key.endswith(('_orig','_mission')):
                assert data[1400]['camp']==int(key.endswith('_mission')) and data[1400]['view']==0x2106,name
                assert language==(0 if key.startswith('en_') else 8)
                assert video(d,'again')==mem[language] and data[-1]['intro']==0xff00,name
                if previous:
                    for stem in ('killed','capture','ending'):
                        if (d/(stem+'.rgb565')).exists():assert video(d,stem)==video(previous/name,stem),(name,stem)
                summary['returns']+=1
            if key=='lift':
                for stem,tile,view,floor in [('panel',0xb3,0x8d42,0),('lift',0xb1,0x8d42,0),('next',0xb1,0x2106,2)]:
                    a=(d/(stem+'.ram')).read_bytes()
                    assert (w(a,0x7dca),w(a,0x26ba),w(a,0x2606))==(tile,view,floor)
            if key.endswith('eyes') and previous:
                expected={291+y*320 for y in (137,138,140,141)} if language else set()
                for stem in ('psi','lower','exit'):
                    old,new=video(previous/name,stem),video(d,stem)
                    assert {i//2 for i,(a,b) in enumerate(zip(old,new)) if a!=b}==(set() if stem=='exit' else expected)
            if key=='cards':
                assert sorted(w(p.read_bytes(),0x2a38) for p in d.glob('agent*.ram'))==list(range(6))
            if key=='pause':assert data[-1]['view']==0x2106
            if key=='items':
                assert len({video(d,'n%d'%i)[144*640:152*640] for i in range(35)})==35
    (out/'checks.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print('PASS',len(summary['cases']),'runs',summary['frames'],'frames',summary['selectors'],
          'selectors',summary['selector_frames'],'selector frames',summary['returns'],'warm returns')

if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions must be enabled')
    p=argparse.ArgumentParser()
    p.add_argument('out',type=Path)
    p.add_argument('--previous',type=Path,help='Optional 40t01 frame captures from verify.py')
    p.add_argument('--check-only',action='store_true')
    p.add_argument('--workers',type=int,default=4)
    args=p.parse_args()
    if not args.check_only:collect(args.out,args.workers)
    check(args.out,args.previous)
