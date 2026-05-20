# RuaLivreIA

> API de monitoramento de alagamentos urbanos em tempo real com visão computacional, cotas altimétricas e lógica paraconsistente — focada no município de Praia Grande–SP.

[![Python](https://img.shields.io/badge/Python-3.12-blue?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![YOLOv11](https://img.shields.io/badge/YOLOv11-Segmentation-00A3E0)](https://docs.ultralytics.com/)

| Componente | Repositório | Tag atual |
|---|---|---|
| API + IA   | [Frank1br/projetoRuaLivreIA](https://github.com/Frank1br/projetoRuaLivreIA)         | `v1.1.0` |
| App mobile | [Frank1br/projetoRuaLivreMobile](https://github.com/Frank1br/projetoRuaLivreMobile) | `v1.0.0` |

---

## Sobre o projeto

O **RuaLivreIA** é um sistema desenvolvido na FATEC Praia Grande como Trabalho de Graduação do curso de Desenvolvimento de Software Multiplataforma (DSM). O sistema recebe frames de câmeras (webcam ou RTSP), aplica detecção de água por IA e devolve uma análise de risco que combina três camadas:

1. **Detecção visual (YOLOv11)** — segmentação por instância que mede a cobertura de água no frame em percentual
2. **Cota altimétrica** — a altitude do ponto monitorado calibra o risco (áreas mais baixas têm fator de risco maior)
3. **Lógica Paraconsistente Anotada LPA2v** — camada de decisão que pondera evidências contraditórias e insuficientes antes de emitir alertas

O resultado de cada análise inclui o nível de alagamento, o score ajustado pela altitude, a análise paraconsistente e o Índice de Periculosidade por Ponto (IPP).

---

## O que foi entregue na v1.1.0

### Segurança

| Item | Antes | Depois |
|---|---|---|
| CORS | `allow_origins=["*"]` com `allow_credentials=True` | Lista estrita, `allow_credentials=False` |
| `/auth/login` | Sem proteção contra brute-force | Rate limit **5/min por IP** (slowapi) |
| `/auth/register` | Sem proteção | Rate limit **10/min por IP** |
| `/flood/analyze/{camera_id}` | **Anônimo** (qualquer um podia subir frame) | Exige token de admin |
| Validação de email | `str` genérico (aceitava "Frank") | `EmailStr` (Pydantic) — rejeita malformado no schema |

### Endpoints novos / expandidos

- **`/dashboard/stats`** ganhou `total_bairros_monitorados` (COUNT DISTINCT de bairros nas câmeras) — base da métrica de cobertura urbana exibida no app mobile.
- **`/flood/alagamentos`** agora retorna `latitude`, `longitude`, `bairro`, `municipio` (puxados da câmera associada via `joinedload`). Antes, o app não tinha como plotar alagamentos no mapa.
- **`AlagamentoResponse`** ganhou os 4 campos opcionais acima.

### Infraestrutura

- `app/limiter.py` separado para evitar import circular.
- `requirements.txt`: adicionados `slowapi` e `email-validator`.

---

## Arquitetura

```
Câmera (RTSP / Webcam)
        │
        ▼
camera_client.py  ──────────────────────────────────────────────────────┐
  • YOLO local (máscaras em tempo real)                                  │
  • HUD com altitude, LPA2v e IPP                                        │
  • Renova JWT automaticamente                                            │
        │  POST /flood/analyze/{camera_id}                               │
        ▼                                                                │
API FastAPI (app/)                                                       │
  • YOLOv11 (detecção server-side)                                       │
  • altitude_service  →  Open-Elevation API / Google Elevation API       │
  • ipp_service       →  IPP = (1/altitude) × freq_histórica × cobertura│
  • paraconsistent    →  LPA2v (Gc, Gct, estado lógico)                 │
        │                                                                │
        ▼                                                                │
PostgreSQL 16  ◄─────────────────────────────────────────────────────────┘
  Tabelas: camera, alagamento, deteccao_ia, alerta,
           nivel_risco, historico_alagamento, log_ia,
           regiao, usuario
```

---

## Stack

| Camada | Tecnologia |
|---|---|
| Backend | FastAPI 0.115, Uvicorn |
| ORM / Banco | SQLAlchemy 2.0, PostgreSQL 16, psycopg2 |
| Validação | Pydantic v2 |
| Autenticação | JWT (python-jose), bcrypt (passlib) |
| IA / Visão | YOLOv11 (Ultralytics), OpenCV, PyTorch |
| Altitude | Open-Elevation API (gratuita) / Google Elevation API (opcional) |
| Lógica | LPA2v — Da Silva Filho, 1999 |

---

## Configuração e instalação

### 1. Clone e ambiente virtual

```bash
git clone https://github.com/Frank1br/projetoRuaLivreIA.git
cd projetoRuaLivreIA

python3 -m venv .venv
source .venv/bin/activate          # Linux/macOS
# .venv\Scripts\activate           # Windows

pip install -r requirements.txt
```

### 2. Banco de dados

```sql
-- psql ou pgAdmin
CREATE DATABASE rualivreia;
```

O SQLAlchemy cria as tabelas automaticamente na primeira execução via `Base.metadata.create_all`.

### 3. Variáveis de ambiente

Crie `.env` na raiz:

```env
DATABASE_URL=postgresql://postgres:SENHA@localhost:5432/rualivreia
SECRET_KEY=chave_secreta_longa_e_aleatoria
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
MODEL_PATH=ml_models/rualivreia_flood_v1.pt
CONFIDENCE_THRESHOLD=0.25
APP_NAME=RuaLivreIA
DEBUG=True

# Opcional — melhora a precisão da altitude. Se ausente, usa Open-Elevation (gratuita).
GOOGLE_ELEVATION_API_KEY=
```

### 4. Modelo YOLO

Coloque o arquivo `rualivreia_flood_v1.pt` em `ml_models/`.

### 5. Iniciar a API

```bash
uvicorn app.main:app --reload --port 8000
```

| URL | Descrição |
|---|---|
| `http://localhost:8000` | Health check raiz |
| `http://localhost:8000/docs` | Swagger UI (interativo) |
| `http://localhost:8000/redoc` | ReDoc |

---

## Autenticação

A API usa **JWT Bearer Token**. Todos os endpoints (exceto `/auth/register` e `/auth/login`) exigem o header:

```
Authorization: Bearer <token>
```

Endpoints de escrita em câmeras e o `/flood/analyze` exigem `nivel_acesso: "admin"`. Endpoints de leitura aceitam qualquer usuário autenticado.

**Rate limit (slowapi, por IP):**

| Endpoint | Limite |
|---|---|
| `POST /auth/login` | 5 / minuto |
| `POST /auth/register` | 10 / minuto |

O email é validado por `EmailStr` (Pydantic) — emails malformados são rejeitados no schema antes de chegar ao banco.

### Fluxo

```
POST /auth/register  →  cria conta (nivel_acesso sempre "usuario")
POST /auth/login     →  retorna access_token
GET  /auth/me        →  dados do usuário logado
```

#### `POST /auth/register`

```json
{
  "nome": "Frank Oliveira",
  "email": "frank@email.com",
  "senha": "minimo6caracteres"
}
```

> O campo `nivel_acesso` é ignorado. Todo registro cria um usuário comum. Promoção para admin é feita diretamente no banco pelo administrador do sistema.

#### `POST /auth/login`

```json
{ "email": "frank@email.com", "senha": "minimo6caracteres" }
```

Resposta:

```json
{ "access_token": "eyJ...", "token_type": "bearer" }
```

---

## Endpoints — Câmeras

Base: `/cameras`  |  Leitura: usuário autenticado  |  Escrita: admin

### `GET /cameras/`
Lista todas as câmeras cadastradas com seus dados geográficos.

### `GET /cameras/{camera_id}`
Detalhe de uma câmera.

### `POST /cameras/`
Cadastra uma câmera. Se `latitude` e `longitude` forem informados sem `altitude_m`, a altitude é buscada automaticamente na Open-Elevation API e persistida.

```json
{
  "regiao_id": 1,
  "endereco_rtsp": "rtsp://192.168.1.10:554/stream",
  "localizacao": "Av. Presidente Kennedy, 1000",
  "latitude": -24.0055,
  "longitude": -46.4022,
  "bairro": "Boqueirao",
  "municipio": "Praia Grande"
}
```

### `PATCH /cameras/{camera_id}/status`
Atualiza status: `"ativo"`, `"inativo"` ou `"manutencao"`.

### `PATCH /cameras/{camera_id}/localizacao`
Atualiza coordenadas geográficas (lat, lon, altitude_m, bairro, municipio).

### `GET /cameras/{camera_id}/altitude`
Retorna altitude, classificação de risco altimétrico e se a câmera está dentro dos limites geográficos de Praia Grande.

```json
{
  "camera_id": 2,
  "altitude_m": 2.0,
  "altitude_no_banco": 2.0,
  "risco_altimetrico": { "nivel": "CRITICO", "cor": "vermelho", "descricao": "..." },
  "dentro_praia_grande": true,
  "latitude": -24.0055,
  "longitude": -46.4022,
  "bairro": "Boqueirao",
  "municipio": "Praia Grande"
}
```

### `POST /cameras/{camera_id}/sync-altitude`
Busca a altitude via API externa e salva no banco. Útil para câmeras que foram cadastradas sem altitude.

### `POST /cameras/sync-altitudes`
Sincronização em lote: busca e persiste altitude de todas as câmeras que têm lat/lon mas `altitude_m` nulo. Indicado para rodar após o primeiro deploy.

---

## Endpoints — Detecção e Alagamento

Base: `/flood`

### `POST /flood/analyze/{camera_id}` · 🔒 admin

Endpoint principal do sistema. Recebe um frame de imagem (`multipart/form-data`), executa o pipeline completo e retorna a análise consolidada. **Requer `nivel_acesso: "admin"`** — destinado a clientes de câmera autenticados, não a usuários finais.

**Pipeline interno:**

```
1. YOLO v11  →  coverage_percent, confidence, regions_detected
2. Altitude   →  lê do banco → API externa → estimativa por bairro → padrão 3m
3. Score ajustado  =  coverage_percent × fator_risco_altimétrico
4. Histórico  →  total de alagamentos nos últimos 30 dias
5. LPA2v      →  combina evidência visual + histórica + confiança
6. IPP        →  (1 / altitude_m) × freq_histórica × cobertura_média
7. IPP ajustado  =  IPP_base × (1 + grau_certeza_LPA)
```

**Resposta:**

```json
{
  "camera_id": 2,
  "coverage_percent": 34.5,
  "confidence": 0.812,
  "regions_detected": 3,
  "nivel": "MODERADO",
  "cor": "amarelo",
  "tempo_processamento_ms": 312.4,
  "altitude": {
    "metros": 2.0,
    "fator_risco": 2.5,
    "classificacao": "CRITICO",
    "descricao": "Area muito baixa, alto risco de alagamento"
  },
  "score_ajustado": 86.25,
  "analise_paraconsistente": {
    "mu": 0.6142,
    "lambda": 0.3858,
    "grau_certeza": 0.2284,
    "grau_contradicao": -0.0,
    "estado_logico": "QUASE_VERDADEIRO_PARACOMPLETO",
    "recomendacao": "Provavel alagamento mas faltam evidencias",
    "evidencias": { "visual": {...}, "historica": {...}, "confianca_modelo": {...} }
  },
  "ipp": {
    "base": 5.75,
    "ajustado": 7.063,
    "classificacao": "ALTO"
  }
}
```

### `GET /flood/alagamentos`
Lista os 50 alagamentos ativos mais recentes com coordenadas geográficas vindas da câmera associada (`joinedload`).

```json
[
  {
    "id": 14,
    "camera_id": 2,
    "regiao_id": 1,
    "nivel_agua": 34.5,
    "confianca": 0.812,
    "status": "ativo",
    "data_hora": "2026-05-19T14:30:00",
    "latitude": -24.0055,
    "longitude": -46.4022,
    "bairro": "Boqueirao",
    "municipio": "Praia Grande"
  }
]
```

Os 4 campos geográficos podem vir `null` se a câmera associada não tiver lat/lon/bairro/município cadastrados.

### `GET /flood/alagamentos/{alagamento_id}`
Detalhe de um alagamento.

### `PATCH /flood/alagamentos/{alagamento_id}/resolver`
Marca um alagamento como resolvido (`status: "resolvido"`).

### `GET /flood/ipp/{camera_id}`
Calcula e retorna o IPP atual de uma câmera com todos os fatores detalhados.

```json
{
  "ipp": 5.75,
  "classificacao": "ALTO",
  "cor": "laranja",
  "camera_id": 2,
  "fatores": {
    "altitude_m": 2.0,
    "fator_risco_altimetrico": 2.5,
    "frequencia_historica": 0.46,
    "cobertura_media_percent": 25.0,
    "dias_analisados": 30
  }
}
```

### `GET /flood/ipp`
Ranking de todas as câmeras ativas ordenado pelo IPP (da mais para a menos perigosa). Usado para priorização de obras e alocação da Defesa Civil.

### `GET /flood/paraconsistent/{camera_id}`
Retorna a análise LPA2v da última detecção registrada para a câmera.

---

## Endpoints — Dashboard

Base: `/dashboard`  |  Requer autenticação

### `GET /dashboard/stats`
Estatísticas gerais em tempo real.

```json
{
  "total_alagamentos_ativos": 3,
  "total_cameras_ativas": 8,
  "total_alertas_hoje": 2,
  "total_bairros_monitorados": 6,
  "alagamentos_por_regiao": [
    { "regiao": "Boqueirao", "total": 2 },
    { "regiao": "Guilhermina", "total": 1 }
  ]
}
```

`total_bairros_monitorados` é `COUNT DISTINCT(Camera.bairro)` ignorando nulos e vazios — usado pelo app mobile como denominador da métrica de cobertura urbana ("X de Y bairros com alagamento ativo").

### `GET /dashboard/historico?dias=30`
Série histórica diária de alagamentos com média de cobertura de água. `dias` aceita 1–365.

```json
[
  { "data": "2026-05-15", "total_ocorrencias": 4, "nivel_agua_medio": 28.5 },
  { "data": "2026-05-18", "total_ocorrencias": 1, "nivel_agua_medio": 12.0 }
]
```

### `GET /dashboard/alertas?limit=20`
Lista os alertas mais recentes. `limit` aceita 1–100.

---

## Lógica de risco — Cotas altimétricas

A altitude de cada ponto monitorado determina um **fator de risco** que amplifica o score de detecção da IA. A hierarquia de busca de altitude é:

```
1. Campo altitude_m da câmera no banco (fonte primária)
2. Google Elevation API (se GOOGLE_ELEVATION_API_KEY configurada)
3. Open-Elevation API (gratuita, sem chave)
4. Tabela de referência por bairro de Praia Grande
5. Altitude padrão: 3m (média IBGE para Praia Grande)
```

**Tabela de fatores de risco:**

| Altitude | Classificação | Fator | Bairros referência |
|---|---|---|---|
| 0 – 3m | CRÍTICO | 2.5× | Boqueirão, Guilhermina, Ocian, Tupi, Mirim |
| 3 – 6m | ALTO | 2.0× | Solemar, Flórida, Cidade Ocian, Samambaia |
| 6 – 10m | MODERADO | 1.5× | Tude Bastos, Caiçara, Campo Verde |
| 10 – 20m | BAIXO | 1.0× | Jequitibá, áreas internas |
| > 20m | MÍNIMO | 0.7× | Serra do Mar |

**Score ajustado** = `coverage_percent × fator_risco`

---

## Lógica de risco — IPP (Índice de Periculosidade por Ponto)

Métrica própria do sistema para rankear pontos críticos da cidade:

```
IPP = (1 / altitude_m) × freq_histórica × cobertura_média
```

- `freq_histórica` — proporção de dias com alagamento nos últimos N dias (0.0 a 1.0)
- `cobertura_média` — média do percentual de água detectado nos últimos N dias (0 a 100)

**Classificação:**

| IPP | Nível |
|---|---|
| ≥ 10 | CRÍTICO |
| ≥ 5 | ALTO |
| ≥ 1 | MODERADO |
| > 0 | BAIXO |
| = 0 | SEM DADOS |

**Referência de escala:** câmera na orla (2m), alagando diariamente com 80% de cobertura → IPP = 40.

---

## Lógica de risco — LPA2v (Lógica Paraconsistente Anotada)

Baseada em Da Silva Filho (1999). Combina três fontes de evidência antes de confirmar um alagamento:

| Fonte | Peso | Como é calculada |
|---|---|---|
| Evidência visual (YOLO) | 50% | `coverage_percent × confidence` |
| Evidência histórica | 25% | frequência de alagamentos nos últimos 30 dias |
| Confiança do modelo | 25% | score de confiança do YOLO |

**Graus calculados:**
- `Gc = μ − λ` (grau de certeza, −1 a +1)
- `Gct = μ + λ − 1` (grau de contradição, −1 a +1)

**Estados lógicos possíveis:**

| Estado | Significado |
|---|---|
| VERDADEIRO | Alagamento confirmado com alta certeza |
| FALSO | Sem alagamento com alta certeza |
| INCONSISTENTE | Evidências contraditórias — verificação necessária |
| PARACOMPLETO | Evidências insuficientes — ativar sensores adicionais |
| QUASE_VERDADEIRO_INCONSISTENTE | Provável alagamento, mas há contradição |
| QUASE_VERDADEIRO_PARACOMPLETO | Provável alagamento, mas faltam evidências |
| QUASE_FALSO_INCONSISTENTE | Provavelmente sem alagamento, mas há contradição |
| QUASE_FALSO_PARACOMPLETO | Provavelmente sem alagamento, mas faltam dados |

---

## Banco de dados — Modelo relacional

```
regiao ──────────────────────────────────┐
   │                                     │
   └──< camera >──────────────────────── alagamento >──── alerta
              │                               │
              └──< deteccao_ia >──────────────┘
              │                               │
              └──< log_ia              historico_alagamento
```

**Tabelas principais:**

| Tabela | Descrição |
|---|---|
| `camera` | Câmeras cadastradas com lat, lon, altitude_m, bairro, municipio |
| `deteccao_ia` | Cada frame processado pelo YOLO (coverage, confidence) |
| `alagamento` | Evento de alagamento detectado, vinculado à câmera e detecção |
| `alerta` | Alertas gerados para alagamentos MODERADO e SEVERO |
| `nivel_risco` | Tabela de referência com faixas e cores de risco |
| `historico_alagamento` | Evolução temporal de um alagamento |
| `log_ia` | Log de cada inferência (tempo, erro, descrição) |
| `regiao` | Divisão geográfica da cidade |
| `usuario` | Usuários do sistema com `nivel_acesso` (usuario/admin) |

---

## Cliente de câmera — `camera_client.py`

Script de captura que conecta uma câmera local ou RTSP à API. Roda o YOLO localmente para desenhar as máscaras de segmentação em tempo real e envia frames para a API no intervalo configurado.

**Uso:**

```bash
# Webcam padrão (índice 0), envia a cada 5 segundos
python camera_client.py

# Segunda webcam
python camera_client.py --camera 1

# Câmera RTSP
python camera_client.py --rtsp rtsp://192.168.1.10:554/stream

# Intervalo personalizado (10 segundos)
python camera_client.py --fps 10

# Listar câmeras disponíveis no sistema
python camera_client.py --check

# Sem YOLO local (apenas envia frames, sem máscaras na tela)
python camera_client.py --no-model

# API em servidor remoto
python camera_client.py --api http://192.168.1.5:8000 --camera-id 2
```

**O que aparece na tela:**
- Máscara semi-transparente sobre as regiões de água detectadas
- HUD lateral com: nível de alagamento, cobertura %, cota altimétrica, estado LPA2v (Gc, Gct, recomendação) e IPP ajustado
- Renovação automática do JWT a cada 50 minutos

**Configuração no topo do arquivo:**

```python
API_URL    = "http://localhost:8000"
CAMERA_ID  = 1          # ID da câmera cadastrada no banco
EMAIL      = "..."
SENHA      = "..."
MODEL_PATH = "ml_models/rualivreia_flood_v1.pt"
CONFIDENCE = 0.25
```

---

## Estrutura do projeto

```
projetoRuaLivreIA/
├── app/
│   ├── auth/
│   │   ├── dependencies.py     # get_current_user, require_admin
│   │   └── jwt_handler.py      # hash, verify, create/decode token
│   ├── database/
│   │   ├── base.py             # declarative_base
│   │   └── connection.py       # engine, SessionLocal, get_db
│   ├── models/
│   │   └── models.py           # todos os modelos SQLAlchemy
│   ├── routes/
│   │   ├── auth_routes.py      # /auth/*
│   │   ├── camera_routes.py    # /cameras/*
│   │   ├── flood_routes.py     # /flood/*
│   │   └── dashboard_routes.py # /dashboard/*
│   ├── schemas/
│   │   └── schemas.py          # todos os schemas Pydantic
│   ├── services/
│   │   ├── ai_service.py           # carrega YOLO e executa inferência
│   │   ├── detection_service.py    # processa frame, classifica nível
│   │   ├── altitude_service.py     # cotas, Open-Elevation, bairros PG
│   │   ├── ipp_service.py          # cálculo e ranking IPP
│   │   ├── paraconsistent.py       # LPA2v (ParaAnalisador, Monitor)
│   │   ├── alert_service.py        # criação de alertas
│   │   └── validators.py           # validações compartilhadas
│   ├── utils/
│   │   └── logger.py
│   ├── config.py               # Settings (pydantic-settings, .env)
│   └── main.py                 # FastAPI app, middlewares, routers
├── ml_models/
│   └── rualivreia_flood_v1.pt  # modelo YOLOv11 treinado
├── camera_client.py            # cliente de captura
├── requirements.txt
├── Dockerfile
└── .env
```

---

## Níveis de acesso

| Perfil | Acesso |
|---|---|
| `usuario` | Leitura de alagamentos, câmeras, dashboard e análise paraconsistente |
| `admin` | Tudo acima + criar câmera, atualizar status/localização, sincronizar altitudes, `/flood/analyze` |

---

## Tags / Releases

- API · `v1.1.0` → https://github.com/Frank1br/projetoRuaLivreIA/releases/tag/v1.1.0
- Mobile · `v1.0.0` → https://github.com/Frank1br/projetoRuaLivreMobile/releases/tag/v1.0.0

A `v1.0.0` da API permanece preservada como snapshot da versão anterior (pré-hardening). Veja a seção [O que foi entregue na v1.1.0](#o-que-foi-entregue-na-v110) para o delta.

---

## Referências científicas

- DA SILVA FILHO, J. I. *Métodos de Aplicações da Lógica Paraconsistente Anotada LPA2v*. Tese de Doutorado — EPUSP, 1999.
- DA SILVA FILHO, J. I.; ABE, J. M.; LAMBERT-TORRES, G. *Inteligência Artificial com as Redes de Análises Paraconsistentes*. LTC, 2008.
- NPH-UNISANTA — Núcleo de Pesquisas Hidrodinâmicas, Universidade Santa Cecília.
- IBGE — altitude média de Praia Grande: 3m.

---

## Equipe

Desenvolvido por alunos do curso de **Desenvolvimento de Software Multiplataforma** — FATEC Praia Grande, 2026.

- Amanda Araujo Lima
- Carlos Eduardo de Andrade Campolongo
- Frank Augusto Neri
- Isabela Vitoria Marchesoni Serra

**Orientadora:** Prof.ª Eulaliane
