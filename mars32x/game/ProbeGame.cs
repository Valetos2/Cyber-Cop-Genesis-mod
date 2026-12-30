// Shared libretro initialization, callbacks and RGB capture from corridor/Probe.cs.
 [DllImport(core,CallingConvention=cc)] static extern IntPtr retro_get_memory_data(uint kind);
 [DllImport(core,CallingConvention=cc)] static extern int retro_get_memory_size(uint kind);
 static IntPtr ram;
 static int Word(int p){return Marshal.ReadInt16(ram,p)&65535;}
 static void Put(int p,int v){Marshal.WriteInt16(ram,p,(short)v);}
 static void Step(int ticks,int keys=0){keymask=keys;while(ticks-->0){current++;retro_run();}}
 static void Press(int k,int delay){Step(9,1<<k);Step(delay);}
 static void Swap(byte[] r){for(int i=0;i<r.Length;i+=2){byte c=r[i];r[i]=r[i+1];r[i+1]=c;}}
 static byte[] ReadRam(){byte[] r=new byte[65536];Marshal.Copy(ram,r,0,r.Length);Swap(r);return r;}
 static void LoadRam(byte[] r){Swap(r);Marshal.Copy(r,0,ram,r.Length);}
 static void Batch(string source){
   if(Word(0xfef0)!=0x7744)throw new Exception("Test gate");
   using(BinaryReader input=new BinaryReader(File.OpenRead(source)))
   using(BinaryWriter output=new BinaryWriter(File.Create("results.bin"))){
    while(input.BaseStream.Position<input.BaseStream.Length){
     var r=input.ReadBytes(65536);
     if(r.Length!=65536)throw new Exception("Invalid record");
     LoadRam(r);
     int limit=Word(0xfef2)*48+10,t=0;
     do{Step(1);t++;}while(Word(0xfef0)!=0x7744 && t<limit);
     if(t>=limit)throw new Exception("No reply at "+input.BaseStream.Position/65536);
     output.Write(t);output.Write(ReadRam());
    }
   }
 }
 static void Play(string script){
   using(var trace=new StreamWriter("play.csv")){
    trace.WriteLine("video,frames,mode,floor,x,z,yaw,range,view,worlds,actors");
    foreach(string row in File.ReadAllLines(script)){
     string[] s=row.Split(' ');
     if(row.Length==0)continue;
     if(s[0]=="set"){Put(Convert.ToInt32(s[1],16),int.Parse(s[2]));continue;}
     if(s[0]=="reset"){retro_reset();continue;}
     if(s[0]=="save"){Save(current);File.WriteAllBytes("r"+current+".bin",ReadRam());continue;}
     for(int i=0;i<int.Parse(s[0]);i++){
      Step(1,int.Parse(s[1]));
      trace.WriteLine(String.Join(",",current,Word(0xf04),Word(0xf00),Word(0x2606),Word(0x441a),Word(0x441e),Word(0x443a),Word(0xf0c),Word(0x26ba),Word(0xfeec),Word(0xfeee)));
     }
    }
   }
 }
 static void CheckHud(bool enabled){
   foreach(int k in new int[]{2,0,4,0,3})Press(k,k==3?135:45);
   if(Word(0x26ba)!=0x2106 || (Word(0xf18)>=256)!=enabled)
      throw new Exception("HUD "+enabled+" got "+Word(0xf18)+" view "+Word(0x26ba));
   Step(130);
   Save(current);
 }
 static void Lift(int camp,string file){
   // Staged access, panel and cursor from check_pair.py. The game itself
   // handles confirmation, transition and the write to emulated SRAM.
   Put(0x200,0);Put(0x26bc,224);Put(0x26b8,0);Put(0x26ba,0x8c78);
   Step(78);Put(0x26ea,Word(0x26ea)|255);Step(70);
   if(Word(0x26ba)!=0x8d42)throw new Exception("Panel");
   Put(0x202a,0);Put(0x202c,0x5876);Step(20);Press(0,35);
   if(Word(0x7dca)!=0xb1 || Word(0x218e)!=4)throw new Exception("Lift");
   Step(400);
   if(Word(0x26ba)!=0x2106 || Word(0x2606)!=2)throw new Exception("Arrival");
   byte[] data=new byte[16384];
   Marshal.Copy(retro_get_memory_data(0),data,0,data.Length);
   for(int i=0;i<4;i++)if(data[8192*camp+1+2*i]!="CC17"[i])throw new Exception("SRAM");
   File.WriteAllBytes(file,data);
   Save(current);
 }
 public static int Main(string[] args){
   try{Run(args);return 0;}
   catch(Exception err){Console.Error.WriteLine(err);return 1;}
 }
 static void Run(string[] args){
   string cart=args[0],settings="region="+args[1]+",drc="+args[2]+",renderer=accurate,frameskip=disabled,overclk68k=disabled";
   foreach(string s in settings.Split(',')){string[] parts=s.Split('=');Set("picodrive_"+parts[0],parts[1]);}
   if(args[4]=="hud")Set("picodrive_input1","6 button pad");
   retro_set_environment(en);retro_set_input_state(keys);retro_set_input_poll(poll);retro_set_video_refresh(screen);
   retro_set_audio_sample_batch(audio);retro_set_audio_sample(sample);
   retro_init();
   byte[] rom=File.ReadAllBytes(cart);
   Game game=new Game();game.path=Marshal.StringToHGlobalAnsi(Path.GetFullPath(cart));
   game.size=(uint)rom.Length;game.data=Marshal.AllocHGlobal(rom.Length);Marshal.Copy(rom,0,game.data,rom.Length);
   if(retro_load_game(ref game)==0)throw new Exception("Load failed");
   retro_set_controller_port_device(0,513);
   ram=retro_get_memory_data(2);
   if(IntPtr.Size!=4 || ram==IntPtr.Zero || retro_get_memory_size(2)!=65536 || retro_get_memory_size(0)!=16384)
     throw new Exception("Core memory");
   if(retro_get_region()!=(args[1]=="US"?0:1))throw new Exception("Region");
   int camp=int.Parse(args[3]);
   if(args[4]=="continue"){
    byte[] data=File.ReadAllBytes(args[5]);
    if(data.Length!=16384)throw new Exception("SRAM length");
    Marshal.Copy(data,0,retro_get_memory_data(0),data.Length);
    Step(900);Press(3,120);Press(5,25);Press(5,25);Press(0,425);
    if(Word(0x26ba)!=0x2106 || Word(0x800)!=camp || Word(0x2606)!=2 || Word(0xf04)<6)
        throw new Exception("Continue");
    Save(current);
   }else{
    Step(900);Press(3,120);
    if(camp!=0)Press(5,25);
    Press(0,105);Press(0,200);
    if(args[4]=="batch")Batch(args[5]);
    else{
     if(Word(0x26ba)!=0x2106 || Word(0x800)!=camp)throw new Exception("Start");
     if(args[4]=="lift")Lift(camp,args[5]);
     else if(args[4]=="hud"){CheckHud(true);CheckHud(false);}
     else Play(args[5]);
    }
   }
   // PicoDrive undoes temporary idle-loop patches while both CPUs are mapped.
   int bytes=retro_serialize_size();
   IntPtr state=Marshal.AllocHGlobal(bytes);
   if(retro_serialize(state,bytes)==0)throw new Exception("Serialize");
   Marshal.FreeHGlobal(state);
   retro_unload_game();retro_deinit();
   Marshal.FreeHGlobal(game.data);Marshal.FreeHGlobal(game.path);
 }
}
