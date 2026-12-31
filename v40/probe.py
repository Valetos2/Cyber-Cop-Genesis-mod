"""Run a repeatable controller script in the same x86 PicoDrive core as 39t06."""
from build import HERE,REPO,BASIS
import os,subprocess,sys
from pathlib import Path
BACK=r"""
   using(var trace=new StreamWriter("frames.csv"))
   using(var hash=System.Security.Cryptography.SHA256.Create()){
    var pixels=new byte[0];
    int prevRow=0;
    trace.WriteLine("frame,lang,active,timer,held,intro,keys,mode,camp,agent,view,ticks,story,stage,rgb");
    foreach(string row in File.ReadAllLines(args[5])){
     var s=row.Trim().Split(' ');
     if(row.Length==0)continue;
     if(s[0]=="set"){Put(Convert.ToInt32(s[1],16),Convert.ToInt32(s[2],16));continue;}
     if(s[0]=="reset"){retro_reset();continue;}
     if(s[0]=="ram"){File.WriteAllBytes(s[1]+".ram",ReadRam());continue;}
     if(s[0]=="video"){
      using(var fp=File.Create(s[1]+".rgb565"))
       for(int y=0;y<height;y++)fp.Write(frame,y*pitch,width*2);
      continue;
     }
     if(s[0]=="snap"){Save(current);File.Copy("f"+current+".png",s[1]+".png",true);continue;}
     int n=Int32.Parse(s[0]);
     for(int i=0;i<n;i++){
      Step(1,s.Length>1?Int32.Parse(s[1]):0);
      if(s.Length>2 && (i%Int32.Parse(s[2])==0)) Save(current);
      int rowNum=Word(0x8ac);
      if(rowNum!=prevRow && Word(0x8ae)==1 && (rowNum==58 || rowNum==82 || rowNum==91)){
        Save(current);
        File.Copy("f"+current+".png","row"+rowNum+".png",true);
      }
      prevRow=rowNum;
      if(Word(0x14)==255 && Word(8)==2400){
        Save(current);
        File.Copy("f"+current+".png","main.png",true);
      }
      string rgb="";
      if(frame!=null && (Word(0x8a2)==1 || Word(0x8a2)==2)){
       if(pixels.Length!=width*height*2)pixels=new byte[width*height*2];
       for(int y=0;y<height;y++)Buffer.BlockCopy(frame,y*pitch,pixels,y*width*2,width*2);
       rgb=BitConverter.ToString(hash.ComputeHash(pixels)).Replace("-","");
      }
      trace.WriteLine(String.Join(",",current,Word(0x8a0),Word(0x8a2),Word(0x8a4),Word(0x8a6),Word(0x14),Word(4),Word(0xf00),Word(0x800),Word(0x2a38),Word(0x26ba),Word(8),Word(0x8ac),Word(0x8ae),rgb));
     }
    }
   }
"""
def compile_probe(root):
    root.mkdir(exist_ok=True,parents=True)
    mars=REPO/'mars32x'
    start=(mars/'corridor/Probe.cs').read_text(encoding='utf-8').split(' // Long run:')[0]
    sub=(mars/'game/ProbeGame.cs').read_text(encoding='utf-8')
    main=start+sub.split('   int camp=int.Parse')[0]+BACK+sub[sub.index('   // PicoDrive undoes'):]
    src=root/'Trace.cs'
    src.write_text(main,encoding='utf-8')
    exe=root/'Trace.exe'
    csc=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework/v4.0.30319/csc.exe'
    subprocess.run([csc,'/nologo','/platform:x86','/out:'+str(exe),src],check=True)
    return exe

def run(root,cart,name,script,region='US',drc='disabled'):
    root=root.resolve()
    exe=root/'Trace.exe'
    if not exe.exists():compile_probe(root)
    folder=root/name
    folder.mkdir(exist_ok=False)
    src=folder/'input.txt'
    src.write_text(script.replace(';','\n'),encoding='ascii')
    subprocess.run([exe,cart.resolve(),region,drc,'0','trace',src],cwd=folder,timeout=200,check=True)
    return folder
if __name__=='__main__':
    a=sys.argv
    root=Path(a[1])
    run(root,root/BASIS[int(a[2])][2],a[3],a[4],*a[5:])
