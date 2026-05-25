-- ============================================================
-- RuaLivreIA — Reset com 12 cameras reais da Baixada Santista
-- ============================================================
-- Cobertura: Sao Vicente, Santos e Praia Grande
-- ============================================================


-- ============================================================
-- PARTE 1: LIMPAR DADOS EXISTENTES
-- ============================================================

DELETE FROM alerta;
DELETE FROM historico_alagamento;
DELETE FROM alagamento;
DELETE FROM log_ia;
DELETE FROM deteccao_ia;
DELETE FROM camera;
DELETE FROM regiao;
DELETE FROM nivel_risco;

ALTER SEQUENCE alerta_id_seq RESTART WITH 1;
ALTER SEQUENCE historico_alagamento_id_seq RESTART WITH 1;
ALTER SEQUENCE alagamento_id_seq RESTART WITH 1;
ALTER SEQUENCE log_ia_id_seq RESTART WITH 1;
ALTER SEQUENCE deteccao_ia_id_seq RESTART WITH 1;
ALTER SEQUENCE camera_id_seq RESTART WITH 1;
ALTER SEQUENCE regiao_id_seq RESTART WITH 1;
ALTER SEQUENCE nivel_risco_id_seq RESTART WITH 1;


-- ============================================================
-- PARTE 2: REGIOES (bairros agrupados por municipio)
-- ============================================================

INSERT INTO regiao (id, nome, descricao) VALUES
(1,  'Parque Continental - Sao Vicente',  'Bairro Parque Continental, Sao Vicente'),
(2,  'Ponta da Praia - Santos',           'Bairro Ponta da Praia, Santos - orla'),
(3,  'Boqueirao - Santos',                'Bairro Boqueirao, Santos'),
(4,  'Encruzilhada - Santos',             'Bairro Encruzilhada, Santos'),
(5,  'Boqueirao - Praia Grande',          'Bairro Boqueirao, Praia Grande'),
(6,  'Canto do Forte - Praia Grande',     'Bairro Canto do Forte, Praia Grande'),
(7,  'Guilhermina - Praia Grande',        'Bairro Guilhermina, Praia Grande'),
(8,  'Aviacao - Praia Grande',            'Bairro Aviacao, Praia Grande'),
(9,  'Vila Tupi - Praia Grande',          'Bairro Vila Tupi, Praia Grande'),
(10, 'Vila Sonia - Praia Grande',         'Bairro Vila Sonia, Praia Grande'),
(11, 'Cidade Ocian - Praia Grande',       'Bairro Cidade Ocian, Praia Grande');


-- ============================================================
-- PARTE 3: NIVEIS DE RISCO
-- ============================================================

INSERT INTO nivel_risco (id, descricao, cor, limite_min, limite_max) VALUES
(1, 'LEVE',     'verde',    5,  20),
(2, 'MODERADO', 'amarelo', 20,  50),
(3, 'SEVERO',   'vermelho', 50, 100);


-- ============================================================
-- PARTE 4: 12 CAMERAS REAIS COM COORDENADAS VALIDADAS
-- ============================================================

INSERT INTO camera (id, regiao_id, endereco_rtsp, localizacao, status, latitude, longitude, altitude_m, bairro, municipio) VALUES
(1,  1,  'rtsp://camera-bs-01:554/stream',
         'Al. Airton Alexandre Co, 1101 - Parque Continental',
         'ativo', -23.957082, -46.454246, 3.0, 'Parque Continental', 'Sao Vicente'),

(2,  1,  'rtsp://camera-bs-02:554/stream',
         'Av. Paschoal Gzebien, 86-112 - Parque Continental',
         'ativo', -23.950673, -46.464226, 3.5, 'Parque Continental', 'Sao Vicente'),

(3,  2,  'rtsp://camera-bs-03:554/stream',
         'R. Maestro Heitor Villa Lobos, 113-53 - Ponta da Praia',
         'ativo', -23.985022, -46.298422, 2.5, 'Ponta da Praia', 'Santos'),

(4,  3,  'rtsp://camera-bs-04:554/stream',
         'R. Oswaldo Cruz, 277-197 - Boqueirao',
         'ativo', -23.963705, -46.321607, 3.0, 'Boqueirao', 'Santos'),

(5,  4,  'rtsp://camera-bs-05:554/stream',
         'R. Vidal Sion - Encruzilhada',
         'ativo', -23.957655, -46.328166, 3.5, 'Encruzilhada', 'Santos'),

(6,  5,  'rtsp://camera-bs-06:554/stream',
         'Av. Pres. Costa e Silva, 700 - Boqueirao',
         'ativo', -24.005077, -46.412424, 2.0, 'Boqueirao', 'Praia Grande'),

(7,  6,  'rtsp://camera-bs-07:554/stream',
         'R. Heitor Sanchez, 279-203 - Canto do Forte',
         'ativo', -24.012345, -46.404786, 2.2, 'Canto do Forte', 'Praia Grande'),

(8,  7,  'rtsp://camera-bs-08:554/stream',
         'R. Itapura, 36-98 - Guilhermina',
         'ativo', -24.007394, -46.426338, 1.8, 'Guilhermina', 'Praia Grande'),

(9,  8,  'rtsp://camera-bs-09:554/stream',
         'R. Vasco da Gama, 248-364 - Aviacao',
         'ativo', -24.017431, -46.446555, 2.5, 'Aviacao', 'Praia Grande'),

(10, 9,  'rtsp://camera-bs-10:554/stream',
         'R. Paje, 126-198 - Vila Tupi',
         'ativo', -24.020955, -46.458719, 2.3, 'Vila Tupi', 'Praia Grande'),

(11, 10, 'rtsp://camera-bs-11:554/stream',
         'R. Manoel Rodrigues dos Reis, 299-229 - Vila Sonia',
         'ativo', -24.002278, -46.448143, 3.0, 'Vila Sonia', 'Praia Grande'),

(12, 11, 'rtsp://camera-bs-12:554/stream',
         'R. Jose de Alencar, 699-501 - Cidade Ocian',
         'ativo', -24.025461, -46.476877, 2.2, 'Cidade Ocian', 'Praia Grande');


-- ============================================================
-- PARTE 5: DETECCOES DA IA
-- ============================================================

INSERT INTO deteccao_ia (camera_id, confianca, nivel_agua_estimado, data_hora) VALUES
(1,  0.85, 22.4, NOW() - INTERVAL '18 minutes'),
(2,  0.79, 15.7, NOW() - INTERVAL '34 minutes'),
(3,  0.91, 48.2, NOW() - INTERVAL '7 minutes'),
(4,  0.88, 31.5, NOW() - INTERVAL '21 minutes'),
(5,  0.82, 19.8, NOW() - INTERVAL '55 minutes'),
(6,  0.94, 62.7, NOW() - INTERVAL '5 minutes'),
(7,  0.87, 28.3, NOW() - INTERVAL '15 minutes'),
(8,  0.93, 71.2, NOW() - INTERVAL '3 minutes'),
(9,  0.81, 24.6, NOW() - INTERVAL '42 minutes'),
(10, 0.89, 38.9, NOW() - INTERVAL '12 minutes'),
(11, 0.76, 16.4, NOW() - INTERVAL '1 hour'),
(12, 0.90, 53.8, NOW() - INTERVAL '9 minutes');


-- ============================================================
-- PARTE 6: ALAGAMENTOS ATIVOS
-- ============================================================

INSERT INTO alagamento (camera_id, regiao_id, deteccao_id, risco_id, nivel_agua, confianca, localizacao, status, data_hora) VALUES
(1,  1,  1,  2, 22.4, 0.85, 'Al. Airton Alexandre Co - Parque Continental, Sao Vicente',  'ativo', NOW() - INTERVAL '18 minutes'),
(2,  1,  2,  1, 15.7, 0.79, 'Av. Paschoal Gzebien - Parque Continental, Sao Vicente',     'ativo', NOW() - INTERVAL '34 minutes'),
(3,  2,  3,  2, 48.2, 0.91, 'R. Maestro Heitor Villa Lobos - Ponta da Praia, Santos',     'ativo', NOW() - INTERVAL '7 minutes'),
(4,  3,  4,  2, 31.5, 0.88, 'R. Oswaldo Cruz - Boqueirao, Santos',                        'ativo', NOW() - INTERVAL '21 minutes'),
(5,  4,  5,  1, 19.8, 0.82, 'R. Vidal Sion - Encruzilhada, Santos',                       'ativo', NOW() - INTERVAL '55 minutes'),
(6,  5,  6,  3, 62.7, 0.94, 'Av. Pres. Costa e Silva - Boqueirao, Praia Grande',          'ativo', NOW() - INTERVAL '5 minutes'),
(7,  6,  7,  2, 28.3, 0.87, 'R. Heitor Sanchez - Canto do Forte, Praia Grande',           'ativo', NOW() - INTERVAL '15 minutes'),
(8,  7,  8,  3, 71.2, 0.93, 'R. Itapura - Guilhermina, Praia Grande',                     'ativo', NOW() - INTERVAL '3 minutes'),
(9,  8,  9,  2, 24.6, 0.81, 'R. Vasco da Gama - Aviacao, Praia Grande',                   'ativo', NOW() - INTERVAL '42 minutes'),
(10, 9,  10, 2, 38.9, 0.89, 'R. Paje - Vila Tupi, Praia Grande',                          'ativo', NOW() - INTERVAL '12 minutes'),
(11, 10, 11, 1, 16.4, 0.76, 'R. Manoel Rodrigues dos Reis - Vila Sonia, Praia Grande',    'ativo', NOW() - INTERVAL '1 hour'),
(12, 11, 12, 3, 53.8, 0.90, 'R. Jose de Alencar - Cidade Ocian, Praia Grande',            'ativo', NOW() - INTERVAL '9 minutes');


-- ============================================================
-- PARTE 7: ALERTAS
-- ============================================================

INSERT INTO alerta (alagamento_id, nivel_risco_id, mensagem, enviado, data_envio) VALUES
(1,  2, 'ATENCAO: Alagamento MODERADO no Parque Continental, Sao Vicente. Al. Airton Alexandre Co com 22% de cobertura. Reduzir velocidade.',
        TRUE, NOW() - INTERVAL '17 minutes'),

(2,  1, 'AVISO: Acumulo LEVE de agua em Sao Vicente, Av. Paschoal Gzebien. Monitorar evolucao.',
        TRUE, NOW() - INTERVAL '33 minutes'),

(3,  2, 'ATENCAO: Alagamento MODERADO na Ponta da Praia, Santos. R. Maestro Heitor Villa Lobos com 48% de cobertura. Trafego comprometido.',
        TRUE, NOW() - INTERVAL '6 minutes'),

(4,  2, 'ATENCAO: Alagamento MODERADO no Boqueirao, Santos. R. Oswaldo Cruz com 31% de cobertura.',
        TRUE, NOW() - INTERVAL '20 minutes'),

(5,  1, 'AVISO: Acumulo LEVE de agua na Encruzilhada, Santos. R. Vidal Sion. Manter atencao.',
        TRUE, NOW() - INTERVAL '54 minutes'),

(6,  3, 'ALERTA CRITICO: Alagamento SEVERO no Boqueirao, Praia Grande. Av. Pres. Costa e Silva intransitavel. Acionar Defesa Civil.',
        TRUE, NOW() - INTERVAL '4 minutes'),

(7,  2, 'ATENCAO: Alagamento MODERADO no Canto do Forte, Praia Grande. R. Heitor Sanchez. Considerar rota alternativa.',
        TRUE, NOW() - INTERVAL '14 minutes'),

(8,  3, 'ALERTA CRITICO: Alagamento SEVERO na Guilhermina, Praia Grande. R. Itapura com 71% de cobertura. Via totalmente comprometida.',
        TRUE, NOW() - INTERVAL '2 minutes'),

(9,  2, 'ATENCAO: Alagamento MODERADO na Aviacao, Praia Grande. R. Vasco da Gama com 24% de cobertura.',
        TRUE, NOW() - INTERVAL '41 minutes'),

(10, 2, 'ATENCAO: Alagamento MODERADO na Vila Tupi, Praia Grande. R. Paje com 38% de cobertura. Cuidado ao trafegar.',
        TRUE, NOW() - INTERVAL '11 minutes'),

(11, 1, 'AVISO: Acumulo LEVE de agua na Vila Sonia, Praia Grande. R. Manoel Rodrigues dos Reis. Situacao estavel.',
        TRUE, NOW() - INTERVAL '59 minutes'),

(12, 3, 'ALERTA CRITICO: Alagamento SEVERO na Cidade Ocian, Praia Grande. R. Jose de Alencar com 53% de cobertura. Evitar a regiao.',
        TRUE, NOW() - INTERVAL '8 minutes');


-- ============================================================
-- PARTE 8: HISTORICO (para graficos do dashboard)
-- ============================================================

INSERT INTO historico_alagamento (alagamento_id, risco_id, nivel_agua, data_registro) VALUES
(1,  2, 22.4, NOW() - INTERVAL '1 day'),
(2,  1, 15.7, NOW() - INTERVAL '2 days'),
(3,  2, 48.2, NOW() - INTERVAL '3 days'),
(4,  2, 31.5, NOW() - INTERVAL '4 days'),
(5,  1, 19.8, NOW() - INTERVAL '5 days'),
(6,  3, 62.7, NOW() - INTERVAL '6 days'),
(7,  2, 28.3, NOW() - INTERVAL '7 days'),
(8,  3, 71.2, NOW() - INTERVAL '8 days'),
(9,  2, 24.6, NOW() - INTERVAL '9 days'),
(10, 2, 38.9, NOW() - INTERVAL '10 days'),
(11, 1, 16.4, NOW() - INTERVAL '11 days'),
(12, 3, 53.8, NOW() - INTERVAL '12 days');


-- ============================================================
-- PARTE 9: VERIFICACAO
-- ============================================================

SELECT '=== 12 CAMERAS CADASTRADAS ===' AS info;
SELECT id, municipio, bairro, latitude, longitude
FROM camera ORDER BY id;

SELECT '=== NIVEIS DE RISCO ===' AS info;
SELECT id, descricao, cor, limite_min, limite_max
FROM nivel_risco ORDER BY id;

SELECT '=== ALAGAMENTOS ATIVOS POR MUNICIPIO ===' AS info;
SELECT c.municipio, COUNT(*) AS total
FROM alagamento a JOIN camera c ON c.id = a.camera_id
WHERE a.status = 'ativo'
GROUP BY c.municipio
ORDER BY total DESC;

SELECT '=== ULTIMOS 5 ALERTAS ===' AS info;
SELECT id, LEFT(mensagem, 80) AS mensagem, data_envio
FROM alerta ORDER BY data_envio DESC LIMIT 5;

SELECT '=== TOTAIS ===' AS info;
SELECT
  (SELECT COUNT(*) FROM camera WHERE status = 'ativo')      AS cameras_ativas,
  (SELECT COUNT(*) FROM alagamento WHERE status = 'ativo')  AS alagamentos_ativos,
  (SELECT COUNT(*) FROM alerta)                             AS total_alertas,
  (SELECT COUNT(*) FROM nivel_risco)                        AS niveis_risco;
