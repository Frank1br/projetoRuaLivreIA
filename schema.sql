-- RuaLivreIA — Schema SQLite
-- Usado pelo Node-RED (nó Bootstrap DDL) e para referência/migração manual.
-- Execute cada bloco separado por ";" como statement independente.

CREATE TABLE IF NOT EXISTS regiao (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  nome       VARCHAR(100) NOT NULL,
  descricao  TEXT,
  geom       TEXT
);

CREATE TABLE IF NOT EXISTS camera (
  id             INTEGER PRIMARY KEY AUTOINCREMENT,
  regiao_id      INTEGER NOT NULL REFERENCES regiao(id),
  endereco_rtsp  VARCHAR(500) NOT NULL,
  localizacao    VARCHAR(200),
  status         VARCHAR(20)  DEFAULT 'ativo',
  criado_em      DATETIME     DEFAULT CURRENT_TIMESTAMP,
  latitude       REAL,
  longitude      REAL,
  altitude_m     REAL,
  bairro         VARCHAR(100),
  municipio      VARCHAR(100)
);

CREATE TABLE IF NOT EXISTS deteccao_ia (
  id                   INTEGER PRIMARY KEY AUTOINCREMENT,
  camera_id            INTEGER NOT NULL REFERENCES camera(id),
  data_hora            DATETIME DEFAULT CURRENT_TIMESTAMP,
  confianca            REAL,
  imagem_url           VARCHAR(500),
  nivel_agua_estimado  REAL
);

CREATE TABLE IF NOT EXISTS nivel_risco (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  descricao   VARCHAR(50) NOT NULL,
  cor         VARCHAR(20),
  limite_min  REAL,
  limite_max  REAL
);

CREATE TABLE IF NOT EXISTS alagamento (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  camera_id    INTEGER NOT NULL REFERENCES camera(id),
  regiao_id    INTEGER NOT NULL REFERENCES regiao(id),
  deteccao_id  INTEGER NOT NULL REFERENCES deteccao_ia(id),
  risco_id     INTEGER REFERENCES nivel_risco(id),
  data_hora    DATETIME DEFAULT CURRENT_TIMESTAMP,
  nivel_agua   REAL,
  confianca    REAL,
  localizacao  VARCHAR(200),
  status       VARCHAR(20) DEFAULT 'ativo',
  criado_em    DATETIME   DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS alerta (
  id             INTEGER PRIMARY KEY AUTOINCREMENT,
  alagamento_id  INTEGER NOT NULL REFERENCES alagamento(id),
  nivel_risco_id INTEGER REFERENCES nivel_risco(id),
  mensagem       TEXT,
  enviado        INTEGER  DEFAULT 0,
  data_envio     DATETIME
);

CREATE TABLE IF NOT EXISTS historico_alagamento (
  id             INTEGER PRIMARY KEY AUTOINCREMENT,
  alagamento_id  INTEGER NOT NULL REFERENCES alagamento(id),
  risco_id       INTEGER REFERENCES nivel_risco(id),
  nivel_agua     REAL,
  data_registro  DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS log_ia (
  id                  INTEGER PRIMARY KEY AUTOINCREMENT,
  camera_id           INTEGER NOT NULL REFERENCES camera(id),
  data_hora           DATETIME DEFAULT CURRENT_TIMESTAMP,
  tempo_processamento REAL,
  erro                INTEGER  DEFAULT 0,
  descricao           TEXT
);

CREATE TABLE IF NOT EXISTS usuario (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  nome         VARCHAR(100) NOT NULL,
  email        VARCHAR(200) NOT NULL UNIQUE,
  senha_hash   VARCHAR(200) NOT NULL,
  nivel_acesso VARCHAR(20)  DEFAULT 'usuario',
  status       VARCHAR(20)  DEFAULT 'ativo',
  avatar_url   VARCHAR(400),
  criado_em    DATETIME     DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS password_reset_token (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  usuario_id  INTEGER  NOT NULL REFERENCES usuario(id),
  codigo      VARCHAR(10) NOT NULL,
  criado_em   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  expira_em   DATETIME NOT NULL,
  usado_em    DATETIME
);

CREATE TABLE IF NOT EXISTS alagamento_reportado (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  usuario_id  INTEGER NOT NULL REFERENCES usuario(id),
  latitude    REAL    NOT NULL,
  longitude   REAL    NOT NULL,
  descricao   TEXT,
  foto_path   VARCHAR(300) NOT NULL,
  criado_em   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  expira_em   DATETIME NOT NULL,
  status      VARCHAR(20) DEFAULT 'ativo'
);
