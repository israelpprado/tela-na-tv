# Tela na TV

Mostra a tela e o som do PC na TV pela rede de casa, sem cabo HDMI e sem comprar nada. Usa DLNA, que muitas TVs já têm de fábrica.

A imagem vai em 1080p a 60 quadros por segundo. Há um atraso de alguns segundos, então serve para filmes, vídeos e fotos, e não para jogar ou usar o mouse olhando para a TV.

## O que precisa

- Windows 10 ou 11.
- TV com DLNA, na mesma rede do PC. TVs que só têm Google Cast, AirPlay ou Miracast não funcionam.
- Placa de vídeo NVIDIA, AMD ou Intel. Sem uma compatível, o processador faz o trabalho, com mais esforço.
- PC ligado no roteador por cabo, de preferência.

O instalador baixa o Python 3.12 e o ffmpeg pelo winget, se faltarem.

## Instalar com o Claude Code

Abra o Claude Code em uma pasta vazia, preencha os espaços e cole:

```text
Quero transmitir a tela e o som do meu PC para a minha TV usando este projeto:
https://github.com/israelpprado/tela-na-tv

Clone o repositório, leia o CLAUDE.md dele e siga a seção "Instalação guiada" até a
imagem e o som aparecerem na TV. Faça os passos por mim e me pergunte só o que
você não conseguir descobrir sozinho.

Meus dados (se eu deixar em branco, descubra ou me pergunte):
- Marca e modelo da TV:
- IP da TV, se eu souber:
- Placa de vídeo do PC:
- PC na rede por cabo ou Wi-Fi:
- TV na rede por cabo ou Wi-Fi:
- Monitor que quero transmitir (1, 2...):
- Uso principal (filmes, vídeos, fotos...):
```

## Instalar sem o Claude Code

1. Baixe o projeto (Code > Download ZIP) e extraia em uma pasta definitiva.
2. Abra o `Instalar.cmd`. Ele cria o atalho "Transmitir tela para a TV" na área de trabalho.
3. Ligue a TV, abra o atalho e clique em Ligar.
4. Se o Windows perguntar sobre o firewall, permita o Python em redes privadas. Sem isso a TV não consegue buscar a imagem.

## Ajustes

O arquivo `opcoes.txt`, criado na instalação, tem uma linha de opções e exemplos prontos.

| Situação | Opção |
|---|---|
| O programa achou mais de um aparelho | `--tv "parte do nome"` ou `--tv 192.168.0.50` |
| A TV recebe o pedido, mas não toca | `--formato h264 --mbps 20` |
| Trava ou fica parando | `--mbps 15` |
| Som adiantado ou atrasado | `--atraso-som 0.2` (atrasa) ou `--atraso-som -0.2` (adianta) |

O "Modo cinema" envia 23,976 quadros por segundo, a cadência dos filmes. Movimentos lentos ficam mais suaves em filmes, e o uso normal fica menos fluido.

## Limites

- Vídeos protegidos (Netflix, HBO Max e parecidos) podem aparecer pretos. O projeto não contorna essa proteção.
- A transmissão não é criptografada, mas só a TV escolhida e o próprio PC conseguem acessá-la. Use em rede de confiança.
- A versão original é usada em uma TV Philips 4K com placa NVIDIA. Esta, adaptada para qualquer TV, só foi testada com uma TV simulada. Placas AMD e Intel têm suporte no código, mas nunca foram testadas.
