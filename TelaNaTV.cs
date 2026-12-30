// Janela que liga e desliga a transmissao da tela para a TV. Compilar com compilar.ps1.
using System; using System.Diagnostics; using System.Drawing; using System.Drawing.Drawing2D; using System.IO; using System.Runtime.InteropServices; using System.Text; using System.Threading; using System.Windows.Forms;
[assembly: System.Reflection.AssemblyTitle("Tela na TV")]
enum Est { Desligada, Ligando, Ligada, Desligando, Erro }
class Janela : Form {
  [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
  [DllImport("user32.dll")] static extern bool DestroyIcon(IntPtr h);
  static readonly Color Fundo=Color.FromArgb(24,26,31), Claro=Color.FromArgb(240,242,245), Suave=Color.FromArgb(165,172,184);
  Est est; Process proc; DateTime desde; bool sair, avisou; string ultimoErro;
  Panel tv=new Panel(); Label titulo=new Label(), detalhe=new Label(); Button botao=new Button(); ComboBox monitor=new ComboBox(); CheckBox cinema=new CheckBox(); string arqCinema=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"cinema.txt"); string arqMonitor=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"monitor.txt"); string arqOpcoes=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"opcoes.txt"); NotifyIcon bandeja=new NotifyIcon(); MenuItem mLiga; System.Windows.Forms.Timer relogio=new System.Windows.Forms.Timer();
  Janela(){
    SuspendLayout(); AutoScaleDimensions=new SizeF(96,96); AutoScaleMode=AutoScaleMode.Dpi;
    Text="Tela na TV"; ClientSize=new Size(340,436); FormBorderStyle=FormBorderStyle.FixedSingle; MaximizeBox=false; StartPosition=FormStartPosition.CenterScreen; BackColor=Fundo; ForeColor=Claro; Font=new Font("Segoe UI",10f);
    tv.SetBounds(110,24,120,96); tv.Paint+=delegate(object s,PaintEventArgs e){ Desenhar(e.Graphics,tv.ClientSize.Width,tv.ClientSize.Height,Cor()); };
    titulo.SetBounds(10,130,320,40); titulo.TextAlign=ContentAlignment.MiddleCenter; titulo.Font=new Font("Segoe UI Semibold",18f);
    detalhe.SetBounds(24,172,292,58); detalhe.TextAlign=ContentAlignment.TopCenter; detalhe.ForeColor=Suave;
    botao.SetBounds(40,246,260,56); botao.FlatStyle=FlatStyle.Flat; botao.FlatAppearance.BorderSize=0; botao.Font=new Font("Segoe UI Semibold",13f); botao.Cursor=Cursors.Hand; botao.Click+=delegate{ Alternar(); };
    monitor.SetBounds(40,318,260,30); monitor.DropDownStyle=ComboBoxStyle.DropDownList; monitor.FlatStyle=FlatStyle.Flat; monitor.BackColor=Color.FromArgb(44,48,57); monitor.ForeColor=Claro; monitor.AccessibleName="Monitor a transmitir";
    var telas=Screen.AllScreens; Array.Sort(telas,delegate(Screen a,Screen b){ return string.CompareOrdinal(a.DeviceName,b.DeviceName); });
    for(int i=0;i<telas.Length;i++) monitor.Items.Add("Transmitir o monitor "+(i+1)+(telas[i].Primary?" (principal)":""));
    int esc=Array.FindIndex(telas,delegate(Screen x){ return x.Primary; }), lido; try{ if(int.TryParse(File.ReadAllText(arqMonitor),out lido)&&lido>=0&&lido<telas.Length) esc=lido; }catch(IOException){} monitor.SelectedIndex=esc;
    monitor.SelectedIndexChanged+=delegate{ try{ File.WriteAllText(arqMonitor,monitor.SelectedIndex.ToString()); }catch(IOException){} };
    cinema.SetBounds(40,360,270,58); cinema.CheckAlign=ContentAlignment.TopLeft; cinema.TextAlign=ContentAlignment.TopLeft; cinema.ForeColor=Claro; cinema.Checked=File.Exists(arqCinema);
    cinema.CheckedChanged+=delegate{ try{ if(cinema.Checked) File.WriteAllText(arqCinema,"1"); else File.Delete(arqCinema); }catch(IOException){} };
    Controls.AddRange(new Control[]{tv,titulo,detalhe,botao,monitor,cinema}); AcceptButton=botao; ResumeLayout(false);
    mLiga=new MenuItem("Ligar",delegate{ Alternar(); });
    bandeja.ContextMenu=new ContextMenu(new MenuItem[]{new MenuItem("Abrir",delegate{ Mostrar(); }),mLiga,new MenuItem("Sair",delegate{ sair=true; Close(); })});
    bandeja.MouseClick+=delegate(object s,MouseEventArgs e){ if(e.Button==MouseButtons.Left) Mostrar(); }; bandeja.Visible=true;
    relogio.Interval=1000; relogio.Tick+=delegate{ if(est==Est.Ligada) detalhe.Text=TextoLigada(); }; relogio.Start();
    Mudar(Est.Desligada,null);
  }
  Color Cor(){ return est==Est.Ligada?Color.FromArgb(46,204,113):est==Est.Erro?Color.FromArgb(240,90,80):est==Est.Desligada?Color.FromArgb(120,127,140):Color.FromArgb(245,180,50); }
  static void Desenhar(Graphics g,int w,int h,Color c){
    g.SmoothingMode=SmoothingMode.AntiAlias; float e=w*0.07f;
    using(var p=new Pen(c,e)){ p.LineJoin=LineJoin.Round; p.StartCap=p.EndCap=LineCap.Round; g.DrawRectangle(p,e,e,w-2*e,h*0.70f); g.DrawLine(p,w*0.3f,h-e,w*0.7f,h-e); }
    float d=h*0.28f; using(var b=new SolidBrush(c)) g.FillEllipse(b,(w-d)/2,e+h*0.35f-d/2,d,d); }
  void TrocarIcone(){ using(var b=new Bitmap(32,32)){ using(var g=Graphics.FromImage(b)) Desenhar(g,32,30,Cor()); IntPtr h=b.GetHicon(); Icon novo; using(var t=Icon.FromHandle(h)) novo=(Icon)t.Clone(); bandeja.Icon=novo; Icon=novo; alcas.Add(h); if(alcas.Count>4){ DestroyIcon(alcas[0]); alcas.RemoveAt(0);} } }
  System.Collections.Generic.List<IntPtr> alcas=new System.Collections.Generic.List<IntPtr>();
  string TextoLigada(){ var t=DateTime.Now-desde; return (cinema.Checked?"Modo cinema. ":"")+"O monitor "+(monitor.SelectedIndex+1)+" e o som do PC estão na TV há "+(t.TotalMinutes<1?((int)t.TotalSeconds)+" s":t.TotalHours<1?((int)t.TotalMinutes)+" min":((int)t.TotalHours)+" h "+t.Minutes+" min")+"."; }
  void Mudar(Est novo,string texto){
    est=novo; if(novo==Est.Ligada) desde=DateTime.Now;
    titulo.Text=novo==Est.Ligada?"Ligada":novo==Est.Ligando?"Ligando...":novo==Est.Desligando?"Desligando...":novo==Est.Erro?"Não está transmitindo":"Desligada";
    titulo.ForeColor=novo==Est.Desligada?Claro:Cor();
    detalhe.Text=novo==Est.Ligada?TextoLigada():!string.IsNullOrEmpty(texto)?texto:novo==Est.Desligada?"Nada do PC está aparecendo na TV.":novo==Est.Ligando?"Leva uns 10 segundos.":"";
    botao.Text=novo==Est.Ligada?"Desligar":novo==Est.Ligando?"Cancelar":novo==Est.Desligando?"Aguarde":novo==Est.Erro?"Tentar de novo":"Ligar"; botao.Enabled=novo!=Est.Desligando;
    bool parar=novo==Est.Ligada||novo==Est.Ligando||novo==Est.Desligando; botao.BackColor=parar?Color.FromArgb(62,67,78):Color.FromArgb(39,174,96); botao.ForeColor=Color.White;
    monitor.Enabled=!parar; cinema.AutoCheck=!parar; cinema.ForeColor=parar?Suave:Claro; cinema.Text=parar?"Modo cinema "+(cinema.Checked?"ligado":"desligado")+"\n(desligue a transmissão para mudar)":"Modo cinema: mais suave em filmes,\nmenos fluido no uso normal"; mLiga.Text=botao.Text; mLiga.Enabled=botao.Enabled; bandeja.Text="Tela na TV: "+titulo.Text; TrocarIcone(); tv.Invalidate();
    if(!Visible && IsHandleCreated){ if(novo==Est.Erro) bandeja.ShowBalloonTip(5000,"Transmissão parou",texto??"",ToolTipIcon.Warning); else if(novo==Est.Ligada||novo==Est.Desligada) bandeja.ShowBalloonTip(3000,"Tela na TV","Transmissão "+titulo.Text.ToLower()+".",ToolTipIcon.Info); }
  }
  void Alternar(){ if(est==Est.Ligada||est==Est.Ligando) Desligar(); else if(est!=Est.Desligando) Ligar(); }
  void Ligar(){
    string dir=AppDomain.CurrentDomain.BaseDirectory, py=AcharPython(); Mudar(Est.Ligando,null); ultimoErro=null;
    if(py==null){ Mudar(Est.Erro,"Falta o Python 3. Rode o Instalar.cmd de novo."); return; }
    try{
      var i=new ProcessStartInfo(py,"-u \""+Path.Combine(dir,"transmitir.py")+"\" --monitor "+monitor.SelectedIndex+(cinema.Checked?" --cinema":"")+Opcoes()); i.UseShellExecute=false; i.CreateNoWindow=true; i.RedirectStandardInput=i.RedirectStandardOutput=true; i.StandardOutputEncoding=Encoding.UTF8; i.EnvironmentVariables["PYTHONIOENCODING"]="utf-8";
      var p=new Process(); p.StartInfo=i; p.EnableRaisingEvents=true;
      p.OutputDataReceived+=delegate(object s,DataReceivedEventArgs e){ if(e.Data!=null&&e.Data.StartsWith("ESTADO|")) NaTela(delegate{ if(p==proc) Receber(e.Data.Split(new[]{'|'},3)); }); };
      p.Exited+=delegate{ Thread.Sleep(300); NaTela(delegate{ if(p==proc) Terminou(); }); };
      proc=p; p.Start(); p.BeginOutputReadLine();
    }catch(Exception e){ proc=null; Mudar(Est.Erro,"Não consegui iniciar: "+e.Message); }
  }
  // Primeira linha de opcoes.txt que nao comeca com #: opcoes extras para o transmitir.py, como --tv "Sala"
  string Opcoes(){ try{ foreach(string l in File.ReadAllLines(arqOpcoes)){ string t=l.Trim(); if(t!=""&&!t.StartsWith("#")) return " "+t; } }catch(IOException){} return ""; }
  static string AcharPython(){
    var pastas=new System.Collections.Generic.List<string>(); string melhor=null; int maior=0;
    foreach(string b in new[]{Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),@"Programs\Python"),Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles)})
      if(Directory.Exists(b)) pastas.AddRange(Directory.GetDirectories(b,"Python3*"));
    foreach(string p in pastas){ int v; string e=Path.Combine(p,"python.exe"); if(File.Exists(e)&&int.TryParse(Path.GetFileName(p).Substring(6),out v)&&v>maior){ maior=v; melhor=e; } }
    if(melhor!=null) return melhor;
    foreach(string p in (Environment.GetEnvironmentVariable("PATH")??"").Split(';')){ try{ string e=Path.Combine(p.Trim(),"python.exe"); if(p.Trim()!=""&&p.IndexOf("WindowsApps",StringComparison.OrdinalIgnoreCase)<0&&File.Exists(e)) return e; }catch(ArgumentException){} }
    return null; }
  void NaTela(Action a){ try{ if(IsHandleCreated) BeginInvoke(a); }catch(InvalidOperationException){} }
  void Receber(string[] m){ if(m[1]=="erro") ultimoErro=m[2]; else if(est==Est.Ligando&&m[1]=="ligada") Mudar(Est.Ligada,null); else if(est==Est.Ligando&&m[1]=="ligando") detalhe.Text=m[2]; }
  void Terminou(){ bool pedido=est==Est.Desligando; proc=null; if(pedido) Mudar(Est.Desligada,null); else Mudar(Est.Erro,ultimoErro??"A transmissão parou sozinha. Tente de novo."); }
  void Desligar(){ Mudar(Est.Desligando,null); var p=proc; if(p==null){ Mudar(Est.Desligada,null); return; } ThreadPool.QueueUserWorkItem(delegate{ Encerrar(p); }); }
  static void Encerrar(Process p){ try{ p.StandardInput.Close(); if(!p.WaitForExit(9000)) p.Kill(); }catch(Exception){} }
  void Mostrar(){ Show(); WindowState=FormWindowState.Normal; Activate(); }
  protected override void OnFormClosing(FormClosingEventArgs e){
    if(e.CloseReason==CloseReason.UserClosing&&!sair&&proc!=null&&est!=Est.Desligando){ e.Cancel=true; Hide(); if(!avisou){ avisou=true; bandeja.ShowBalloonTip(4000,"A transmissão continua ligada","Para desligar, clique no ícone da TV perto do relógio.",ToolTipIcon.Info);} return; }
    if(proc!=null){ var p=proc; proc=null; Hide(); Encerrar(p); } bandeja.Visible=false; base.OnFormClosing(e); }
  [STAThread] static void Main(){
    bool nova; using(var sinal=new EventWaitHandle(false,EventResetMode.AutoReset,"TelaNaTV-abrir",out nova)){ if(!nova){ sinal.Set(); return; }
      SetProcessDPIAware(); Application.EnableVisualStyles(); Application.SetCompatibleTextRenderingDefault(false); var j=new Janela();
      ThreadPool.RegisterWaitForSingleObject(sinal,delegate{ j.NaTela(j.Mostrar); },null,-1,false); Application.Run(j); } }
}
