# Tela na TV: guia para o Claude Code

Aplicativo para Windows que captura a tela e o som do PC e envia para uma TV por DLNA. Responda em português do Brasil, em linguagem simples, e faça os passos no lugar da pessoa sempre que possível.

## Arquivos
- `TelaNaTV.cs`: janela (WinForms). É compilada com o csc do .NET Framework 4, então só aceita sintaxe de C# 5. Salve em UTF-8 com BOM.
- `transmitir.py`: acha a TV, captura com ffmpeg (`ddagrab`), serve o vídeo em HTTP na porta 8099 e manda a TV tocar. Informa a situação em linhas `ESTADO|nome|texto` e para quando a entrada padrão fecha.
- `som.cs`: captura o som do PC (WASAPI loopback) no mesmo relógio do vídeo.
- `compilar.ps1`: gera `som.exe`, `TelaNaTV.exe` e o ícone. Feche o aplicativo antes.
- `instalar.ps1`: instala o que faltar, compila e cria o atalho.
- `opcoes.txt`: opções desta casa. Não vai para o git.

## Instalação guiada
1. Veja os dados que a pessoa preencheu. Descubra o resto no PC: `Get-CimInstance Win32_VideoController` (placa), `Get-NetAdapter` (cabo ou Wi-Fi) e os monitores.
2. Confirme com a pessoa que a pasta atual é definitiva, porque o atalho aponta para ela.
3. Rode `powershell -NoProfile -ExecutionPolicy Bypass -File instalar.ps1`. Ele pode instalar o Python 3.12 e o ffmpeg pelo winget; avise antes.
4. Com a TV ligada, rode `python -u transmitir.py --listar`. Use o Python de `%LOCALAPPDATA%\Programs\Python` se `python` abrir a loja da Microsoft.
   - Nenhuma TV: confira se estão na mesma rede (rede de convidados e VPN atrapalham), se a rede do Windows está como Particular e se o DLNA está ligado no menu da TV. O nome do recurso muda por marca; procure o manual do modelo informado.
   - Mais de uma: grave `--tv "parte do nome"` em `opcoes.txt`.
   - Se o modelo não tiver DLNA para receber vídeo, diga isso com franqueza e pare.
5. Teste sem a TV: `python -u transmitir.py --gravar 8` grava `teste.ts` com o que iria para ela. Confira com `ffprobe` se há vídeo e som. A saída mostra o codificador escolhido. Apague o arquivo depois, porque ele mostra a tela da pessoa.
6. Peça para a pessoa abrir o atalho e clicar em Ligar. Se o Windows perguntar sobre o firewall, ela deve permitir o Python em redes privadas.
7. Pergunte o que ela vê e ouve na TV. A janela só mostra "Ligada" quando a TV informa que está tocando, mas isso não garante imagem boa.
8. Ajuste pela tabela abaixo e registre em `opcoes.txt` o que funcionou.

## Ajustes
Todas as opções ficam em uma linha só de `opcoes.txt` (as que começam com `#` são ignoradas) e valem na próxima vez que ligar.

| Sintoma | O que tentar |
|---|---|
| "Não começou a tocar" ou tela preta | `--formato h264 --mbps 20`. Depois confira o firewall |
| Trava, para ou "TV atrasou demais" | Baixar `--mbps` para 25, 15 ou 10; aumentar `--reserva` para 10 |
| Perda de qualidade em cenas rápidas | Aumentar `--mbps`, se a rede acompanhar |
| Fala fora da boca | `--atraso-som` em segundos; negativo adianta o som. Mude de 0,1 em 0,1 |
| Processador muito ocupado | Ver o codificador na saída. `libx264` significa que a placa não foi usada: atualize o driver de vídeo ou baixe `--mbps` |
| Erro com placa AMD ou Intel | As opções dessas placas estão em `opcoes_video` e nunca foram testadas. Confira com `ffmpeg -h encoder=NOME` |
| Filme com movimento irregular | Marcar "Modo cinema" na janela |

`ultima.log` tem uma linha por segundo: hora, Mbps e segundos de vídeo que faltam enviar. Se o último número cresce, a rede ou a TV não está acompanhando.

## Cuidados
- Não abra a porta 8099 no roteador nem afrouxe a checagem de endereço em `transmitir.py`: hoje só a TV e o próprio PC acessam a tela.
- Peça confirmação antes de mudar o firewall, drivers ou configurações da rede.
- Não tente contornar a tela preta de vídeos protegidos.
- `--tv` com IP deixa de funcionar se o roteador trocar o endereço da TV. O nome é mais seguro.
