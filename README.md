# RuaLivreIA - Backend API

API para monitoramento de alagamentos urbanos com IA.  
**FATEC Praia Grande - DSM**

## Stack

- **FastAPI** + Python 3.12
- **YOLOv11** (Instance Segmentation)
- **PostgreSQL** + PostGIS
- **JWT** para autenticação

## Setup

```bash
# 1. Criar ambiente virtual
python3 -m venv .venv
source .venv/bin/activate  # Linux/Mac
# .venv\Scripts\activate   # Windows

# 2. Instalar dependências
pip install -r requirements.txt

# 3. Configurar .env
cp .env.example .env
# Editar .env com dados do seu banco

# 4. Colocar o modelo YOLO na pasta ml_models/
# O arquivo rualivreia_flood_v1.pt deve estar em ml_models/

# 5. Rodar
uvicorn app.main:app --reload --port 8000
```

## Endpoints

### Health
| Método | Rota | Descrição |
|--------|------|-----------|
| GET | `/` | Status da API |
| GET | `/health` | Health check com status do modelo |

### Autenticação
| Método | Rota | Descrição |
|--------|------|-----------|
| POST | `/auth/register` | Registrar usuário |
| POST | `/auth/login` | Login (retorna JWT) |
| GET | `/auth/me` | Dados do usuário logado |

### Detecção de Alagamento
| Método | Rota | Descrição |
|--------|------|-----------|
| POST | `/flood/analyze/{camera_id}` | Analisar frame de câmera |
| GET | `/flood/alagamentos` | Listar alagamentos ativos |
| GET | `/flood/alagamentos/{id}` | Detalhe de um alagamento |
| PATCH | `/flood/alagamentos/{id}/resolver` | Marcar como resolvido |

### Câmeras
| Método | Rota | Descrição |
|--------|------|-----------|
| GET | `/cameras/` | Listar câmeras |
| GET | `/cameras/{id}` | Detalhe de câmera |
| POST | `/cameras/` | Cadastrar câmera (admin) |
| PATCH | `/cameras/{id}/status` | Ativar/desativar (admin) |

### Dashboard
| Método | Rota | Descrição |
|--------|------|-----------|
| GET | `/dashboard/stats` | Estatísticas gerais |
| GET | `/dashboard/historico?dias=30` | Histórico por dia |
| GET | `/dashboard/alertas?limit=20` | Alertas recentes |

## Documentação interativa

Com a API rodando, acesse:
- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc

## Consumindo a API

### React/TypeScript (Web)
```typescript
const response = await fetch('http://localhost:8000/flood/analyze/1', {
  method: 'POST',
  headers: {
    'Authorization': `Bearer ${token}`,
  },
  body: formData, // FormData com a imagem
});
const data = await response.json();
```

### Kotlin (Mobile)
```kotlin
val client = OkHttpClient()
val body = MultipartBody.Builder()
    .setType(MultipartBody.FORM)
    .addFormDataPart("image", "frame.jpg", imageFile.asRequestBody())
    .build()

val request = Request.Builder()
    .url("http://SEU_IP:8000/flood/analyze/1")
    .header("Authorization", "Bearer $token")
    .post(body)
    .build()

val response = client.newCall(request).execute()
```

## Docker

```bash
docker build -t rualivreia-api .
docker run -p 8000:8000 --env-file .env rualivreia-api
```
