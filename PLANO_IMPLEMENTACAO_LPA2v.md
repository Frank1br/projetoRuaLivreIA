# Plano de Implementação — Alinhamento do RuaLivreIA ao artigo LPA2v

**Branch:** `artigoIC`
**Artigo de referência:** `Sistema Especialista Para Validação De Alagamentos Urbanos utilizando Visão Computacional e Lógica Paraconsistente Anotada .docx`
**Criado em:** 2026-09-24 · **Atualizado em:** 2026-09-25

Objetivo: fazer o sistema **calcular** a Tabela 1 do artigo a partir das imagens
originais, executando o pipeline completo, e tornar verdadeiras as afirmações
sobre retenção de alarmes espúrios. Nada de μ ou λ digitados à mão.

```
imagem ─┬─ YOLOv11 ──────────────► μ ─┐
        └─ Gauss 15×15 + Canny ──► λ ─┴─► NAP: Gc, Gct ─► ParaExtrctr: d, GcR ─► μER ─► estado ─► veto/IPP
```

---

## Status

| # | Etapa | Status |
|---|---|---|
| 1 | ParaExtrctr (`d`, `GcR`, `μER`) | ✅ Feito |
| 2 | Especialista 2 com kernel configurável | ✅ Feito |
| 3 | Pipeline único `analisar_imagem()` | ✅ Feito |
| 4 | CLI `scripts/analisar_imagens.py` | ✅ Feito |
| 5 | Especialistas independentes no `camera_client.py` | ✅ Feito |
| 6 | Versões fixas no `requirements.txt` | ✅ Feito |
| 7 | Testes ponta a ponta a partir das imagens | ✅ Feito (893 testes passando) |
| 8 | Veto da LPA2v sobre alertas + multiplicador do IPP | ✅ Feito |
| 9 | Persistir μ/λ (remover λ fixo em 0.5) | ✅ Feito (migration roda no próximo deploy) |
| 10 | Imagem ilegível não vira λ = 1.0 | ✅ Feito |
| 11 | Correções no texto do artigo | ⏳ Pendente (listadas em `ALTERACOES_ARTIGO.md`) |
| 12 | Reformular λ por imagem de referência | 🔜 Trabalho futuro (opção A) |

Os commits ficam a cargo do autor.

---

## Resultado: Tabela 1 calculada a partir das imagens

Imagens originais em `tests/fixtures/` (copiadas de `~/Downloads/ImagensTesteLocaisAlagadosIC/`):

| Fixture | Arquivo original |
|---|---|
| `cenario1_turbulencia.jpeg` | `ImagemLocalAlagado.jpeg` |
| `cenario2_canteiro.jpeg` | `localNaoAlagado2.jpeg` |
| `cenario3_falso_negativo.jpeg` | `ImagemLocalAlagado2.jpeg` |

| Cenário | Gauss | μ | λ | Gc | Gct | d | GcR | μER | Estado | Artigo |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 Turbulência (antes) | sem | 0.9461 | 1.0000 | −0.0539 | 0.9461 | 1.3380 | 0.0000 | 0.5000 | INCONSISTENTE | ✅ |
| 1 Turbulência (pós) | 15×15 | 0.9461 | 0.2205 | 0.7256 | 0.1666 | 0.3210 | 0.6790 | 0.8395 | VERDADEIRO | ✅ |
| 2 Reflexo em canteiro | 15×15 | **0.3698** | 0.0886 | 0.2812 | −0.5416 | 0.9000 | 0.1000 | 0.5500 | PARACOMPLETO | ❌ artigo: μ = 0.3755 |
| 3 Falso negativo | 15×15 | 0.0000 | 0.1313 | −0.1313 | −0.8687 | 1.2285 | 0.0000 | 0.5000 | PARACOMPLETO | ✅ |

No cenário 2, a diferença de μ vem provavelmente da versão do `ultralytics`, que não
estava fixada (os pesos do modelo são os mesmos desde 26/05). O resultado é estável
em CPU e MPS. O teste usa o valor calculado pelo sistema, e o artigo deve ser atualizado.

Para reproduzir:

```
./venv/bin/pytest -v
./venv/bin/python scripts/analisar_imagens.py tests/fixtures/
./venv/bin/python scripts/analisar_imagens.py tests/fixtures/ --sem-gauss
```

---

## Etapa 1 — ParaExtrctr ✅

**Arquivo:** `app/services/paraconsistent.py`

- Novo método `_extrair_contradicao(Gc, Gct) -> (d, GcR)`:
  ```
  d = √((1 − |Gc|)² + Gct²)
  GcR = 0 se d ≥ 1 ou Gc = 0;  1 − d se Gc > 0;  d − 1 se Gc < 0
  μER = (GcR + 1) / 2
  ```
- `analisar()` usa `GcR` no lugar de `Gc` para calcular o `μER`.
- Novos campos de retorno: `distancia_logica` e `grau_certeza_real`.
- `_classificar_estado` não foi alterado: continua usando `Gc` e `Gct` brutos.

## Etapa 2 — Especialista 2 configurável ✅

**Arquivos:** `app/services/detection_service.py`, `app/config.py`

- `especialista_opencv_desfavoravel(image_path, kernel_gauss=15)`, em que `0`/`None` significa sem filtro.
- Nova configuração `GAUSS_KERNEL` (padrão 15). O "antes do ajuste" do cenário 1
  era **Canny sem filtro Gaussiano**, confirmado ao reproduzir λ = 1.0000.

## Etapa 3 — Pipeline único ✅

**Arquivo:** `app/services/detection_service.py`

- `analisar_imagem(path, kernel_gauss=None) -> dict` executa YOLO → μ, OpenCV → λ e
  NAP/ParaExtrctr, e devolve também `analise_paraconsistente`.
- `analyze_frame()` (usado pela API) só grava o upload num arquivo temporário e chama
  `analisar_imagem()`. A API, o CLI e os testes executam o mesmo código.

## Etapa 4 — CLI de análise ✅

**Arquivo:** `scripts/analisar_imagens.py`

`python scripts/analisar_imagens.py <imagem|pasta> [--sem-gauss | --kernel N]`
imprime uma linha por imagem no formato da Tabela 1.

## Etapa 5 — Especialistas independentes ✅

**Arquivo:** `camera_client.py`

Antes, o cliente desenhava as máscaras do YOLO no frame e enviava **esse frame
pintado** para a API. O Canny (Especialista 2) media as bordas desenhadas pelo
Especialista 1. Agora o cliente envia `frame_bruto`, uma cópia do frame feita antes de desenhar.

## Etapa 6 — Reprodutibilidade ✅

**Arquivo:** `requirements.txt`

`ultralytics==8.4.161`, `torch==2.14.0`, `opencv-python==5.0.0.93` e `pytest>=8.0.0`.
Também foi criado o `pytest.ini` (`testpaths = tests`, `pythonpath = .`).

## Etapa 7 — Testes ✅

| Arquivo | O que cobre |
|---|---|
| `tests/test_tabela1.py` | Os 4 cenários da Tabela 1 **a partir das imagens** (tolerância 1e-4) e a imagem ilegível |
| `tests/test_paraconsistent.py` | Propriedades do NAP numa grade 21×21 de (μ, λ): `d ≥ 1 ⇒ GcR = 0`, `μER ∈ [0,1]`, \|GcR\| ≤ \|Gc\|, simetria μ↔λ e vértices do reticulado |
| `tests/test_veto_alertas.py` | Veto dos alertas a partir das imagens, com uma sessão falsa (sem banco) |

Resultado: **893 testes passando.**

## Etapa 8 — Veto da LPA2v e IPP ✅

**Arquivos:** `app/routes/flood_routes.py`, `app/services/alert_service.py`

Novo fluxo: detecta → **LPA2v** → grava a detecção → grava o alagamento → decide o alerta.

| Estado lógico | Alagamento | Alerta |
|---|---|---|
| `VERDADEIRO` | `ativo` | Emergência (MODERADO/SEVERO), como antes |
| `FALSO` | não registrado | nenhum |
| `INCONSISTENTE` / `PARACOMPLETO` / `INDETERMINADO` | `em_verificacao` | `DÚVIDA/ALERTA TÉCNICO: estado X (μER=…). Requer verificação humana.` |

- `criar_alerta(db, alagamento_id, nivel, estado_logico, mu_er)`.
- Opção (a): o tipo do alerta fica no texto da mensagem, sem migration na tabela `alerta`.
- Os dashboards contam só alagamentos `ativo`, então os que estão em verificação não aparecem como confirmados.
- IPP: `ipp_aj = ipp × (2·μER)`, com fator neutro quando μER = 0.5. **Confirmar com o coautor.**
- Critério de aceite verificado: o cenário 1 sem Gauss (cobertura 25,35%, MODERADO,
  INCONSISTENTE) **não** gera alerta de emergência.

## Etapa 9 — μ e λ persistidos ✅

**Arquivos:** `app/models/models.py`, `app/main.py`, `app/routes/flood_routes.py`

- Novas colunas `deteccao_ia.mu_yolo` e `deteccao_ia.lambda_opencv` (Float, nullable).
- Migration no startup: `ALTER TABLE deteccao_ia ADD COLUMN IF NOT EXISTS ...`.
  ⚠️ **Roda no banco de produção (Neon) no próximo deploy.** O comando é idempotente.
  A API não foi iniciada localmente porque o `.env` aponta para produção.
- `GET /flood/paraconsistent/{camera_id}` usa os valores reais. Detecções antigas, sem λ,
  recebem **409** com orientação para enviar um novo frame. O λ fixo em 0.5 foi removido.

## Etapa 10 — Imagem ilegível ✅

**Arquivos:** `app/services/detection_service.py`, `app/routes/flood_routes.py`, `scripts/analisar_imagens.py`

- Antes: se o OpenCV não conseguia ler a imagem, o Especialista 2 devolvia λ = 1.0
  ("certeza de que não há alagamento"). O YOLO lê formatos que o OpenCV não lê
  (ex.: `Album.jpg` é AVIF, lido via Pillow), então os especialistas opinavam sobre coisas diferentes.
- Agora: `analisar_imagem()` testa a leitura antes dos dois especialistas e lança
  `ImagemIlegivelError`. A API responde **422**, sem gravar detecção, alagamento ou alerta.
  O CLI marca a imagem como ilegível e segue para a próxima.

## Etapa 11 — Texto do artigo ⏳

Ainda não foi feita, por decisão do autor. Tudo o que precisa mudar está em
**`ALTERACOES_ARTIGO.md`**:
- os valores do cenário 2;
- 7 contradições entre o texto e o sistema;
- 10 correções de fórmula, notação e forma;
- os textos sugeridos para a limitação e para os trabalhos futuros.

## Etapa 12 — λ por imagem de referência 🔜 (trabalho futuro)

**Decisão (opção A):** o artigo mantém o λ atual e declara a limitação.

Achado que motivou a decisão: o λ não distingue pista seca de pista alagada.

| Imagem | λ | Estado |
|---|---|---|
| `localNaoAlagado.jpeg` (seca) | 0.1322 | PARACOMPLETO |
| Cenário 3 (alagada) | 0.1313 | PARACOMPLETO |

- Água com chuva ou turbulência gera arestas. Pistas secas filmadas por câmeras de
  monitoramento (baixa resolução, compressão) são as superfícies mais lisas do conjunto.
- O conjunto atual mistura fontes: todas as secas são de câmera de trânsito e todas as
  alagadas são fotos de celular. Não dá para calibrar um limiar confiável com ele.

Proposta para depois da submissão:
- Para cada câmera fixa, cadastrar um frame de referência com a via seca e um polígono da pista.
- λ passa a ser a fração das bordas da referência (faixas, meio-fio) que continuam
  visíveis no frame atual, dentro do polígono.
- Validar com pares de imagens seca/alagada **da mesma câmera**, de dia e de noite.

---

## Riscos e pendências

- **Deploy:** a migration da Etapa 9 roda automaticamente no banco de produção.
- **App mobile (`projetoRuaLivreMobile`):** menos alertas de emergência serão criados, e
  os alagamentos em dúvida ficam `em_verificacao`. Verificar se o app trata esse status e listas vazias.
- **Faixa do `ipp_aj`:** mudou de `[1×, 2×]` para `[0×, 2×]`. Conferir os dashboards que usam o IPP ajustado.
- **Classificação do IPP:** vem só do IPP base (histórico), e o μER não a altera. Isso contradiz
  a frase do cenário 1 no artigo (ver `ALTERACOES_ARTIGO.md`, item 2.4).
- **Segurança:** `camera_client.py:45` tem uma senha em texto puro num arquivo versionado.
  Trocar a senha e ler o valor de uma variável de ambiente.
