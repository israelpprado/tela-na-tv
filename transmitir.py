"""Transmite a tela e o som do PC para uma TV por DLNA. Usado pelo TelaNaTV.exe: informa a situacao em linhas ESTADO e para quando a entrada padrao fecha."""
import argparse, collections, ctypes, html, os, re, select, shutil, socket, subprocess, sys, threading, time, urllib.error, urllib.request
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urljoin, urlparse
AQUI = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("--monitor", type=int, default=0)
ap.add_argument("--fps", type=int, default=60)
ap.add_argument("--cinema", action="store_true", help="23,976 quadros por segundo, a cadencia dos filmes")
ap.add_argument("--formato", choices=("h264", "hevc"), default="hevc")
ap.add_argument("--mbps", type=int, default=40, help="pico de qualidade")
ap.add_argument("--atraso-som", type=float, default=0.0, help="segundos; negativo adianta o som")
ap.add_argument("--tv", default="", help="IP ou parte do nome da TV; vazio usa a unica que achar")
ap.add_argument("--codificador", default="", help="por exemplo hevc_nvenc, h264_amf, h264_qsv ou libx264; vazio escolhe sozinho")
ap.add_argument("--listar", action="store_true", help="mostra as TVs da rede e sai")
ap.add_argument("--so-servidor", action="store_true", help="para testes: nao usa a TV, so o proprio PC acessa")
ap.add_argument("--gravar", type=int, default=0, metavar="SEGUNDOS", help="para testes: grava teste.ts sem usar a TV e sai")
ap.add_argument("--reserva", type=float, default=6, help="segundos de video guardados antes de mandar para a TV")
ap.add_argument("--preset", default="p6")
ap.add_argument("--porta", type=int, default=8099)
A = ap.parse_args(); A.so_servidor = A.so_servidor or A.gravar > 0
PORTA, OCULTO, PRIORIDADE = A.porta, 0x08000000, 0x8000
DLNA = "DLNA.ORG_OP=00;DLNA.ORG_CI=1;DLNA.ORG_FLAGS=01700000000000000000000000000000"

PARAR = threading.Event()
def desligar_se_ligado(eu):
    """Se ja houver uma transmissao, manda parar e devolve True."""
    try:
        r = urllib.request.Request(f"http://{eu}:{PORTA}/parar", b"", method="POST")
        urllib.request.urlopen(r, timeout=5).read(); return True
    except OSError: return False

def estado(nome, texto=""): print(f"ESTADO|{nome}|{texto}", flush=True)
class Falha(Exception): pass

def locais():
    """Enderecos deste PC na rede."""
    return [i for i in socket.gethostbyname_ex(socket.gethostname())[2] if not i.startswith(("127.", "169.254."))]

def ip_local(destino):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect((destino, 9)); ip = s.getsockname()[0]; s.close(); return ip

class TV:
    def __init__(self, nome, ip, controle, servico): self.nome, self.ip, self.controle, self.servico = nome, ip, controle, servico

def ler_tv(url, ip):
    """Le a descricao do aparelho e devolve uma TV, ou None se ele nao aceitar video por DLNA."""
    if urlparse(url).hostname != ip: return None
    try: r = ET.fromstring(urllib.request.urlopen(url, timeout=3).read(1 << 20))
    except (OSError, ValueError, ET.ParseError): return None
    n = {"d": "urn:schemas-upnp-org:device-1-0"}
    for s in r.iterfind(".//d:service", n):
        tipo = s.findtext("d:serviceType", "", n).strip()
        if ":service:AVTransport:" in tipo:
            c = urljoin(r.findtext("d:URLBase", "", n).strip() or url, s.findtext("d:controlURL", "", n).strip())
            if urlparse(c).hostname == ip: return TV((r.findtext(".//d:friendlyName", "", n) or ip).strip(), ip, c, tipo)
    return None

def procurar(espera=5):
    """Pergunta na rede (SSDP) quais aparelhos tocam video e devolve a lista."""
    ss, eus = [], locais()
    for ip in eus:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try: s.bind((ip, 0)); s.setblocking(False); ss.append(s)
        except OSError: s.close()
    vistos, tvs, fim, envio = set(), {}, time.time() + espera, 0
    while time.time() < fim and ss and not PARAR.is_set():
        if time.time() > envio:
            envio = time.time() + 1.5
            for s in ss:
                for alvo in ("urn:schemas-upnp-org:device:MediaRenderer:1", "ssdp:all"):
                    try: s.sendto(f'M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: "ssdp:discover"\r\nMX: 2\r\nST: {alvo}\r\n\r\n'.encode(), ("239.255.255.250", 1900))
                    except OSError: pass
        for s in select.select(ss, [], [], 0.2)[0]:
            try: d, (ip, _) = s.recvfrom(4096)
            except OSError: continue
            m = re.search(rb"(?im)^location:\s*(\S+)", d); url = m and m[1].decode("latin-1")
            if not url or url in vistos or ip in eus: continue
            vistos.add(url); t = ler_tv(url, ip)
            if t and ip not in tvs: tvs[ip] = t; print("achei:", t.nome, ip, flush=True)
            if t and A.tv and (A.tv == ip or A.tv.lower() in t.nome.lower()): fim = 0
    for s in ss: s.close()
    return list(tvs.values())

def achar_tv():
    tvs = procurar()
    if A.tv:
        tvs = [t for t in tvs if A.tv == t.ip or A.tv.lower() in t.nome.lower()]
        if not tvs: raise Falha(f"Não achei a TV {A.tv}. Confira se ela está ligada e na mesma rede.")
    if not tvs: raise Falha("Não achei nenhuma TV. Confira se ela está ligada e na mesma rede.")
    if len(tvs) > 1: raise Falha("Achei " + " e ".join(t.nome for t in tvs[:3]) + ". Escolha uma em opcoes.txt.")
    return tvs[0]

def achar_codificador():
    """Usa a placa de video (NVIDIA, AMD ou Intel) e, sem ela, o processador."""
    if not shutil.which("ffmpeg"): raise Falha("Falta o ffmpeg. Rode o Instalar.cmd de novo.")
    marcas = ("nvenc", "amf", "qsv")
    for c in [f"hevc_{m}" for m in marcas if A.formato == "hevc"] + [f"h264_{m}" for m in marcas] + ["libx264"]:
        if A.codificador and c != A.codificador: continue
        r = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:s=1920x1080:r=60,format=nv12", "-frames:v", "5", "-c:v", c, "-f", "null", "-"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=OCULTO)
        if r.returncode == 0: print("codificador:", c, flush=True); return c
    raise Falha("Nenhum codificador de vídeo funcionou neste PC.")

def opcoes_video(c):
    m = A.mbps
    if c.endswith("nvenc"):
        return ["-c:v", c, "-profile:v", "main" if c.startswith("hevc") else "high", *(["-b_ref_mode", "middle"] if c.startswith("hevc") else []), "-cq", "17", "-preset", A.preset, "-tune", "hq",
            "-spatial-aq", "1", "-temporal-aq", "1", "-rc-lookahead", "20", "-bf", "2", "-rc", "vbr", "-b:v", "0"]
    if c.endswith("amf"): return ["-c:v", c, "-quality", "quality", "-rc", "vbr_peak", "-b:v", f"{m * 2 // 3}M"]
    if c.endswith("qsv"): return ["-c:v", c, "-preset", "medium", "-b:v", f"{m * 2 // 3}M"]
    return ["-c:v", "libx264", "-preset", "veryfast", "-profile:v", "high", "-crf", "19", "-bf", "2", "-sc_threshold", "0"]

def soap(tv, acao, corpo="", espera=10):
    x = ('<?xml version="1.0" encoding="utf-8"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">'
         f'<s:Body><u:{acao} xmlns:u="{tv.servico}"><InstanceID>0</InstanceID>{corpo}</u:{acao}></s:Body></s:Envelope>')
    r = urllib.request.Request(tv.controle, x.encode(), {"Content-Type": 'text/xml; charset="utf-8"', "SOAPACTION": f'"{tv.servico}#{acao}"'})
    try: return urllib.request.urlopen(r, timeout=espera).read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e: raise RuntimeError(f"{acao}: {e.code} {e.read().decode('utf-8', 'replace')}")

def pulso():
    """Um ponto de 1 pixel no canto da tela muda de tom 20 vezes por segundo. Sem isso, com a tela parada
    (filme pausado) nao haveria imagem nova para capturar e a TV ficaria sem video."""
    import tkinter as tk
    from ctypes import wintypes as W
    U = ctypes.windll.user32; ctypes.windll.shcore.SetProcessDpiAwareness(2)
    class MI(ctypes.Structure): _fields_ = [("size", W.DWORD), ("area", W.RECT), ("util", W.RECT), ("flags", W.DWORD), ("nome", W.WCHAR * 32)]
    ms = []; T = ctypes.WINFUNCTYPE(W.BOOL, W.HMONITOR, W.HDC, ctypes.POINTER(W.RECT), W.LPARAM)
    def cb(h, *_): i = MI(); i.size = ctypes.sizeof(i); U.GetMonitorInfoW(W.HMONITOR(h), ctypes.byref(i)); ms.append((i.nome, i.area.right, i.area.bottom)); return True
    U.EnumDisplayMonitors(None, None, T(cb), 0); ms.sort(); _, x, y = ms[min(A.monitor, len(ms) - 1)]
    r = tk.Tk(); r.withdraw(); r.overrideredirect(True); r.geometry(f"1x1+{x - 1}+{y - 1}"); r.config(bg="#000000"); r.update_idletasks()
    h = U.GetAncestor(r.winfo_id(), 2); U.SetWindowLongW(h, -20, U.GetWindowLongW(h, -20) | 0x080800A8)  # sem foco, sem clique, sempre no topo
    U.SetLayeredWindowAttributes(h, 0, 255, 2); r.deiconify(); r.attributes("-topmost", True); n = 0
    def muda():
        nonlocal n
        if PARAR.is_set(): r.destroy(); return
        n += 1; r.config(bg="#0a0a0a" if n % 2 else "#000000")
        if n % 40 == 0: r.attributes("-topmost", True)
        r.after(50, muda)
    muda(); r.mainloop()

class Fonte:
    """Captura uma vez so e guarda os ultimos segundos. Assim uma oscilacao do Wi-Fi nao trava a captura,
    e a TV recebe de saida alguns segundos de reserva."""
    def __init__(self):
        self.gops, self.novo, self.prox, self.si, self.procs, self.cod = collections.deque(), threading.Condition(), 0, {}, [], ""
    def comando(self, t0):
        # Captura quando a imagem muda (dup_frames=0), nao por relogio: o relogio do ffmpeg no Windows varia ate 15 ms
        # e fazia cenas com movimento tremerem. framerate=1000 evita as esperas dele. Depois "fps" monta a cadencia fixa.
        f = A.fps
        tempo = f"setpts=if(eq(N\\,0)\\,st(0\\,(RTCTIME-{t0})/1000000/TB-PTS)\\,ld(0))+PTS,fps={f}"
        taxa, gop, cadencia = str(f), str(f), ""
        if A.cinema:
            # O filme chega com cada imagem repetida 2 ou 3 vezes. mpdecimate tira as repeticoes (deixa passar 1 em 5
            # com a tela parada) e o setpts poe uma imagem por quadro de 23,976, corrigindo so desvios acima de 0,7 quadro.
            taxa, gop = "24000/1001", "24"
            cadencia = (",mpdecimate=max=4:hi=128:lo=64:frac=0.02,setpts=st(2\\,T*24000/1001)*0+st(3\\,ld(2)-ld(1)-1)*0"
                        "+st(1\\,if(eq(N\\,0)+gt(abs(ld(3))\\,6)\\,round(ld(2))\\,ld(1)+1+gt(ld(3)\\,0.7)-lt(ld(3)\\,-0.7)))*1001/24000/TB")
        return ["ffmpeg", "-hide_banner", "-loglevel", "warning", "-thread_queue_size", "64", "-f", "lavfi", "-i", f"ddagrab=output_idx={A.monitor}:framerate=1000:dup_frames=0",
            "-thread_queue_size", "512", "-itsoffset", str(A.atraso_som), "-f", "s16le", "-ar", "48000", "-ac", "2", "-i", "pipe:0", "-map", "0:v", "-map", "1:a",
            # converte as cores para BT.709, o padrao que a TV espera em Full HD
            "-vf", tempo + ",hwdownload,format=bgra,scale=w=min(1920\\,iw):h=-2:out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_inp:threads=6,format=nv12" + cadencia,
            "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
            "-r", taxa, "-fps_mode:v", "cfr", *opcoes_video(self.cod), "-g", gop, "-maxrate", f"{A.mbps}M", "-bufsize", f"{A.mbps}M",
            "-c:a", "ac3", "-b:a", "640k", "-f", "mpegts", "-flush_packets", "1", "pipe:1"]
    def rodar(self):
        while not PARAR.is_set():
            t0 = int(time.time() * 1e6)  # instante zero comum a tela e som
            som = subprocess.Popen([os.path.join(AQUI, "som.exe"), str(os.getpid()), str(t0)], stdout=subprocess.PIPE, creationflags=OCULTO | PRIORIDADE)
            ff = subprocess.Popen(self.comando(t0), stdin=som.stdout, stdout=subprocess.PIPE, creationflags=OCULTO | PRIORIDADE)
            som.stdout.close(); self.procs = [ff, som]; resto = b""
            while not PARAR.is_set() and (b := ff.stdout.read1(1 << 18)):
                b = resto + b; fim = len(b) - len(b) % 188; resto = b[fim:]
                with self.novo: self.guardar(b[:fim]); self.novo.notify_all()
            ff.kill(); som.kill(); ff.wait()
            if not PARAR.wait(0.5): print("captura reiniciada", flush=True)
    def guardar(self, b):
        ini = 0
        for i in range(0, len(b), 188):
            pid = (b[i + 1] & 31) << 8 | b[i + 2]
            if pid in (0, 0x1000): self.si[pid] = b[i:i + 188]
            elif pid == 0x100 and b[i + 1] & 0x40 and b[i + 3] & 0x20 and b[i + 4] and b[i + 5] & 0x40:  # comeco de um quadro completo
                if self.gops: self.gops[-1][1].extend(b[ini:i])
                ini = i; self.gops.append((self.prox, bytearray(b"".join(self.si.values())), time.time())); self.prox += 1
                while len(self.gops) > A.reserva + 30: self.gops.popleft()
        if self.gops: self.gops[-1][1].extend(b[ini:])
    def pronta(self): return bool(self.gops) and time.time() - self.gops[0][2] >= A.reserva
    def ler(self, eh_tv):
        with self.novo:
            if not self.novo.wait_for(lambda: self.gops, 10): return
            n = next((g[0] for g in reversed(self.gops) if time.time() - g[2] >= A.reserva), self.gops[0][0]); pos = 0
        while not PARAR.is_set():
            with self.novo:
                def falta():
                    nonlocal n, pos
                    if n < self.gops[0][0]: n, pos = self.gops[0][0], 0; print("TV atrasou demais, pulando", flush=True)
                    if n < self.gops[-1][0] and pos >= len(self.gops[n - self.gops[0][0]][1]): n += 1; pos = 0
                    return pos < len(self.gops[n - self.gops[0][0]][1])
                if not self.novo.wait_for(falta, 10): return
                if eh_tv: H.gop = n
                d = bytes(self.gops[n - self.gops[0][0]][1][pos:pos + (1 << 18)]); pos += len(d)
            yield d
F = Fonte()
def registrar():
    """ultima.log: por segundo, peso do video e quantos segundos de video ainda faltam ir para a TV."""
    try: arq = open(os.path.join(AQUI, "ultima.log" if not A.so_servidor else "teste.log"), "w", encoding="utf-8", buffering=1)
    except OSError: return
    print(time.strftime("%d/%m/%Y %H:%M:%S"), F.cod + (" cinema" if A.cinema else ""), f"{A.mbps} Mbps", "hora;Mbps;falta_enviar_s", sep="\n", file=arq)
    while not PARAR.wait(1):
        with F.novo:
            if len(F.gops) < 2: continue
            g = F.gops[-2]; falta = (F.gops[-1][0] - H.gop) if H.gop is not None else -1
        print(f"{time.strftime('%H:%M:%S')};{len(g[1]) * 8 / 1e6 / max(F.gops[-1][2] - g[2], .01):.1f};{falta}", file=arq)
class H(BaseHTTPRequestHandler):
    permitidos, eu, ativos, ultimo, gop = set(), None, 0, 0.0, None
    timeout = 15
    def do_POST(self):
        if self.client_address[0] != self.eu or self.path != "/parar": return self.send_error(403)
        self.send_response(200); self.send_header("Content-Length", "0"); self.end_headers(); PARAR.set()
    def log_message(self, f, *a): print(time.strftime("%H:%M:%S"), self.client_address[0], f % a, flush=True)
    def cab(self):
        if self.client_address[0] not in self.permitidos or self.path != "/tela.ts":
            self.send_error(403); return False
        self.send_response(200)
        for k, v in (("Content-Type", "video/mpeg"), ("contentFeatures.dlna.org", DLNA), ("transferMode.dlna.org", "Streaming"), ("Connection", "close")): self.send_header(k, v)
        self.end_headers(); return True
    def do_HEAD(self): self.cab()
    def do_GET(self):
        if not self.cab(): return
        H.ativos += 1; total = 0
        try:
            for b in F.ler(self.client_address[0] != self.eu): self.wfile.write(b); total += len(b)
        except OSError: pass
        finally: H.ativos -= 1; H.ultimo = time.time(); print(f"conexao encerrada, {total/1e6:.1f} MB", flush=True)
def vigiar_entrada():
    sys.stdin.read(); PARAR.set()

def gravar():
    """Grava alguns segundos do que iria para a TV em teste.ts."""
    limite = time.time() + 25
    while not F.pronta() and time.time() < limite: time.sleep(0.2)
    if not F.pronta(): PARAR.set(); [p.kill() for p in F.procs]; raise Falha("Não consegui capturar a tela do PC.")
    fim, total = time.time() + A.gravar, 0
    with open(os.path.join(AQUI, "teste.ts"), "wb") as arq:
        for b in F.ler(False):
            arq.write(b); total += len(b)
            if time.time() > fim: break
    print(f"teste.ts gravado: {total / 1e6:.1f} MB", flush=True); PARAR.set()

def main():
    if not (A.listar or A.gravar): threading.Thread(target=vigiar_entrada, daemon=True).start()
    if A.listar: print("\n".join(f"{t.nome} ({t.ip})" for t in procurar()) or "Nenhuma TV encontrada."); return
    F.cod = achar_codificador()
    if A.so_servidor: tv = None; eu = (locais() or ["127.0.0.1"])[0]
    else: estado("ligando", "Procurando a TV..."); tv = achar_tv(); eu = ip_local(tv.ip)
    if PARAR.is_set(): return
    if desligar_se_ligado(eu): time.sleep(3)
    H.eu = eu; H.permitidos = {tv.ip, eu} if tv else {eu}; ThreadingHTTPServer.allow_reuse_address = False
    srv = ThreadingHTTPServer((eu, PORTA), H); srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    threading.Thread(target=pulso, daemon=True).start(); threading.Thread(target=F.rodar, daemon=True).start(); threading.Thread(target=registrar, daemon=True).start()
    url = f"http://{eu}:{PORTA}/tela.ts"
    if A.gravar: gravar()
    if A.so_servidor: PARAR.wait(); [p.kill() for p in F.procs]; return
    estado("ligando", "Preparando a imagem...")
    limite = time.time() + 25
    while not F.pronta():
        if PARAR.wait(0.2): [p.kill() for p in F.procs]; return
        if time.time() > limite: raise Falha("Não consegui capturar a tela do PC. Tente de novo.")
    estado("ligando", "Conectando com a TV...")
    didl = ('<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/">'
            '<item id="1" parentID="0" restricted="1"><dc:title>Tela do PC</dc:title><upnp:class>object.item.videoItem</upnp:class>'
            f'<res protocolInfo="http-get:*:video/mpeg:{DLNA}">{url}</res></item></DIDL-Lite>')
    try:
        soap(tv, "SetAVTransportURI", f"<CurrentURI>{url}</CurrentURI><CurrentURIMetaData>{html.escape(didl)}</CurrentURIMetaData>")
        soap(tv, "Play", "<Speed>1</Speed>")
        inicio = visto = time.time(); H.ultimo = inicio; ligada = False
        while not PARAR.wait(1):
            agora = time.time(); s = None
            try:
                s = re.search(r"<CurrentTransportState>(.*?)<", soap(tv, "GetTransportInfo", espera=3)); s = s and s[1]; visto = time.time()
            except (OSError, RuntimeError): pass
            if s == "PLAYING" and H.ativos and not ligada: ligada = True; estado("ligada")
            if agora - visto > 12: raise Falha("A TV parou de responder. Ela foi desligada ou saiu da rede.")
            if not ligada and agora - inicio > 40: raise Falha("A TV recebeu o pedido, mas não começou a tocar. Tente de novo.")
            if ligada and not H.ativos and agora - H.ultimo > 6: raise Falha("A TV parou de receber a tela. Ela foi desligada ou parada pelo controle.")
    finally:
        PARAR.set(); [p.kill() for p in F.procs]
        try: soap(tv, "Stop", espera=3)
        except (OSError, RuntimeError): pass
try:
    main(); estado("desligada")
except Falha as e: estado("erro", e)
except (OSError, RuntimeError) as e: print(e, flush=True); estado("erro", "Não consegui transmitir para a TV. Tente de novo.")
