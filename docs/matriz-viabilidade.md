# Matriz de Viabilidade (Etapa 3)

**Status (2026-12-28):** o Michael respondeu "aprovado" ao pedido de aprovação do escopo da v1. Em 2026-12-29 o Michael também autorizou a escuta passiva longa (somente leitura, interface 1): cerca de 2 horas de uso, com janela de até 24 h. O Report ID `0x05` **segue proibido de receber escrita** (não foi respondido, vale a regra do `AGENTS.md`). A medição de polling nos 2 modos também ficou pendente (só se viu ~125 Hz).

Nada de código de daemon, GUI ou driver além do escopo da v1. Fonte de todos os fatos: [`HARDWARE_FACTS.md`](../HARDWARE_FACTS.md). Estados conforme o [`AGENTS.md`](../AGENTS.md#metas).

## Base de evidência (resumo)

- `[CONFIRMADO]` Receptor `062a:4101`. A interface 1 (`hidraw`, Report IDs `0x01` Consumer, `0x02` System Control, `0x03` Mouse, `0x05` página `0xF1F2`) foi escutada somente para leitura em 2026-12-28.
- `[CONFIRMADO]` Nenhum Feature Report e nenhuma página Battery, Power, Lighting ou Vendor Defined no descriptor.
- `[CONFIRMADO]` Controle positivo: o canal entrega pacotes do mouse (`0x03`) e de teclas de mídia (`0x01`).
- `[CONFIRMADO]` Nenhum pacote do Report ID `0x05` em: luz do teclado (`FN + ↑`, `FN + ↓`, `FN + Alt(M)`), aperto do botão de DPI (até 6 apertos), plugar e desplugar o USB-C, sono e despertar do teclado, gesto de polling rate.
- `[CONFIRMADO]` Nada foi enviado ao aparelho. O formato do `0x05` é `[DESCONHECIDO]`.
- Limite honesto: as escutas duraram minutos. Um relatório periódico de bateria em intervalo longo, ou só em evento (bateria fraca), **ainda não foi excluído**.

## Matriz das 5 metas

| Meta | Estado | O que vem do hardware | O que seria estimativa no host |
|---|---|---|---|
| 1. Bateria do teclado | `[EM INVESTIGAÇÃO]` | Nada observado. Há só sinais físicos no teclado (LED `M` vermelho piscando, segundo o manual; luz verde e "verde amarelada" ao plugar o cabo, segundo o Michael), que não aparecem na USB. | Nenhuma. O host não tem como inferir a carga. |
| 2. Bateria do mouse | `[EM INVESTIGAÇÃO]` | Nada observado. O mouse usa 1 pilha AA. | Nenhuma. |
| 3. Iluminação do teclado | `[EM INVESTIGAÇÃO]` (ler) / não há evidência de controle | A luz muda por atalhos do próprio teclado (`FN + ↑`, `FN + ↓`, `FN + Alt(M)`) e **não gera pacote** na interface 1. O Output Report da interface 0 é só Num/Caps/Scroll Lock, não a luz de fundo. | Nenhuma. O host não vê o estado nem sintetiza o `FN`, que é tratado no teclado. |
| 4. Telemetria | misto, ver abaixo | Presença do receptor (USB). Eventos de teclas de mídia e do mouse. | Atividade, tempo de uso, ociosidade e taxa de pacotes, calculados no host. |
| 5. DPI do mouse | `[EM INVESTIGAÇÃO]` (ler) / não há evidência de ajuste | O botão de DPI muda o indicador e **não gera pacote**. | `[HIPÓTESE]` o nível poderia ser estimado pela escala do movimento (`0x03`), mas isso exige um protocolo de medição que ainda não existe. |

Detalhe da meta 4:

- Polling rate: `[VIÁVEL APENAS POR ESTIMATIVA/HOST]` `[HIPÓTESE]` pelo intervalo entre pacotes `0x03`. Falta medir nos dois modos (125 Hz e 250 Hz). O gesto de troca não gera pacote.
- Conexão: o host vê só o receptor. O sono e o despertar do teclado **não geraram pacote**, então o estado do enlace de rádio é `[DESCONHECIDO]`.
- Sleep: nenhum sinal observado.
- Carregamento: plugar o USB-C não gerou evento nem dispositivo novo, então não há sinal de carga na USB.
- Tempo de uso: `[VIÁVEL APENAS POR ESTIMATIVA/HOST]` por atividade vista no host.

## Por que nenhuma meta está `[INVIÁVEL POR SOFTWARE — FIRMWARE MUDO]` ainda

O canal ficou mudo em todas as ações testadas, mas faltam duas coisas antes de fechar esse estado:

1. Uma escuta passiva longa (ocioso e uso normal, algumas horas) para pegar um relatório periódico de bateria, se existir.
2. O papel do Report ID `0x05`. Só poderia ser testado **enviando** algo. O `AGENTS.md` proíbe isso sem aprovação, e há risco de desparear o receptor.

## Escopo proposto da v1 (só leitura, Linux, user-space)

Do hardware (leitura direta):
- Detectar o receptor `062a:4101` e a interface 1 pelo sysfs, tolerando o número de `hidraw` mudar.
- Ler e decodificar os Report IDs `0x01`, `0x02` e `0x03`.
- Registrar o `0x05`, se aparecer, em hexadecimal, sem interpretar.

Estimado no host (marcado como estimativa na saída):
- Taxa de pacotes e polling rate aproximado.
- Atividade, tempo de uso e ociosidade.

Fora da v1:
- Bateria, iluminação, ajuste de DPI, estado de carga e enlace de rádio, que não têm evidência de suporte.
- Qualquer `write`, `SET_REPORT` ou Output Report `0x05`.
- Módulo de kernel, DKMS, driver Windows, GUI.

Testes por replay: fixtures só com tráfego da interface 1, sem teclas digitadas, conforme [`fixtures/README.md`](../fixtures/README.md). A interface 0 não entra.

## O que preciso do Michael

1. "APROVADO" (ou ajustes) para este escopo da v1.
2. Se autoriza uma escuta passiva longa na interface 1 antes de fechar bateria como `[INVIÁVEL POR SOFTWARE — FIRMWARE MUDO]`.
3. Confirmar que o Report ID `0x05` continua proibido de receber escrita.
