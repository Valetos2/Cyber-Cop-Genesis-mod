"""Additional PicoDrive probes for the resident bank and isolated previews."""
import os,subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from build import sha
from build_06 import FILES
from verify import english,GO_CARD,PLAY
from verify_03 import scenarios
from verify_05 import compile05,sound_test,jobs05,SETTINGS,run

def compile06(out):
    out.mkdir(exist_ok=True,parents=True)
    exe=compile05(out)
    src=out/'Trace.cs'
    s=src.read_text().replace('static int peak = 0,',"""static FileStream fx;
 static int peak = 0,""")
    # Only requested when the menu has already stopped music.
    s=s.replace('nsamples+=(int)n;',"""if(fx!=null){
      var buf=new byte[4*n];
      Marshal.Copy(data,buf,0,buf.Length);
      fx.Write(buf,0,buf.Length);
    }
    nsamples+=(int)n;""").replace('if(s[0]=="reset")','''if(s[0]=="effects"){fx=File.Create("fx.pcm");continue;}
     if(s[0]=="reset")''')
    s=s.replace('Marshal.FreeHGlobal(state);','''if(fx!=null)fx.Dispose();
   var buf=new byte[bytes];
   Marshal.Copy(state,buf,0,buf.Length);
   File.WriteAllBytes("end.state",buf);
   Marshal.FreeHGlobal(state);''')
    src.write_text(s)
    csc=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework/v4.0.30319/csc.exe'
    subprocess.run([csc,'/nologo','/platform:x86','/out:'+str(exe),src],check=True)
    return exe

def extra06(workspace,out,workers=4):
    root=out/'compare'
    compile06(root)
    jobs=[]
    pages=jobs05()
    cards=GO_CARD+''.join(''.join(f'video a{j}_{k};1;' for k in range(10))+'8 1;135;' for j in range(6))
    scripts=dict(front=pages['front'],pause=pages['pause'],cards=cards,shop=GO_CARD+'8 64;20;8 1;200;video shop;')
    sample=SETTINGS+'set 10a f;9 128;60;9 1;28;9 64;54;9 128;45;9 1;32;9 1;20;9 128;70;'
    for region in ('US','Europe'):
        jobs.append((out/'audition-test.32x','cancel'+region,sample,region))
        jobs.append((out/FILES[0][2],'stock'+region,sound_test(),region))
        jobs.append((out/FILES[1][2],'reset'+region,PLAY+'reset;40;video reset;',region))
    for rev,cart in ((5,workspace/FILES[1][0]),(6,out/FILES[1][2])):
        preview=sound_test().replace('snap snd7;','snap snd7;effects;')
        jobs.append((cart,f'clips{rev}',preview,'US'))
        for label,s in scripts.items():
            for language,convert in [('en',english),('ru',lambda a:a)]:
                jobs.append((cart,f'{language}{rev}_{label}',convert(s),'US'))
    wide=next(s for i,k,s in scenarios() if k=='allitems')
    qr=next(s for i,k,s in scenarios() if k=='qr')
    cart=out/FILES[1][2]
    jobs.extend([(cart,'drc'+r,sound_test(),r) for r in ('US','Europe')])
    jobs.extend([(cart,'fullshop',wide,'US'),(cart,'qrEN',english(qr),'US')])
    def one(spec):
        path,key,script,region=spec
        if not (root/key/'complete').exists():
            d=run(root,path,key,script,region,'enabled' if key.startswith(('drc','fullshop','qrEN')) else 'disabled')
            (d/'complete').write_text(sha(path.read_bytes()))
    with ThreadPoolExecutor(workers) as pool:list(pool.map(one,jobs))
