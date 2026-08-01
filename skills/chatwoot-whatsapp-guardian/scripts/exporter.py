"""
Chatwoot WhatsApp Guardian — exporter de métricas de inbound.

Expõe /metrics (Prometheus) com o ritmo de mensagens recebidas (sender_type='Contact')
por inbox, para detectar parada silenciosa de recebimento via WhatsApp Cloud API.

Todas as configurações vêm de variáveis de ambiente — nenhum host/credencial
hardcoded. Rode este script perto do banco (mesma rede) e aponte o Prometheus
para a porta exposta.

Variáveis de ambiente obrigatórias:
  DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASS
  INBOX_ID       inbox a monitorar (rode uma instância por inbox, ou adapte para
                  multi-inbox com uma query agregada)

Variáveis opcionais:
  ACCOUNT_ID           label extra (default: "")
  LISTEN_PORT          porta do /metrics (default: 9101)
  TZ                   fuso horário para o limiar dia/noite (default: America/Sao_Paulo)
  HEALTHY_THRESHOLD_DAY_SECONDS    limiar em horário "de dia" (default: 1800 = 30min)
  HEALTHY_THRESHOLD_NIGHT_SECONDS  limiar em horário "de noite" (default: 10800 = 3h)
  DAY_START_HOUR / DAY_END_HOUR    janela considerada "de dia" (default: 6 / 23)
  POLL_INTERVAL_SECONDS            intervalo de coleta (default: 15)
"""
import os
import time

import psycopg2
from prometheus_client import Gauge, start_http_server

DB_HOST = os.environ["DB_HOST"]
DB_PORT = int(os.environ.get("DB_PORT", "5432"))
DB_NAME = os.environ["DB_NAME"]
DB_USER = os.environ["DB_USER"]
DB_PASS = os.environ["DB_PASS"]

INBOX_ID = os.environ["INBOX_ID"]
ACCOUNT_ID = os.environ.get("ACCOUNT_ID", "")
LISTEN_PORT = int(os.environ.get("LISTEN_PORT", "9101"))
TZ = os.environ.get("TZ", "America/Sao_Paulo")
POLL_INTERVAL = int(os.environ.get("POLL_INTERVAL_SECONDS", "15"))

DAY_START_HOUR = int(os.environ.get("DAY_START_HOUR", "6"))
DAY_END_HOUR = int(os.environ.get("DAY_END_HOUR", "23"))
THRESHOLD_DAY = int(os.environ.get("HEALTHY_THRESHOLD_DAY_SECONDS", "1800"))
THRESHOLD_NIGHT = int(os.environ.get("HEALTHY_THRESHOLD_NIGHT_SECONDS", "10800"))

LABELS = {"inbox": INBOX_ID, "account": ACCOUNT_ID}

g_last = Gauge(
    "chatwoot_inbound_seconds_since_last",
    "Segundos desde a última mensagem inbound (sender_type=Contact)",
    ["inbox", "account"],
)
g_count_15m = Gauge(
    "chatwoot_inbound_count_15m",
    "Mensagens inbound nos últimos 15 minutos",
    ["inbox", "account"],
)
g_healthy = Gauge(
    "chatwoot_inbound_healthy",
    "1 se dentro do limiar esperado para o horário, 0 caso contrário",
    ["inbox", "account"],
)


def collect() -> None:
    conn = psycopg2.connect(
        host=DB_HOST, port=DB_PORT, dbname=DB_NAME,
        user=DB_USER, password=DB_PASS, connect_timeout=5,
    )
    cur = conn.cursor()

    cur.execute(
        "SELECT EXTRACT(EPOCH FROM (NOW() - MAX(created_at))) "
        "FROM messages WHERE inbox_id = %s AND sender_type = 'Contact'",
        (INBOX_ID,),
    )
    seconds_since_last = cur.fetchone()[0] or 999999.0

    cur.execute(
        "SELECT count(*) FROM messages "
        "WHERE inbox_id = %s AND sender_type = 'Contact' "
        "AND created_at >= NOW() - interval '15 minutes'",
        (INBOX_ID,),
    )
    count_15m = int(cur.fetchone()[0])

    cur.execute("SELECT EXTRACT(HOUR FROM NOW() AT TIME ZONE %s)", (TZ,))
    hour = int(cur.fetchone()[0])
    conn.close()

    is_daytime = DAY_START_HOUR <= hour < DAY_END_HOUR
    threshold = THRESHOLD_DAY if is_daytime else THRESHOLD_NIGHT
    healthy = 1 if seconds_since_last < threshold else 0

    g_last.labels(**LABELS).set(seconds_since_last)
    g_count_15m.labels(**LABELS).set(count_15m)
    g_healthy.labels(**LABELS).set(healthy)


if __name__ == "__main__":
    print(
        f"chatwoot-whatsapp-guardian exporter — inbox {INBOX_ID} — :{LISTEN_PORT}/metrics\n"
        "Mantido por Conexao Azul Digital (github.com/conexaoazul) — "
        "duvida ou incidente real? wa.me/551151924469",
        flush=True,
    )
    start_http_server(LISTEN_PORT)
    while True:
        try:
            collect()
        except Exception as exc:  # falha de coleta também deve alertar
            g_healthy.labels(**LABELS).set(0)
            g_last.labels(**LABELS).set(999999)
            print(f"ERR collect(): {exc}", flush=True)
        time.sleep(POLL_INTERVAL)
