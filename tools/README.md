# tools/

## Coletor das Etapas 0 e 1

```bash
python3 tools/coletor_bs8772.py
```

Usa só o Python do Ubuntu 24, sem `sudo` e sem instalar nada. Ele guia três passos, e você não precisa apertar tecla nenhuma:

1. Tire o receptor da USB.
2. Plugue o receptor de volta.
3. Ligue o teclado ao computador pelo cabo USB-C. Para pular, use `--sem-cabo` ou Ctrl+C.

O resultado fica em `saida/<data-hora>/`:

- `relatorio.md`: `VID:PID`, topologia, interfaces, hidraw e descriptors decodificados. É este que você cola de volta.
- `rdesc/*.bin`: os Report Descriptors brutos.

O Git ignora a pasta `saida/`. Depois de revisar, copie os `.bin` para `fixtures/rdesc/` e anote os fatos no `HARDWARE_FACTS.md`.

### O que ele não faz

- Não escreve no aparelho e não abre `/dev/hidraw*` nem `/dev/input/*`. Lê apenas o que o kernel já guardou em `/sys`.
- Não registra teclas, números de série nem os outros aparelhos do computador.

### Limites

- O descriptor é o que o kernel usa. Se um driver o corrigiu e o tamanho mudou, o relatório avisa; se o tamanho ficou igual, não há como notar por aqui.
- Teste do cabo sem aparelho novo não prova que ele só leva energia. O `sudo dmesg -w` mostra se houve falha de enumeração.

### Testes

```bash
python3 -m unittest discover -s tools/tests
```

Os dados escritos nos testes são sintéticos e não dizem nada sobre o BS-8772. Só `TestCapturaReal` usa dados do aparelho, lidos de `fixtures/rdesc/`.
