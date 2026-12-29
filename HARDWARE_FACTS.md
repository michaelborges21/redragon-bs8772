# HARDWARE_FACTS.md

Ficha de fatos do kit Redragon BS-8772. Aqui só entra dado com origem: nada de palpite com cara de certeza. As etiquetas estão definidas no [`AGENTS.md`](AGENTS.md#regras-anti-alucinação-inegociáveis).

**Para mudar algo para `[CONFIRMADO]`,** cole a saída real, a data e o comando usado, ou aponte para o arquivo em `fixtures/`.

## 1. Confirmado na caixa

Origem: caixa do produto, conferida pelo Michael. São as especificações impressas, não medições.

### Kit

- `[CONFIRMADO]` Redragon BS-8772: teclado e mouse sem fio 2.4 GHz com um único receptor USB nano.

### Teclado `BK-8772`

- `[CONFIRMADO]` Layout 70%, switch mecânico low-profile silencioso.
- `[CONFIRMADO]` Bateria interna de lítio e cabo USB-C destacável, especificado para carregamento.
- `[CONFIRMADO]` Retroiluminação azul com padrões programados.
- `[CONFIRMADO]` 349 × 103 × 23 mm, 368 g ± 20 g.

### Mouse `BM-2509`

- `[CONFIRMADO]` 2 botões laterais e botão de DPI independente.
- `[CONFIRMADO]` 5 níveis de DPI, máximo de 2400.
- `[CONFIRMADO]` Sem iluminação, alimentado por 1 pilha AA.
- `[CONFIRMADO]` 104 × 71 × 38 mm, 69 g ± 10 g.

## 2. Referências externas (a confirmar na unidade física)

Origem: pesquisa anterior do Michael, sem link registrado. Tudo aqui é `[HIPÓTESE]` até ser conferido no aparelho.

| Item | Valor de referência | Estado |
|---|---|---|
| OEM | Eastern Times Technology Co., Ltd. | `[HIPÓTESE]` |
| Teclado: FCC ID | `TUVET-8652D` (`ET-8652D`) | `[HIPÓTESE]` |
| Teclado: bateria | 1600 mAh | `[HIPÓTESE]` |
| Teclado: rádio | 2408–2474 MHz | `[HIPÓTESE]` |
| Teclado: sleep | cerca de 1 min | `[HIPÓTESE]` |
| Teclado: bateria fraca | LED `M` piscando vermelho lentamente | `[HIPÓTESE]` |
| Teclado: atalhos de luz | `FN + Esc` / `FN + ~` | `[HIPÓTESE]` **contradita pelo manual**: ver a seção 4, Etapa 2 |
| Teclado: reemparelhamento | `ESC + K` (**não executar** sem confirmar no manual físico) | `[HIPÓTESE]` |
| Mouse: FCC ID | `TUVDS-2509G` | `[HIPÓTESE]` |
| Mouse: sensor | PixArt PAW3212 | `[HIPÓTESE]` |
| Mouse: faixa de DPI | 800–2400 | `[HIPÓTESE]` |
| Mouse: polling rate | 125/250 Hz, alternável no hardware | `[HIPÓTESE]` |
| Mouse: sleep | cerca de 8 min | `[HIPÓTESE]` |

## 3. DESCONHECIDOS (proibido chutar)

- `[DESCONHECIDO]` Chip/SoC do receptor, do teclado e do mouse. O receptor se identifica como `MOSART Semi.`; que o chip seja dessa marca é `[HIPÓTESE]`.
- `[DESCONHECIDO]` Se o cabo USB-C do teclado conecta as linhas de dados (`D+`/`D-`) ou só energia.
- `[DESCONHECIDO]` Para que serve o Report ID `0x05` (página `0xF1F2`) e o que significam os bytes dele.
- `[DESCONHECIDO]` Se o firmware expõe bateria, iluminação ou DPI pela interface USB/HID.

## 4. Dados reais do aparelho

Preencha só com saída de comando. Campo vazio é melhor que campo inventado.

Origem das Etapas 0 e 1: relatório do `tools/coletor_bs8772.py`, rodado pelo Michael em 2026-12-28 (kernel `7.0.0-56-generic`). O que vem do descriptor é o que o receptor **declara**, não o que ele de fato envia.

### Etapa 0: receptor USB

| Campo | Valor | Comando | Data |
|---|---|---|---|
| `VID:PID` | `[CONFIRMADO]` `062a:4101` | coletor | 2026-12-28 |
| Fabricante e produto (strings USB) | `[CONFIRMADO]` `MOSART Semi.` / `2.4G Keyboard Mouse` | coletor | 2026-12-28 |
| `bcdDevice`, versão e velocidade | `[CONFIRMADO]` `0101`, USB 1.10, 12 Mbit/s | coletor | 2026-12-28 |
| Interface 0 | `[CONFIRMADO]` `03/01/01`, `usbhid` + `hid-generic`, endpoint `0x81` IN, 8 bytes, 10 ms | coletor | 2026-12-28 |
| Interface 1 | `[CONFIRMADO]` `03/01/02`, `usbhid` + `hid-generic`, endpoint `0x82` IN, 7 bytes, 2 ms | coletor | 2026-12-28 |
| Nós `hidraw` | `[CONFIRMADO]` interface 0 em `hidraw0`, interface 1 em `hidraw1` (o número pode mudar a cada replug) | coletor | 2026-12-28 |

O intervalo do endpoint é o da USB, não o polling rate medido do mouse.


### Etapa 0: cabo USB-C do teclado

| Campo | Valor | Comando | Data |
|---|---|---|---|
| Aparece dispositivo novo ao plugar? | `[CONFIRMADO]` não, em 60 s | coletor | 2026-12-28 |
| `VID:PID` por cabo, se houver | nenhum observado | coletor | 2026-12-28 |

`[HIPÓTESE]` O cabo só leva energia. Falta descartar cabo sem linhas de dados e falha de enumeração com o `sudo dmesg -w`.

### Etapa 1: Report Descriptors

Uma linha por Report ID, copiada do descriptor. O arquivo bruto fica em `fixtures/rdesc/`.

Tamanhos sem o byte do Report ID. Todas as linhas são `[CONFIRMADO]`. Os `.bin` foram remontados do hexadecimal do relatório e têm os tamanhos informados nele (65 e 168 bytes).

| Interface | Report ID | Tipo (Input/Output/Feature) | Tamanho | Usage Page | Arquivo |
|---|---|---|---|---|---|
| 0 | sem ID | Input | 8 bytes | `0x07` Keyboard | [`if0.bin`](fixtures/rdesc/receptor-062a-4101-if0.bin) |
| 0 | sem ID | Output | 1 byte | `0x08` LEDs: Num, Caps e Scroll Lock | [`if0.bin`](fixtures/rdesc/receptor-062a-4101-if0.bin) |
| 1 | `0x01` | Input | 2 bytes | `0x0C` Consumer | [`if1.bin`](fixtures/rdesc/receptor-062a-4101-if1.bin) |
| 1 | `0x02` | Input | 1 byte | `0x01` System Control | [`if1.bin`](fixtures/rdesc/receptor-062a-4101-if1.bin) |
| 1 | `0x03` | Input | 6 bytes | `0x01` Mouse, `0x09` 5 botões, `0x0C` AC Pan | [`if1.bin`](fixtures/rdesc/receptor-062a-4101-if1.bin) |
| 1 | `0x05` | Input | 5 bytes | `0xF1F2`, fora do padrão | [`if1.bin`](fixtures/rdesc/receptor-062a-4101-if1.bin) |
| 1 | `0x05` | Output | 6 bytes | `0xF1F2`, fora do padrão | [`if1.bin`](fixtures/rdesc/receptor-062a-4101-if1.bin) |

- `[CONFIRMADO]` Nenhum Feature Report. Nenhuma página Battery System (`0x85`), Power Device (`0x84`), Lighting (`0x59`) ou Vendor Defined (`0xFF00–0xFFFF`).
- `[HIPÓTESE]` O Report ID `0x05` é um canal proprietário nos dois sentidos. Não envie nada por ele: o formato é `[DESCONHECIDO]`.

### Etapa 2: pacotes observados

Escuta somente leitura (`open(O_RDONLY)` + `read()`, nada enviado ao aparelho) em `/dev/hidraw1`, interface 1, acesso sem sudo via regra udev restrita a `062a:4101` interface 1. Os dados brutos não foram versionados.

| Ação física | Pacote extra? | Bytes observados | Arquivo |
|---|---|---|---|
| Mexer o mouse (controle positivo, 2026-12-28) | `[CONFIRMADO]` não é extra: é o Report ID `0x03` já declarado. 30 pacotes de 7 bytes em ~16 s | `03 00 02 e0 ff 00 00`, `03 00 00 00 00 00 00`, `03 00 02 d0 ff 00 00` (amostra) | não versionado |

`[CONFIRMADO]` O canal `hidraw1` entrega pacotes reais: o silêncio visto nas outras ações, se persistir, não é erro de nó. O significado dos bytes do `0x03` não foi analisado.

Luz do teclado, em uma única escuta contínua de 2026-12-28 (13:44:28 a 13:48:45, `hidraw1`):

| Ação física | Pacote extra? | Bytes observados | Arquivo |
|---|---|---|---|
| `FN + ↑`, uma vez | `[CONFIRMADO]` nenhum: só apareceu o ID `0x03` | nenhum | não versionado |
| `FN + ↓`, uma vez | `[CONFIRMADO]` nenhum: só apareceu o ID `0x03` | nenhum | não versionado |

- `[CONFIRMADO]` Relato do Michael: a luz do teclado mudou com `FN + ↑` e com `FN + ↓`. Não foi dito o que mudou (brilho, padrão ou outra coisa).
| `FN + Alt(M)`, uma vez (atalho do manual) | `[CONFIRMADO]` nenhum ID `0x05`; ver o item de pacotes `0x01` abaixo | nenhum atribuível | não versionado |

- `[CONFIRMADO]` Relato do Michael: `FN + Alt(M)` desligou a luz.
- `[CONFIRMADO]` Pacotes ID `0x01` (Consumer, já declarado no descriptor, 3 bytes): 14 pacotes em 7 pares de pressionar e soltar, entre 308,9 s e 354,3 s da escuta. Bytes: `01 b5 00` (6 vezes), `01 cd 00` (1 vez), `01 00 00` ao soltar. Vieram de tentativas do Michael de achar atalhos; as teclas exatas não foram anotadas, então **não há atribuição a uma ação**. `[HIPÓTESE]` `b5` e `cd` são teclas de mídia (o manual lista `FN + M` como próxima faixa e `FN + N` como pause).
- `[CONFIRMADO]` Nenhum pacote do ID `0x05` em toda a escuta até aqui.
- `[CONFIRMADO]` O PC suspendeu às 13:51:13 durante uma pausa; o receptor seguiu como `hidraw1`.
DPI do mouse (2026-12-28, em andamento):

- `[CONFIRMADO]` Relato do Michael: o botão de DPI faz o indicador do mouse piscar em vermelho. Em apertos seguidos, ele contou 4 e depois 5 piscadas.
- `[CONFIRMADO]` Manual (página 5): 5 níveis, 800/1200/1600/2000/2400 DPI, com 1/2/3/4/5 piscadas, respectivamente. O relato acima é compatível com 2000 e depois 2400.
- `[CONFIRMADO]` Manual (página 5): o polling rate (125 Hz padrão, 250 Hz) alterna segurando o botão do meio e o botão direito por 5 s. O indicador pisca 5 vezes devagar (125 Hz) ou rápido (250 Hz). Não executar até a ação própria do roteiro.
- `[CONFIRMADO]` Três escutas em `hidraw1` não registraram pacote de ID diferente de `0x03` e nenhum `0x05`. Nenhuma delas isolou o aperto de DPI: mouse mexido no meio ou janela fora do horário. **Não há atribuição de pacote ao DPI.**

- `[CONFIRMADO]` Teste isolado do DPI (escuta de 1 h iniciada às 20:28:53, `hidraw1`): o mouse foi acordado (movimento e um clique esquerdo, `0x00->0x01->0x00`, de 20:29:16 a 20:29:21), ficou parado ~10 s e o botão de DPI foi apertado **uma vez**, sem mexer o mouse depois. O indicador piscou 1 vez. Do fim do movimento até as 20:30:25 **nenhum pacote de qualquer ID** chegou. Logo, esse aperto de DPI não gerou pacote na interface 1. Foi um aperto só; os outros níveis ainda não foram isolados.
- `[CONFIRMADO]` Sequência de 5 apertos seguidos, relatada pelo Michael, com o mouse "parado" (mesma escuta): 4, 3, 4, 5 e 1 piscadas. Não é um ciclo simples de 1 a 5. `[DESCONHECIDO]` se foi erro de contagem (piscadas rápidas) ou o comportamento real; o manual cita "DPI+ e DPI-" sem dizer como.
- `[CONFIRMADO]` Na escuta desses apertos (de 20:30:30 a 20:33:40) só apareceram **rajadas de movimento do ID `0x03`** (de 20:30:30 a 20:31:08), sem mudança no byte de botões e sem nenhum outro ID. `[DESCONHECIDO]` se o movimento veio do aperto físico no mouse ou se o DPI mudou o movimento: não há como separar com esses dados.

USB-C do teclado (2026-12-28, teclado no 2.4G, outro extremo do cabo em porta USB do computador):

- `[CONFIRMADO]` Plugar o cabo no teclado, em algum momento entre 20:33:40 e 20:37:51: nenhum pacote em `hidraw1` além de movimento e cliques do mouse (ID `0x03`), nenhuma linha de USB/HID/input no `journalctl -k` desde 20:33:40 e o `lsusb` seguiu com 18 dispositivos, sem nenhum novo. Reforça o resultado da Etapa 0 (nenhum dispositivo novo ao plugar).
- `[CONFIRMADO]` Relato do Michael: uma luz do teclado estava verde antes de plugar e ficou "verde amarelada" com o cabo plugado. Qual LED é, não foi dito. `[HIPÓTESE]` indicação de carga ou de bateria; falta o manual ou outro teste.
- `[CONFIRMADO]` Desplugar o cabo (entre 20:37:51 e 20:39:23): nenhum pacote em `hidraw1` (último registro da escuta é do mouse, em 20:34:14), nenhuma linha de USB/HID no `journalctl -k` e `lsusb` ainda com 18 dispositivos. Relato do Michael: a luz voltou a ficar verde.
- `[HIPÓTESE]` O cabo só leva energia, ou o cabo usado não tem linhas de dados. Ainda falta separar as duas coisas.

Sono e despertar do teclado (2026-12-28):

- `[CONFIRMADO]` Relato do Michael: a luz do teclado apagou por volta de 20:40, depois de cerca de 1 a 2 minutos sem tocar em teclado e mouse; depois ele acordou o teclado com uma tecla (hora exata não anotada). Na escuta de `hidraw1` até 20:41:04, **nenhum pacote** de qualquer ID, nem no sono nem no despertar. Nada de USB/HID no `journalctl -k`. A tecla de despertar passa pela interface 0, que não é gravada.

Resumo da Etapa 2 (ações do roteiro, exceto polling rate): luz do teclado, DPI, USB-C e sono/despertar. Em nenhuma delas apareceu o Report ID `0x05` nem outro ID que não fosse `0x03` (e `0x01` das teclas de mídia). `[DESCONHECIDO]` para que serve o `0x05`: o canal seguiu mudo.

Polling rate do mouse (2026-12-28, gesto do manual: botão do meio + direito):

- `[CONFIRMADO]` Quatro tentativas curtas (de 0,7 s a 2,1 s com o par apertado) não fizeram o indicador piscar. Uma tentativa com o mouse parado, de 20:52 aproximadamente, com ~4 s de aperto (botão direito de 411,492 s a 415,498 s da escuta, botão do meio somado a partir de 411,724 s), fez o indicador piscar, segundo o Michael. `[DESCONHECIDO]` se a piscada foi lenta ou rápida, ou seja, qual polling rate ficou valendo.
- `[CONFIRMADO]` Nesse teste isolado só apareceram transições do byte de botões do ID `0x03` (`0x00->0x02->0x06->0x00`). Nenhum outro ID, nenhum `0x05`. O gesto de polling não gera pacote extra na interface 1.
- `[CONFIRMADO]` Relatos do Michael sobre a piscada desse teste, **contraditórios**: "5 vezes devagar" e, na mesma mensagem, "rápida". Pelo manual, devagar seria 125 Hz e rápida 250 Hz.
- `[CONFIRMADO]` Medição do intervalo entre pacotes `0x03` dentro de rajadas de movimento (somente leitura, `hidraw1`). **Antes** do gesto (capturas de DPI, 894 pacotes): média 8,3 ms, mediana 4,0 ms, ~120 Hz. **Depois** do gesto (615 pacotes, 2026-12-28 ~21:00): média 8,0 ms, mediana 4,1 ms, ~125 Hz. Os pacotes chegam em pares espaçados de ~4 ms, com média de ~8 ms.
- `[CONFIRMADO]` Portanto **a taxa medida não mudou** depois do gesto. `[DESCONHECIDO]` se o gesto trocou o modo e o receptor limita a 125 Hz, se o gesto não trocou o modo (a piscada só mostra o modo atual), ou se foi trocado duas vezes. Falta um teste isolado repetindo o gesto.
- `[CONFIRMADO]` Gesto repetido, isolado (~21:04): o Michael relatou 5 piscadas **lentas** (125 Hz pelo manual). Medição logo depois (889 pacotes): média 8,0 ms, mediana 4,1 ms, ~125 Hz. A piscada lenta e a medição concordam em 125 Hz.
- `[CONFIRMADO]` Em três medições (~120, ~125 e ~125 Hz) **nunca** se viu ~250 Hz. `[DESCONHECIDO]` se o modo de 250 Hz é visível ao host: nunca o observamos. O relato anterior de piscada "rápida" ficou sem corroboração. Para validar a estimativa de polling no host, falta observar o modo de 250 Hz e medir.
- `[CONFIRMADO]` Botão direito = `0x02` e botão do meio = `0x04` no byte de botões do `0x03`, coerente com o manual (2 = direito, 3 = roda) e com o descriptor (5 botões).

- `[CONFIRMADO]` A escuta também registrou pacotes `0x03` por volta de 13:46:29 (mouse movido), sem relação com o teclado.
- `[CONFIRMADO]` Manual (PDF enviado pelo Michael, páginas 2 e 9): `FN + Alt(M)` é "Switch light pattern (ON-Breath-OFF)". `FN + Esc` produz `` ` ~ ``. A hipótese anterior de `FN + Esc` como atalho de luz não vale. O manual não traz texto para `FN + ↑/↓`; só há ícones impressos nas teclas ↑ e ↓.
- `[HIPÓTESE]` A luz é tratada só dentro do teclado, sem passar pelo receptor. Só um teste com mais ações pode reforçar ou derrubar isso.

Escuta passiva longa (2026-12-29, somente leitura, só a interface 1; autorizada pelo Michael):

- `[CONFIRMADO]` Janela de cerca de 2 h 40 min de relógio (11:16 a ~13:57), 2232 linhas de log. Contando como atividade só os trechos com pacotes a menos de 60 s um do outro, deu cerca de **50 min de uso** (16 pausas, a maior de ~42 min). Ficou abaixo das 2 h de uso combinadas.
- `[CONFIRMADO]` Só dois IDs apareceram: `0x03` (mouse, 2209 eventos) e `0x01` (Consumer, 22 pacotes). Todos com o tamanho do descriptor. **O `0x05` e o `0x02` não apareceram.** Nenhum ID fora dos declarados.
- `[CONFIRMADO]` Pacotes `0x01` na escuta: `01 e9 00` (8), `01 ea 00` (2), `01 b7 00` (1) e `01 00 00` na soltura (11). `[HIPÓTESE]` `0xE9`, `0xEA` e `0xB7` seriam Volume +, Volume − e Stop pela tabela padrão de usos Consumer do HID; não foi testado qual tecla gerou cada um.
- `[CONFIRMADO]` Cabo USB-C do teclado desplugado às 11:39, durante a escuta: luz verde, como em 2026-12-28. Nenhum pacote novo.
- `[CONFIRMADO]` Nessa janela as duas baterias estavam carregadas (não houve bateria fraca). `[DESCONHECIDO]` se o `0x05` ou qualquer outro ID aparece com bateria fraca: o aviso do manual (LED M piscando em vermelho, devagar) é uma luz no teclado e não se viu pacote correspondente. Hipótese do Michael: kit barato sem telemetria de bateria. `[HIPÓTESE]`, nos dois sentidos.
- `[DESCONHECIDO]` Para que serve o `0x05`. A escuta passiva não distingue "canal que só responde a escrita" de "canal sem uso". Escrever nele segue **proibido**.

## DESCARTADOS

Caminhos já testados que não deram em nada, para ninguém cair duas vezes no mesmo buraco.

| Data | O que foi tentado | Resultado | Evidência |
|---|---|---|---|
| | Nenhum ainda | | |
