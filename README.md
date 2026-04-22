# RuaLivreIA

> Sistema inteligente de monitoramento e detecção de alagamentos urbanos em tempo real, desenvolvido com visão computacional, lógica paraconsistente e análise geoespacial.

[![Python](https://img.shields.io/badge/Python-3.12-blue?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![YOLOv11](https://img.shields.io/badge/YOLOv11-Segmentation-00A3E0)](https://docs.ultralytics.com/)

---

## 📋 Sobre o projeto

O **RuaLivreIA** é um sistema desenvolvido na FATEC Praia Grande como Trabalho de Graduação do curso de Desenvolvimento de Software Multiplataforma (DSM). O projeto monitora alagamentos urbanos em tempo real usando câmeras de via pública, aplicando inteligência artificial (YOLOv11 com segmentação por instância) combinada com:

- **Cotas altimétricas** — contextualiza geograficamente a detecção baseado na altitude do ponto monitorado
- **Índice de Periculosidade por Ponto (IPP)** — métrica própria que combina altitude, frequência histórica e cobertura de água
- **Lógica Paraconsistente Anotada (LPA2v)** — camada de decisão que lida com evidências contraditórias e insuficientes, desenvolvida pelo Prof. João Inácio da Silva Filho (UNISANTA/EPUSP)

**Área inicial de atuação:** Município de Praia Grande–SP, com arquitetura preparada para expansão a toda a Baixada Santista.

---

## 🏗️ Arquitetura

```
Câmera (RTSP/Webcam) → camera_client.py → API FastAPI → YOLO + LPA2v + IPP
                                              ↓
                                       PostgreSQL
                                              ↓
                              React (Web) + Kotlin (Mobile)
```

---

## 🛠️ Stack tecnológica

| Camada | Tecnologia |
|---|---|
| **Backend** | FastAPI, SQLAlchemy, Pydantic, JWT |
| **Banco de dados** | PostgreSQL 16 |
| **Inteligência Artificial** | YOLOv11 (Ultralytics), OpenCV, PyTorch |
| **Lógica de decisão** | LPA2v (Lógica Paraconsistente Anotada) |
| **Captura de câmera** | OpenCV + RTSP / Webcam |
| **Frontend Web** | React + TypeScript |
| **Mobile** | Kotlin (Android) |

---

## ⚙️ Requisitos

- Python **3.12** ou superior
- PostgreSQL **16** instalado localmente
- Git
- Webcam ou câmera IP (opcional, para testes de captura)

---

## 🚀 Como rodar o projeto

### 1. Clone o repositório

```bash
git clone https://github.com/seu-usuario/rualivreia.git
cd rualivreia
```

### 2. Crie e ative o ambiente virtual

**Windows:**
```powershell
python -m venv .venv
.venv\Scripts\activate
```

**Linux/macOS:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Instale as dependências

```bash
pip install -r requirements.txt
```

### 4. Configure o banco de dados

Crie o banco no PostgreSQL via pgAdmin ou psql:

```sql
CREATE DATABASE rualivreia;
```

Depois execute o script SQL de criação das tabelas (veja `docs/init.sql` ou copie do arquivo de configuração do projeto).

### 5. Configure as variáveis de ambiente

Crie um arquivo `.env` na raiz do projeto:

```env
DATABASE_URL=postgresql://postgres:SUA_SENHA@localhost:5432/rualivreia
SECRET_KEY=sua_chave_secreta_aqui
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
MODEL_PATH=ml_models/rualivreia_flood_v1.pt
CONFIDENCE_THRESHOLD=0.25
APP_NAME=RuaLivreIA
DEBUG=True
```

### 6. Adicione o modelo YOLO

Coloque o arquivo `rualivreia_flood_v1.pt` na pasta `ml_models/`.

### 7. Rode a API

```bash
uvicorn app.main:app --reload --port 8000
```

Acesse:
- **API:** http://localhost:8000
- **Documentação Swagger:** http://localhost:8000/docs
- **Documentação ReDoc:** http://localhost:8000/redoc

### 8. Rode o cliente de câmera (opcional)

Em outro terminal, com o ambiente virtual ativado:

```bash
# Listar câmeras disponíveis
python camera_client.py --check

# Webcam
python camera_client.py --camera 0

# Câmera IP (RTSP)
python camera_client.py --rtsp rtsp://192.168.1.10:554/stream

# Analisar a cada 10 segundos
python camera_client.py --camera 0 --fps 10
```

> **Importante:** antes de rodar o `camera_client.py`, edite as credenciais diretamente no topo do arquivo (variáveis `EMAIL`, `SENHA` e `CAMERA_ID`) com um usuário previamente cadastrado via `/auth/register`.

---

## 📚 Documentação da API

Com a API rodando, toda a documentação interativa está disponível em:

- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc

### Endpoints principais

| Método | Rota | Descrição |
|---|---|---|
| `POST` | `/auth/register` | Registra novo usuário |
| `POST` | `/auth/login` | Autentica e retorna JWT |
| `POST` | `/flood/analyze/{camera_id}` | Analisa frame com IA + LPA2v + IPP |
| `GET` | `/flood/alagamentos` | Lista alagamentos ativos |
| `GET` | `/flood/ipp` | Ranking de periculosidade das câmeras |
| `GET` | `/dashboard/stats` | Estatísticas gerais |

---

## 📁 Estrutura do projeto

```
rualivreia/
├── app/
│   ├── auth/              # Autenticação JWT
│   ├── database/          # Conexão com PostgreSQL
│   ├── models/            # Modelos SQLAlchemy
│   ├── routes/            # Endpoints da API
│   ├── schemas/           # Validação Pydantic
│   ├── services/          # Lógica de negócio
│   │   ├── ai_service.py           # YOLO
│   │   ├── detection_service.py    # Processamento de frames
│   │   ├── altitude_service.py     # Cotas altimétricas
│   │   ├── ipp_service.py          # Índice de Periculosidade
│   │   └── paraconsistent.py       # LPA2v
│   ├── utils/             # Utilitários
│   ├── config.py          # Configurações
│   └── main.py            # Entry point
├── ml_models/             # Modelos YOLO treinados
├── camera_client.py       # Cliente de captura (webcam/RTSP)
├── requirements.txt
└── .env
```

---

## 👥 Equipe

Projeto desenvolvido por alunos do curso de **Desenvolvimento de Software Multiplataforma** da **FATEC Praia Grande**:

- Amanda Araujo Lima
- Carlos Eduardo de Andrade Campolongo
- Frank Augusto Neri
- Isabela Vitoria Marchesoni Serra

**Orientadora:** Prof.ª Eulaliane

---

## 📖 Referências científicas

- DA SILVA FILHO, J. I. *Métodos de Aplicações da Lógica Paraconsistente Anotada LPA2v*. Tese de Doutorado — EPUSP, 1999.
- DA SILVA FILHO, J. I.; ABE, J. M.; LAMBERT-TORRES, G. *Inteligência Artificial com as Redes de Análises Paraconsistentes*. São Paulo: LTC, 2008.
- NPH-UNISANTA — Núcleo de Pesquisas Hidrodinâmicas da Universidade Santa Cecília.
- IBGE — Instituto Brasileiro de Geografia e Estatística.

---

<p align="center">
  Feito com 💙 na Baixada Santista
</p>
