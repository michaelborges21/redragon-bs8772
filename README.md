# redragon-bs8772

Utilitário Linux em user-space para o kit Redragon BS-8772 (2.4 GHz).

O kit tem um teclado `BK-8772`, um mouse `BM-2509` e um receptor USB nano para os dois. A ideia é descobrir, com prova na mão, o que o firmware conta pela USB: bateria, iluminação, DPI e telemetria. O que ele não contar, a gente não inventa.

**Estado:** receptor identificado e descriptors lidos (Etapas 0 e 1). Ainda não existe nenhuma funcionalidade pronta.

## Por onde começar

| Arquivo | Para quê |
|---|---|
| [`AGENTS.md`](AGENTS.md) | Regras do jogo e roteiro por etapas. Leitura obrigatória para humanos e IAs. |
| [`HARDWARE_FACTS.md`](HARDWARE_FACTS.md) | O que sabemos, o que falta confirmar e o que ninguém sabe. |
| [`docs/`](docs/README.md) | Relatórios das etapas. |
| [`fixtures/`](fixtures/README.md) | Capturas reais do aparelho, usadas depois nos testes. |
| [`tools/`](tools/README.md) | Coletor somente leitura das Etapas 0 e 1. |
| `core/` | Crate do protocolo puro, sem E/S. Vazio por enquanto. |
| `platform-linux/` | Crate da integração com o Linux. Vazio por enquanto. |

## Rodar as Etapas 0 e 1

```bash
python3 tools/coletor_bs8772.py
```

Ele pede para tirar e replugar o receptor e gera um relatório em `saida/`. Os detalhes estão em [`tools/README.md`](tools/README.md).

## Compilar

```bash
cargo check --workspace
```

Compila e não faz nada, de propósito: código de daemon, GUI ou driver só entra depois do "APROVADO" do Michael na Etapa 3.
