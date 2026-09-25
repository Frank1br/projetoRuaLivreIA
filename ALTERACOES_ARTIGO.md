# Alterações pendentes no artigo LPA2v

**Artigo:** `Sistema Especialista Para Validação De Alagamentos Urbanos utilizando Visão Computacional e Lógica Paraconsistente Anotada .docx`
**Data:** 2026-09-24
**Base:** execução do sistema real (branch `artigoIC`) sobre as imagens originais dos cenários, em `tests/fixtures/`.

Este documento lista o que precisa mudar no texto. O artigo **ainda não foi alterado**.

Para gerar os valores:

```
./venv/bin/python scripts/analisar_imagens.py tests/fixtures/              # Gauss 15×15
./venv/bin/python scripts/analisar_imagens.py tests/fixtures/ --sem-gauss  # cenário 1 "antes"
./venv/bin/pytest tests/test_tabela1.py -v
```

---

## 1. Valores numéricos divergentes

### 1.1 Cenário 2 (Reflexo em Canteiro): μ diferente do publicado

| | μ | λ | Gc | Gct | d | GcR | μER | Estado |
|---|---|---|---|---|---|---|---|---|
| Artigo | 0.3755 | 0.0886 | 0.2869 | −0.5359 | 0.8920 | 0.1080 | 0.5540 | PARACOMPLETO |
| **Sistema** | **0.3698** | 0.0886 | **0.2812** | **−0.5416** | **0.9000** | **0.1000** | **0.5500** | PARACOMPLETO |

- **Onde:** Tabela 1, linha 2, e o parágrafo do cenário 2 (μ, Gct, d, GER e μER citados no texto).
- **Causa provável:** a versão do `ultralytics` não estava fixada no `requirements.txt`. Os pesos do modelo são os mesmos desde 26/05. Agora a versão está fixada em `ultralytics==8.4.161`.
- **Figura 2:** precisa ser regerada, porque o texto sobreposto mostra `YOLO (mu): 0.3755`.
- O estado lógico e a conclusão do cenário não mudam.

Os cenários 1 (antes e depois do ajuste) e 3 batem exatamente com o sistema.

---

## 2. Contradições entre o texto e o sistema

### 2.1 Cenário 3: "o que indica que a pista de fato não se encontrava seca"
- **Problema:** uma pista seca (`localNaoAlagado.jpeg`, câmera de monitoramento) gera λ = 0,1322, praticamente igual ao λ = 0,1313 do cenário 3. Um λ baixo **não** indica pista molhada.
- **Sugestão:** "…uma baixa evidência desfavorável (λ = 0,1313), insuficiente para refutar a hipótese de alagamento."

### 2.2 Cenário 3: "emitiu um aviso de 'Dúvida/Alerta Técnico' para auditoria humana"
- **Problema:** com μ = 0 a cobertura é 0% (nível `SEM_ALAGAMENTO`). O sistema não registra alagamento e **não emite aviso**. O aviso de auditoria só existe quando há cobertura detectada e o estado é de dúvida.
- **Sugestão:** "…classificou a leitura como indefinida (paracompleta) em vez de confirmar falsamente a ausência de alagamento."

### 2.3 Cenário 2: "o sistema barrou de forma eficiente o disparo do alarme indevido"
- **Problema:** a cobertura detectada é de 1,86% (nível `SEM_ALAGAMENTO`). Esse limiar de cobertura já impediria o alarme sozinho, com ou sem LPA2v. O texto atribui o bloqueio à lógica paraconsistente.
- **Sugestão:** atribuir à LPA2v apenas o que ela fez, isto é, posicionar a leitura perto da neutralidade (μER = 0,5500). Outra opção é citar que a cobertura estava abaixo do limiar de alerta.

### 2.4 Cenário 1 (pós-ajuste): "o IPP da Defesa Civil foi devidamente ajustado para 'Moderado'"
- **Problema:** no sistema, a classificação do IPP (`BAIXO`/`MODERADO`/`ALTO`/`CRITICO`) vem só do IPP base: histórico de ocorrências, cobertura média e altitude da câmera (`ipp_service.calcular_ipp`). O μER altera o valor do IPP ajustado, mas **nunca muda a classificação**. O "Moderado" desse frame é o nível de cobertura (25,35%), não o IPP.
- **Sugestão:** "…a cobertura detectada (25,35%) classificou o ponto como nível Moderado, e o IPP foi ponderado pelo μER." Outra opção é fazer a classificação usar o IPP ajustado no código, antes de manter a frase.

### 2.5 Premissa do Especialista 2 (Materiais e Métodos): λ "busca a ausência de superfícies lisas típicas de alagamentos"
- **Problema:** a premissa "água = lisa, pista seca = texturizada" não se confirmou nos ensaios complementares:
  - A água com chuva ou turbulência gera arestas. O próprio cenário 1 mostra isso, com λ = 1,0 sem filtro.
  - As pistas secas filmadas por câmeras de monitoramento (baixa resolução, compressão) são as superfícies **mais lisas** do conjunto.
- **Decisão tomada:** manter o λ atual e declarar a limitação (opção A). Os textos sugeridos estão na seção 4.

### 2.6 Multiplicador do IPP não especificado
- **Problema:** o texto diz que o μER "atua como multiplicador paramétrico ajustando o IPP", mas não dá a forma. O código agora usa `IPP_ajustado = IPP × 2·μER`: fator neutro (1,0) quando μER = 0,5, que amplifica acima de 0,5 e atenua abaixo.
- **Sugestão:** incluir a equação em Materiais e Métodos. **Confirmar com o coautor** se essa é a forma pretendida.

### 2.7 "dois algoritmos especialistas rodando em paralelo"
- **Problema:** no código, os especialistas rodam em sequência (YOLO, depois OpenCV). São independentes, mas não paralelos.
- **Sugestão:** "…dois algoritmos especialistas independentes…"

---

## 3. Correções de fórmula, notação e forma

1. **Fórmula quebrada (2 ocorrências):** `μER = GcR + 12` aparece na Introdução e em Materiais e Métodos, porque a barra da fração se perdeu. O correto é **μER = (GcR + 1) / 2**.
2. **Notação inconsistente:** a Introdução usa `GcR`, enquanto o Resumo, o Abstract, a Tabela 1 e a discussão usam `𝐺ER`. Escolher um só.
3. **Fórmula da distância ausente:** `d` aparece na Tabela 1 e em toda a discussão, mas nunca é definido. Incluir em Materiais e Métodos, junto de Gc e Gct:
   - d = √((1 − |Gc|)² + Gct²)
4. **Regra do ParaExtrctr não enunciada:** hoje ela só aparece em prosa ("excedeu o limite unitário de consistência"). Incluir:
   - d ≥ 1 → GcR = 0
   - d < 1 e Gc > 0 → GcR = 1 − d
   - d < 1 e Gc < 0 → GcR = d − 1
5. **Limites do reticulado não informados:** a classificação dos estados usa |Gc| e |Gct| com limite 0,3 (`ParaAnalisador(limite_certeza=0.3, limite_contradicao=0.3)`). Informar esses valores, porque sem eles os estados da Tabela 1 não podem ser reproduzidos.
6. **Configuração do cenário 1 "antes":** deixar explícito que a primeira rodada usou Canny **sem** filtro Gaussiano (confirmado: é essa configuração que gera λ = 1,0000).
7. **Frase truncada em Materiais e Métodos:** "…extraindo informações que comporão uma anotação (An) que, através de equações paraconsistentes, " termina no meio.
8. **Separador decimal misto na Tabela 1:** as colunas μ a Gct usam ponto (0.9461) e as colunas d a μER usam vírgula (1,3380). Padronizar com vírgula.
9. **Erros de digitação na Introdução:** "**A** algoritmo NAP" deve ser "**O** algoritmo NAP", e há uma vírgula duplicada em "(μER), , obtido por".
10. **Contagem de cenários:** o texto fala em "três cenários" e a Tabela 1 tem quatro linhas (o cenário 1 aparece duas vezes). Vale explicar isso na legenda da tabela.

---

## 4. Textos sugeridos (opção A: manter λ e declarar a limitação)

**Parágrafo de limitação** (no fim de Resultados e Discussão):

> Cabe destacar uma limitação do Especialista 2. A métrica de densidade de arestas assume que a lâmina d'água produz uma superfície lisa e que o pavimento seco apresenta textura. Ensaios complementares mostraram que essa premissa nem sempre se sustenta. Frames de vias secas capturados por câmeras de monitoramento, com baixa resolução e forte compressão, resultaram em evidência desfavorável (λ ≈ 0,13) equivalente à do cenário de falha de detecção. Por outro lado, a turbulência provocada por chuva e veículos introduz arestas na superfície da água, como observado no Cenário 1. Assim, isoladamente, o λ não discrimina com segurança pavimento seco de pavimento alagado. Nesses casos, o NAP posiciona corretamente a leitura em estado de indefinição (paracompleto) em vez de produzir uma conclusão falsa, o que reforça o papel da LPA2v como salvaguarda frente a especialistas imperfeitos.

**Trabalhos futuros** (substitui a última frase da Conclusão):

> Como trabalhos futuros, sugere-se a reformulação do Especialista 2 com base em comparação com uma referência: para cada câmera fixa, o grau de evidência desfavorável passaria a medir a persistência das estruturas da via seca, como faixas de sinalização e meio-fio, dentro de uma região de interesse da pista. A validação deverá usar pares de imagens seca/alagada da mesma câmera e contemplar condições noturnas e de neblina severa.

---

## 5. O que o artigo afirma e agora é verdade no código

Estes pontos não pedem mudança no texto, só confirmação:

- **Retenção de alertas espúrios:** o estado INCONSISTENTE retém o alerta de emergência. Antes, o alerta era criado independentemente da LPA2v. Hoje só o estado VERDADEIRO gera emergência, e os estados de dúvida geram um alerta técnico com o alagamento registrado como `em_verificacao`.
- **Extração do efeito da contradição:** `d`, `GcR` e `μER` agora são calculados pelo ParaExtrctr (`app/services/paraconsistent.py`).
- **Reprodutibilidade:** os cenários 1 e 3 são reproduzidos exatamente a partir das imagens, e o cenário 2 com os valores da seção 1.1.
