# Plano de Implementação — Alinhamento do RuaLivreIA ao artigo LPA2v

**Branch:** `artigoIC`
**Artigo de referência:** `Sistema Especialista Para Validação De Alagamentos Urbanos utilizando Visão Computacional e Lógica Paraconsistente Anotada .docx`
**Data:** 2026-09-24

Objetivo: fazer o código produzir exatamente os valores da Tabela 1 do artigo e
tornar verdadeiras as afirmações sobre retenção de alarmes espúrios.

---

## Diagnóstico

O que já está correto e **não deve ser alterado**:

| Item do artigo | Onde está | Situação |
|---|---|---|
| Especialista 1: YOLOv11 → μ | `app/services/detection_service.py:71` | OK |
| Especialista 2: Canny → λ | `app/services/detection_service.py:26` | OK |
| Filtro Gaussiano 15×15 | `app/services/detection_service.py:23` | OK |
| `Gc = μ − λ` | `app/services/paraconsistent.py:20` | OK |
| `Gct = μ + λ − 1` | `app/services/paraconsistent.py:21` | OK |
| Classificação dos 4 estados | `app/services/paraconsistent.py:39-50` | OK — bate 100% com a Tabela 1 |

As três lacunas, em ordem de gravidade:

1. **ParaExtrctr ausente** — não existe cálculo de distância lógica `d` nem de
   Grau de Certeza Real `GcR`. O código usa `Gc` cru em `mu_er = (Gc + 1) / 2`.
2. **LPA2v sem poder de veto** — `criar_alerta()` é chamado em
   `app/routes/flood_routes.py:81`, antes e independentemente da análise
   paraconsistente (linha 102).
3. **μER aplicado como `(1 + μER)`** no IPP (`app/routes/flood_routes.py:110`),
   fator entre 1 e 2 que só amplifica.

Divergência numérica atual (verificada rodando o `ParaAnalisador` real):

| Cenário | μER artigo | μER código |
|---|---|---|
| 1. Turbulência (antes) | 0.5000 | 0.4731 |
| 1. Turbulência (pós-gauss) | 0.8395 | 0.8628 |
| 2. Reflexo em canteiro | 0.5540 | 0.6434 |
| 3. Falso negativo | 0.5000 | 0.4344 |

---

## Etapa 1 — Implementar o ParaExtrctr

**Arquivo:** `app/services/paraconsistent.py`

Adicionar à classe `ParaAnalisador` o algoritmo extrator de efeitos da
contradição (ref. [9] do artigo):

```
d = √((1 − |Gc|)² + Gct²)

GcR = 0          , se d ≥ 1        (contradição anula a certeza)
GcR = 1 − d      , se d < 1 e Gc > 0
GcR = d − 1      , se d < 1 e Gc < 0
GcR = 0          , se Gc = 0

μER = (GcR + 1) / 2
```

Mudanças concretas:

- Novo método `_extrair_contradicao(Gc, Gct) -> tuple[float, float]` devolvendo
  `(d, GcR)`.
- Em `analisar()`, trocar `mu_er = (Gc + 1) / 2` por `mu_er = (GcR + 1) / 2`.
- Acrescentar ao dicionário de retorno: `"distancia_logica"` (d) e
  `"grau_certeza_real"` (GcR), ambos com `round(..., 4)`.

**Critério de aceite:** os quatro cenários da Tabela 1 devem reproduzir
`d`, `GcR` e `μER` com 4 casas decimais. A fórmula de `d` já foi validada
contra os valores do artigo (1.3380, 0.3210, 0.8920, 1.2285 — batem exatos).

**Atenção:** não mexer em `_classificar_estado`. Os estados já estão corretos;
a classificação continua usando `Gc` e `Gct` brutos, não `GcR`.

---

## Etapa 2 — Dar poder de veto à LPA2v

**Arquivo:** `app/routes/flood_routes.py`

Hoje o fluxo é: detecta → grava alagamento → **cria alerta** → ... → analisa LPA2v.
Precisa passar a ser: detecta → analisa LPA2v → grava alagamento → decide o alerta.

Reordenação necessária:

1. Mover o bloco da análise paraconsistente (linhas 100-105) para **antes** do
   bloco de registro de alagamento (linha 62).
2. Passar o estado lógico para a decisão de alerta.

**Política de acionamento proposta** (derivada da discussão do artigo):

| Estado lógico | Ação |
|---|---|
| `VERDADEIRO` | Alerta de emergência normal (comportamento atual) |
| `FALSO` | Nenhum alerta |
| `INCONSISTENTE` | **Retém** emergência. Emite aviso técnico para auditoria humana |
| `PARACOMPLETO` | **Retém** emergência. Emite aviso de dúvida |
| `INDETERMINADO` | **Retém** emergência |

**Arquivo:** `app/services/alert_service.py`

- `criar_alerta()` ganha o parâmetro `estado_logico: str`.
- Se o estado não for `VERDADEIRO`, não emitir a mensagem de emergência;
  gravar mensagem de auditoria (ex.: `"DÚVIDA/ALERTA TÉCNICO: estado
  INCONSISTENTE (μER=0.5000). Requer verificação humana."`).

O model `Alerta` (`app/models/models.py:104`) **não tem** campo para distinguir
tipo de alerta. Duas opções:

- **(a) Sem migration** — codificar o tipo no texto de `mensagem`. Mais rápido,
  suficiente para o artigo.
- **(b) Com migration** — adicionar coluna `tipo` (`emergencia` / `auditoria`).
  Mais limpo, mas exige alterar o banco de produção e o app mobile que consome
  os alertas.

Recomendação: **(a)** para fechar o artigo; (b) fica como trabalho futuro.

**Critério de aceite:** um frame com cobertura alta (nível SEVERO) mas estado
`INCONSISTENTE` não pode gerar alerta de emergência.

---

## Etapa 3 — Corrigir o multiplicador do IPP

**Arquivo:** `app/routes/flood_routes.py:110`

Atual:

```python
ipp_aj = ipp_data["ipp"] * (1 + analise_lpa["evidencia_real_resultante"])
```

O problema: com μER = 0.5000 (neutralidade total, sistema em dúvida), o IPP
ainda é multiplicado por 1.5 — a dúvida *aumenta* a periculosidade.

Proposta:

```python
ipp_aj = ipp_data["ipp"] * (2 * analise_lpa["evidencia_real_resultante"])
```

Assim μER = 0.5 → fator 1.0 (neutro), μER = 0.8395 → fator 1.679 (amplifica),
μER = 0.2 → fator 0.4 (atenua). Isso corresponde a "multiplicador paramétrico
ajustando o IPP" do artigo, e mantém a neutralidade onde o reticulado a define.

**Decisão pendente:** confirmar com o coautor se a intenção era esta. O artigo
não explicita a forma do multiplicador — vale tornar explícito no texto final.

---

## Etapa 4 — Testes de regressão contra a Tabela 1

Não existe diretório de testes no projeto. Criar `tests/test_paraconsistent.py`
com os quatro cenários do artigo como casos fixos:

```python
CASOS = [
    # (mu,    lambda, d,      GcR,    muER,   estado)
    (0.9461, 1.0000, 1.3380, 0.0000, 0.5000, "INCONSISTENTE"),
    (0.9461, 0.2205, 0.3210, 0.6790, 0.8395, "VERDADEIRO"),
    (0.3755, 0.0886, 0.8920, 0.1080, 0.5540, "PARACOMPLETO"),
    (0.0000, 0.1313, 1.2285, 0.0000, 0.5000, "PARACOMPLETO"),
]
```

Tolerância de 1e-4. Isso trava os números do artigo contra regressões futuras
e serve como evidência de reprodutibilidade na defesa.

Requer `pip install pytest` (não está em `requirements.txt` — adicionar).

---

## Etapa 5 — Correções no texto do artigo

Independentes do código, mas necessárias antes da submissão:

1. **Fórmula quebrada** — `μER = GcR + 12` aparece duas vezes (seções
   Introdução e Materiais e Métodos). A barra da fração se perdeu na
   formatação. Deve ser `μER = (GcR + 1) / 2`.
2. **Notação inconsistente** — a Introdução chama `GcR`; a Tabela 1 e a
   discussão chamam `𝐺ER`. Unificar em um dos dois.
3. **Fórmula de `d` não aparece no texto** — a distância lógica é usada em
   toda a discussão e está na Tabela 1, mas `d = √((1 − |Gc|)² + Gct²)` nunca
   é apresentada. Incluir na seção de Materiais e Métodos, junto das equações
   de `Gc` e `Gct`.
4. **Regra de corte `d ≥ 1`** — é o mecanismo central dos cenários 1 e 3;
   merece ser enunciada explicitamente, e não apenas mencionada em prosa
   ("como a distância excedeu o limite unitário de consistência").

---

## Ordem de execução

1. Etapa 1 (ParaExtrctr) — isolada, sem efeito colateral.
2. Etapa 4 (testes) — valida a Etapa 1 imediatamente.
3. Etapa 3 (IPP) — uma linha, depende do μER correto.
4. Etapa 2 (veto de alertas) — a mais invasiva, mexe na ordem do endpoint.
5. Etapa 5 (texto) — em paralelo, sem dependência de código.

## Riscos

- A Etapa 2 altera o comportamento observável da API consumida pelo app mobile
  (`projetoRuaLivreMobile`). Menos alertas vão ser criados. Verificar se o app
  trata lista vazia de alertas.
- `ipp_aj` muda de faixa na Etapa 3; qualquer dashboard que assuma a faixa
  antiga precisa ser reconferido.
- Nada aqui altera o banco de dados se a opção (a) da Etapa 2 for adotada.
