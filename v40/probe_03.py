"""Additional per-frame counters for the top scanline and startup audio."""
from pathlib import Path
import os,subprocess
from probe import run,compile_probe

def compile03(root):
    exe=compile_probe(root)
    src=root/'Trace.cs'
    s=src.read_text()
    s=s.replace('static MixerFn audio=delegate(IntPtr data,uint n){return n;};',"""
 static int peak = 0, nsamples = 0;
 static MixerFn audio=delegate(IntPtr data,uint n){
    if(current<=180 || (Word(0x14)==0 && current>900)){
      for(int i=0;i<n*2;i++)
         peak=Math.Max(peak,Math.Abs((int)Marshal.ReadInt16(data,2*i)));
    }
    nsamples+=(int)n;
    return n;
 };""")
    s=s.replace('stage,rgb','stage,rgb,peak,samples,top,second,bright,agentid')
    s=s.replace('Step(1,s.Length','peak=0;nsamples=0;Step(1,s.Length')
    s=s.replace('trace.WriteLine(String.Join(",",current,Word(0x8a0)',"""
      int[] strip={0,0,0};
      if(frame!=null && width==320)for(int y=0;y<3;y++)for(int x=0;x<320;x++)
        if(BitConverter.ToUInt16(frame,pitch*y+2*x)==0xef7d)strip[y]++;
      trace.WriteLine(String.Join(",",current,Word(0x8a0)""")
    s=s.replace('Word(0x8ae),rgb));','Word(0x8ae),rgb,peak,nsamples,strip[0],strip[1],strip[2],Word(0x2a38)));')
    assert 'peak =' in s
    src.write_text(s)
    csc=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework/v4.0.30319/csc.exe'
    subprocess.run([csc,'/nologo','/platform:x86','/out:'+str(exe),src],check=True)
    return exe
