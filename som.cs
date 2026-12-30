// Captura o som que o PC esta tocando (WASAPI loopback) e escreve PCM s16le 48 kHz estereo na saida padrao.
using System; using System.Diagnostics; using System.IO; using System.Runtime.InteropServices; using System.Threading;
[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] class MMDeviceEnumerator {}
[ComImport, Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDeviceEnumerator { void EnumAudioEndpoints(int a,int b,out IntPtr c); void GetDefaultAudioEndpoint(int flow,int role,out IMMDevice dev); }
[ComImport, Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDevice { void Activate(ref Guid iid,int ctx,IntPtr p,[MarshalAs(UnmanagedType.IUnknown)] out object o); void OpenPropertyStore(int a,out IntPtr p); void GetId([MarshalAs(UnmanagedType.LPWStr)] out string id); }
[ComImport, Guid("1CB9AD4C-DBFA-4c32-B178-C2F568A703B2"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioClient { void Initialize(int mode,uint flags,long dur,long per,IntPtr fmt,IntPtr guid); void GetBufferSize(out uint n); void GetStreamLatency(out long l); void GetCurrentPadding(out uint n); [PreserveSig] int IsFormatSupported(int m,IntPtr f,out IntPtr c); void GetMixFormat(out IntPtr f); void GetDevicePeriod(out long a,out long b); void Start(); void Stop(); void Reset(); void SetEventHandle(IntPtr h); void GetService(ref Guid iid,[MarshalAs(UnmanagedType.IUnknown)] out object o); }
[ComImport, Guid("C8ADBD64-E71E-48a0-A4DE-185C395CD317"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioCaptureClient { void GetBuffer(out IntPtr data,out uint frames,out uint flags,out ulong pos,out ulong qpc); void ReleaseBuffer(uint n); void GetNextPacketSize(out uint n); }
// Uso: som.exe <pid do pai> <inicio em microssegundos desde 1970>. A amostra N corresponde ao instante inicio + N/48000,
// o mesmo relogio usado nos quadros da tela. Uma fila separa captura e escrita, para nao perder som se o ffmpeg demorar a ler.
static class P {
  [DllImport("kernel32.dll")] static extern void GetSystemTimePreciseAsFileTime(out long t);
  const int Rate=48000, Block=4; static Stream o=Console.OpenStandardOutput(); static long written, zero;
  static System.Collections.Concurrent.BlockingCollection<byte[]> fila=new System.Collections.Concurrent.BlockingCollection<byte[]>();
  static long Qpc(){ return (long)(Stopwatch.GetTimestamp()*(1e7/Stopwatch.Frequency)); }
  static long Pos(long qpc){ return (long)((qpc-zero)*(Rate/1e7)); }
  static void Por(byte[] b){ if(b.Length==0) return; fila.Add(b); written+=b.Length/Block; }
  static void Silencio(long ate){ while(written<ate) Por(new byte[(int)Math.Min(ate-written,Rate)*Block]); }
  static string DefId(IMMDeviceEnumerator e){ IMMDevice d; e.GetDefaultAudioEndpoint(0,0,out d); string s; d.GetId(out s); return s; }
  static void Run(){
    var en=(IMMDeviceEnumerator)new MMDeviceEnumerator(); IMMDevice dev; en.GetDefaultAudioEndpoint(0,0,out dev); string id; dev.GetId(out id);
    Guid ac=typeof(IAudioClient).GUID, cc=typeof(IAudioCaptureClient).GUID; object x; dev.Activate(ref ac,23,IntPtr.Zero,out x); var c=(IAudioClient)x;
    IntPtr f=Marshal.AllocHGlobal(18); Marshal.WriteInt16(f,0,1); Marshal.WriteInt16(f,2,2); Marshal.WriteInt32(f,4,Rate); Marshal.WriteInt32(f,8,Rate*Block); Marshal.WriteInt16(f,12,Block); Marshal.WriteInt16(f,14,16); Marshal.WriteInt16(f,16,0);
    c.Initialize(0,0x88020000u,5000000,0,f,IntPtr.Zero); c.GetService(ref cc,out x); var cap=(IAudioCaptureClient)x; c.Start(); int ticks=0; long ultimo=Qpc();
    try { while(true){ uint n; cap.GetNextPacketSize(out n);
      while(n>0){ IntPtr d; uint fr,fl; ulong a,q; cap.GetBuffer(out d,out fr,out fl,out a,out q); var b=new byte[fr*Block]; if((fl&2)==0) Marshal.Copy(d,b,0,b.Length); cap.ReleaseBuffer(fr); ultimo=Qpc();
        long pos=(fl&4)==0?Pos((long)q):written, dif=written-pos;
        if(dif<-960) Silencio(pos); else if(dif>960){ int cortar=(int)Math.Min(dif,fr)*Block; var r=new byte[b.Length-cortar]; Buffer.BlockCopy(b,cortar,r,0,r.Length); b=r; }
        Por(b); cap.GetNextPacketSize(out n); }
      if(Qpc()-ultimo>800000) Silencio(Pos(Qpc())-2880);
      Thread.Sleep(5); if(++ticks%200==0 && DefId(en)!=id) return; } } finally { try{c.Stop();}catch{} } }
  static void Main(string[] a){
    var pai=Process.GetProcessById(int.Parse(a[0])); var t=new Thread(delegate(){ pai.WaitForExit(); Environment.Exit(0); }); t.IsBackground=true; t.Start();
    long ft; GetSystemTimePreciseAsFileTime(out ft); zero=Qpc()-(ft-116444736000000000L-long.Parse(a[1])*10);
    var w=new Thread(delegate(){ try{ foreach(var b in fila.GetConsumingEnumerable()){ o.Write(b,0,b.Length); o.Flush(); } }catch(IOException){ Environment.Exit(0);} }); w.IsBackground=true; w.Start();
    while(true){ try{ Run(); }catch(COMException e){ Console.Error.WriteLine(e.Message); Thread.Sleep(200); Silencio(Pos(Qpc())-2880);} } }
}
