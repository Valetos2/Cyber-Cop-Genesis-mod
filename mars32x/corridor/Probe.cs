using System;
using System.IO;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Drawing;
using System.Drawing.Imaging;
public static class Viewer {
 const string core=@"picodrive_libretro.dll"; const CallingConvention cc=CallingConvention.Cdecl;
 [StructLayout(LayoutKind.Sequential)] struct Game { public IntPtr path,data;public UInt32 size;public IntPtr meta; }
 [StructLayout(LayoutKind.Sequential)] struct Info { public IntPtr name,version,ext; public byte path, extract; }
 [UnmanagedFunctionPointer(cc)] delegate byte EnvironmentFn(int id,IntPtr p);
 [UnmanagedFunctionPointer(cc)] delegate void VoidFn();
 [UnmanagedFunctionPointer(cc)] delegate short KeyFn(uint port,uint dev,uint index,uint key);
 [UnmanagedFunctionPointer(cc)] delegate void ScreenFn(IntPtr fb,int w,int h,int pitch);
 [UnmanagedFunctionPointer(cc)] delegate uint MixerFn(IntPtr data,uint len);
 [UnmanagedFunctionPointer(cc)] delegate void SampleFn(short a,short b);
 [UnmanagedFunctionPointer(cc)] delegate void LoggerFn(uint level,IntPtr text);
 [DllImport(core,CallingConvention=cc)] static extern void retro_set_environment(EnvironmentFn fn);
 [DllImport(core,CallingConvention=cc)] static extern void retro_set_input_poll(VoidFn fn);
 [DllImport(core,CallingConvention=cc)] static extern void retro_set_input_state(KeyFn fn);
 [DllImport(core,CallingConvention=cc)] static extern void retro_set_video_refresh(ScreenFn fn);
 [DllImport(core,CallingConvention=cc)] static extern void retro_set_audio_sample_batch(MixerFn fn);
 [DllImport(core,CallingConvention=cc)] static extern void retro_set_audio_sample(SampleFn fn);
 [DllImport(core,CallingConvention=cc)] static extern void retro_init();
 [DllImport(core,CallingConvention=cc)] static extern void retro_deinit();
 [DllImport(core,CallingConvention=cc)] static extern void retro_unload_game();
 [DllImport(core,CallingConvention=cc)] static extern void retro_get_system_info(out Info i);
 [DllImport(core,CallingConvention=cc)] static extern byte retro_load_game(ref Game g);
 [DllImport(core,CallingConvention=cc)] static extern void retro_run();
 [DllImport(core,CallingConvention=cc)] static extern void retro_reset();
 [DllImport(core,CallingConvention=cc)] static extern int retro_serialize_size();
 [DllImport(core,CallingConvention=cc)] static extern byte retro_serialize(IntPtr d,int n);
 [DllImport(core,CallingConvention=cc)] static extern uint retro_get_region();
 [DllImport(core,CallingConvention=cc)] static extern void retro_set_controller_port_device(uint port,uint dev);
 static EnvironmentFn en=Env; static VoidFn poll=delegate(){}; static LoggerFn log=delegate(uint l,IntPtr s){};
 static KeyFn keys=delegate(uint port,uint dev,uint index,uint k){return (short)(port==0 && k<16 ? ((keymask>>(int)k)&1):0);};
 static MixerFn audio=delegate(IntPtr data,uint n){return n;}; static SampleFn sample=delegate(short a,short b){};
 static ScreenFn screen=Video;
 static Dictionary<string,IntPtr> vars=new Dictionary<string,IntPtr>(); static IntPtr wd=Marshal.StringToHGlobalAnsi(".");
 static int keymask=0,current=0;static byte[] frame;static int width,height,pitch;
 static void Set(string key,string val) {vars[key]=Marshal.StringToHGlobalAnsi(val);}
 static byte Env(int cmd, IntPtr p) {
   if(cmd==9 || cmd==30 || cmd==31){Marshal.WriteIntPtr(p,wd);return 1;}
   if(cmd==10){return (byte)(Marshal.ReadInt32(p)==2?1:0);}
   if(cmd==3 || cmd==17){Marshal.WriteByte(p,0);return 1;}
   if(cmd==27){Marshal.WriteIntPtr(p,Marshal.GetFunctionPointerForDelegate(log));return 1;}
   if(cmd==16){
    while(Marshal.ReadIntPtr(p)!=IntPtr.Zero){
      string k=Marshal.PtrToStringAnsi(Marshal.ReadIntPtr(p));
      string val=Marshal.PtrToStringAnsi(Marshal.ReadIntPtr(p,4));
      string def=val.Substring(val.IndexOf(';')+1).Split('|')[0].Trim();
      if(!vars.ContainsKey(k))Set(k,def);
      p=IntPtr.Add(p,8);
    }return 1;
   }
   if(cmd==15){
    string k=Marshal.PtrToStringAnsi(Marshal.ReadIntPtr(p));
    if(!vars.ContainsKey(k))return 0;
    Marshal.WriteIntPtr(p,4,vars[k]);return 1;
   }
   return 0;
 }
 static void Video(IntPtr ptr,int w,int h,int s){
    if(ptr==IntPtr.Zero)return;
    width=w;height=h;pitch=s;
    if(frame==null || frame.Length!=s*h)frame=new byte[s*h];
    Marshal.Copy(ptr,frame,0,s*h);
 }
 static void Save(int idx){
   if(frame==null)return;
   using(Bitmap im=new Bitmap(width,height)){
      for(int y=0;y<height;y++)for(int x=0;x<width;x++){
        int v=BitConverter.ToUInt16(frame,y*pitch+x*2);
        im.SetPixel(x,y,Color.FromArgb((v>>11)*255/31,((v>>5)&63)*255/63,(v&31)*255/31));
      }
      im.Save("f"+idx+".png",ImageFormat.Png);
   }
 }
 // Long run: compare every active bank and delayed RGB output in memory
 // instead of writing several gigabytes of duplicate video.
 static void Compare(byte[] expected,int at,int previous,byte[] view,byte[] raw){
   if(frame==null || width!=320 || height<176 || at>=1152)throw new Exception("Invalid video or tour step");
   const int count=192*128;
   int offset=32+at*(count+192);
   for(int i=0;i<count;i++)if(view[i]!=expected[offset+i])throw new Exception("Pixel mismatch at "+current+" / "+i);
   for(int i=0;i<192;i++)if(raw[0x12000+(i^1)]!=expected[offset+count+i])throw new Exception("Depth mismatch at "+current+" / "+i);
   if(previous<0)return;
   int j=32+previous*(count+192);
   for(int y=48;y<176;y++){
     int p=y*pitch+128;
     for(int x=0;x<192;x++){
       int c=expected[j++]*2;
       if(frame[p++]!=expected[c] || frame[p++]!=expected[c+1])throw new Exception("RGB mismatch at "+current+" / "+x+","+y);
     }
   }
 }
 public static void Run(string cart,string settings,string buttons,string photos,int frames,int begin,bool dump,bool watch){
   if(IntPtr.Size!=4)throw new Exception("32bit only");
   foreach(string s in settings.Split(',')){if(s.Contains("=")){string[] parts=s.Split('=');Set("picodrive_"+parts[0],parts[1]);}}
   var input=new int[frames+1];
   foreach(string s in buttons.Split(',')){
     if(s.Length!=0){string[] kv=s.Split(':');for(int x=int.Parse(kv[0]);x<int.Parse(kv[1])&&x<=frames;x++)input[x]|=int.Parse(kv[2]);}
   }
   HashSet<string> snaps=new HashSet<string>(photos.Split(','));
   retro_set_environment(en);retro_set_input_state(keys);retro_set_input_poll(poll);retro_set_video_refresh(screen);
   retro_set_audio_sample_batch(audio);retro_set_audio_sample(sample);
   retro_init();Info info;retro_get_system_info(out info);
   Console.WriteLine(Marshal.PtrToStringAnsi(info.name)+" "+Marshal.PtrToStringAnsi(info.version)+" path="+info.path);
   byte[] rom=File.ReadAllBytes(cart);
   Game game=new Game();game.path=Marshal.StringToHGlobalAnsi(Path.GetFullPath(cart));
   game.size=(uint)rom.Length;game.data=Marshal.AllocHGlobal(rom.Length);Marshal.Copy(rom,0,game.data,rom.Length);
   if(retro_load_game(ref game)==0)throw new Exception("Load failed");
   retro_set_controller_port_device(0,1);
   Console.WriteLine("region "+retro_get_region());
   foreach(var q in vars)if(q.Key.Contains("drc")||q.Key.Contains("overclk")||q.Key.Contains("frameskip")||q.Key.Contains("region")||q.Key.Contains("renderer")) Console.WriteLine(q.Key+" "+Marshal.PtrToStringAnsi(q.Value));
   int n=retro_serialize_size();IntPtr block=Marshal.AllocHGlobal(n);
   Console.WriteLine("state size "+n);
   byte[] raw=new byte[131072], view=new byte[192*128];var comm=new int[8];
   var expected=watch?File.ReadAllBytes("tour.expected"):null;
   if(watch && expected.Length!=32+1152*(192*128+192))throw new Exception("Bad tour reference");
   int previous=-1,verified=0;
   using(var trace=new StreamWriter("trace.csv"))
   using(var display=dump?new FileStream("display.rgb565",FileMode.Create):null)
   using(var strip=dump?new FileStream("depth.bin",FileMode.Create):null)
   using(var stream=dump?new FileStream("views.bin",FileMode.Create):null){
    trace.WriteLine("vblank,mode,bank,frame,tick,pad,state,ready,status,x,angle,shown,step,camera_x,camera_z,yaw,packets,flags,when,rendered,draw,work,phase,extra,extra2,extra3,marker");
    var label=new int[16];
    var resets=new HashSet<string>((Environment.GetEnvironmentVariable("G03_RESET")??"").Split(','));
    for(current=1;current<=frames;current++){
      if(resets.Contains(current.ToString()))retro_reset();
      keymask=input[current];retro_run();
      bool snap=snaps.Contains(current.ToString());
      if(snap)Save(current);
      if(current<begin)continue;
      if(dump){
        if(frame==null || width!=320 || height<176)throw new Exception("Expected a 320 pixel 32X output");
        for(int y=48;y<176;y++)display.Write(frame,y*pitch+2*64,384);
      }
      int mode=-1,bank=-1;
      if(retro_serialize(block,n)==0)throw new Exception("Serialize failed");
      int pos=12;
      while(pos+5<=n){
        int kind=Marshal.ReadByte(block,pos),len=Marshal.ReadInt32(block,pos+1);
        pos+=5;
        if(kind==0||len<0||len>n-pos)break;
        if(kind==32){
          mode=Marshal.ReadInt16(block,pos+64)&0xffff;
          bank=Marshal.ReadInt16(block,pos+74)&1;
          for(int k=0;k<8;k++)comm[k]=Marshal.ReadInt16(block,pos+32+k*2)&65535;
          if(snap)Console.WriteLine("FB "+current+" mode="+mode+" bank="+bank+" comm="+String.Join(" ",comm));
        }
        if(kind==37&&bank>=0&&len==262144){
          for(int k=0;k<16;k++)label[k]=Marshal.ReadInt16(block,pos+bank*131072+480+k*2)&65535;
          if(!snap&&!dump&&!watch){pos+=len;continue;}
          Marshal.Copy(IntPtr.Add(block,pos+bank*131072),raw,0,131072);
          for(int y=0;y<128;y++){
           int addr=2*BitConverter.ToUInt16(raw,2*(y+48))+64;
           for(int x=0;x<192;x++)view[y*192+x]=raw[(addr+(x^1))&131071];
          }
          if(dump){
            stream.Write(view,0,view.Length);
            for(int x=0;x<192;x++)strip.WriteByte(raw[0x12000+(x^1)]);
          }
          if(watch && label[15]==0x4303){
            Compare(expected,label[1],previous,view,raw);
            previous=label[1];verified++;
          }
          if(snap)File.WriteAllBytes("f"+current+".idx",view);
        }
        if(snap&&current==frames&&(kind>=32||kind==2)){
          var b=new byte[len];Marshal.Copy(IntPtr.Add(block,pos),b,0,len);
          File.WriteAllBytes("block"+kind+".bin",b);
        }
        pos+=len;
      }
      trace.WriteLine(current+","+mode+","+bank+","+String.Join(",",comm)+","+String.Join(",",label));
    }
   }
   if(watch)Console.WriteLine("verified banks "+verified+" rgb "+(verified-1));
   Marshal.FreeHGlobal(block);
   retro_unload_game();retro_deinit();
   Marshal.FreeHGlobal(game.data);Marshal.FreeHGlobal(game.path);
 }
 public static void Main(string[] args){
  if(args.Length<3)throw new ArgumentException("cart.32x frames snapshots [input] [region] [first] [dump|watch|no] [drc]");
  string settings="region="+(args.Length>4?args[4]:"US")+",drc="+(args.Length>7?args[7]:"disabled")+",renderer=accurate,frameskip=disabled";
  Run(args[0],settings,args.Length>3?args[3]:"",args[2],Int32.Parse(args[1]),args.Length>5?Int32.Parse(args[5]):1,args.Length>6&&args[6]=="dump",args.Length>6&&args[6]=="watch");
 }
}
