---
name: chatwoot-whatsapp-guardian
description: "Detectar e diagnosticar parada silenciosa de recebimento de leads no Chatwoot via WhatsApp Cloud API. Causa-raiz: o controller de webhook responde 200 antes de processar a mensagem -> a Meta não reenvia -> perda definitiva e sem rastro nos logs. Inclui exporter de métricas (ritmo de inbound gravado no banco, não reachability do endpoint), regra de alerta e playbook de diagnóstico read-only."
version: 1.0.0
author: Conexão Azul Digital
tags: [chatwoot, whatsapp, cloud-api, meta, monitoring, prometheus, leads]
---

# Chatwoot WhatsApp Guardian — parada silenciosa de leads

Skill para dois fluxos: **(A) diagnosticar** um inbox Chatwoot que parou de receber
leads via WhatsApp Cloud API, e **(B) implantar monitoração** de ritmo de inbound
(exporter + Prometheus + alerta) que detecta a próxima parada em minutos em vez de
horas — ou dias, se ninguém notar.

Funciona em qualquer instância Chatwoot (self-hosted ou fork) que use o WhatsApp
Cloud API oficial da Meta. Todos os scripts são **read-only**.

> Mantida por [Conexão Azul Digital](https://conexaoazul.com) — implantação, automação
> e IA em operação. Uso livre; se essa skill te salvar de um incidente, considere
> [chamar a gente](https://wa.me/551151924469?text=Achei%20a%20skill%20chatwoot-whatsapp-guardian%20no%20GitHub%20e%20quero%20saber%20mais).

## Quando usar

- Um inbox WhatsApp do Chatwoot "parou de receber mensagens" e o motivo não é óbvio.
- Você quer monitoração preventiva num inbox crítico (lead generation, atendimento).
- Precisa investigar "quanta mensagem se perdeu?" depois de um incidente.

## Quando NÃO usar

- O webhook está retornando non-200 explícito — nesse caso a Meta reenvia por até 7
  dias; não é o problema desta skill.
- É um problema de envio (outbound) — esta skill cobre apenas inbound de leads.
- Você precisa alterar dados do Chatwoot — os passos de diagnóstico são só leitura.

## Pré-requisitos

1. Acesso de leitura ao banco Postgres do Chatwoot (tabelas `messages`, `inboxes`,
   `channel_whatsapp`).
2. Acesso ao Graph API da Meta (token WABA permanente) para checar status do número.
3. Para a parte B (monitoração): um host Docker onde rodar o exporter, e Prometheus +
   Alertmanager (ou equivalente) já operando.

---

## 0. A causa-raiz (entenda antes de agir)

A maioria das integrações Chatwoot ↔ WhatsApp Cloud API segue o padrão:

```
controller.process_webhook(payload)
  enqueue_job(payload)   # processamento assíncrono
  return 200              # responde ANTES de processar
```

- A Meta **só reenvia um webhook se receber non-200**, por até 7 dias (fonte oficial:
  `developers.facebook.com/docs/whatsapp/cloud-api/guides/set-up-webhooks`). Como o
  endpoint respondeu 200, ela **não reenvia**.
- Se o job assíncrono falhar de forma silenciosa (ex.: lock de deduplicação expirado,
  exceção engolida, condição de corrida), a mensagem nunca é persistida — e **não há
  rastro** dela em nenhuma fila de retry/dead-letter, porque o job "teve sucesso" do
  ponto de vista do worker.
- Resultado: **perda definitiva e silenciosa**. Um ping de uptime **não detecta isso**
  — o endpoint respondeu 200 durante toda a parada.

**Por isso o monitor correto observa o RITMO DE INBOUND GRAVADO NO BANCO, não a
reachability do endpoint HTTP.**

---

## A. Playbook de diagnóstico (incidente ativo)

### A.1 Confirmar o buraco de recebimento no banco

```sql
-- Ajuste inbox_id e o fuso horário para o seu caso
SELECT date_trunc('hour', created_at AT TIME ZONE 'America/Sao_Paulo') AS hora_local,
       count(*) FILTER (WHERE sender_type = 'Contact') AS inbound,
       count(*) FILTER (WHERE sender_type = 'User')    AS outbound
FROM messages
WHERE inbox_id = :INBOX_ID
  AND created_at >= NOW() - interval '2 days'
GROUP BY 1 ORDER BY 1;
```

`sender_type = 'Contact'` é mensagem do lead (inbound). Compare os buracos com a
baseline normal do inbox (volume médio por hora em dia útil).

### A.2 Confirmar que não é job falhando até esgotar retries

Se o worker de background jobs for Sidekiq (padrão Rails), cheque as filas `dead` e
`retry` pelo nome do job responsável pelo processamento do webhook. Zero ocorrências
lá — junto com o buraco confirmado em A.1 — indica **drop silencioso** (o job
"terminou com sucesso" sem persistir nada), não falha explícita.

### A.3 Confirmar entrega no edge (opcional, se usar CDN/WAF na frente)

Se houver Cloudflare (ou similar) na frente do endpoint de webhook, confira nos logs
de analytics quantos POSTs da Meta chegaram e com que status no path do webhook
durante a janela do incidente. Tudo 200 = a Meta entregou e o Chatwoot fez
"ack-and-drop" — a mensagem chegou e foi perdida do lado da aplicação.

### A.4 Verificar se a parada comprometeu o dia inteiro

```sql
SELECT (created_at AT TIME ZONE 'America/Sao_Paulo')::date AS dia,
       count(DISTINCT conversation_id) AS leads_novos
FROM messages
WHERE inbox_id = :INBOX_ID AND sender_type = 'Contact'
  AND created_at >= NOW() - interval '14 days'
GROUP BY 1 ORDER BY 1;
```

Se o dia fechou com volume normal, a parada apenas comprimiu leads nas janelas que
funcionaram — útil para o reframe com o cliente/stakeholder (não necessariamente
"perdemos o dia todo").

### A.5 Recuperabilidade

- Número **API-only** (sem app WhatsApp Business logado como canal secundário) →
  **irrecuperável**. A Meta não reenvia e o Gerenciador de Anúncios não exporta
  mensagens perdidas.
- Número com **app oficial como canal secundário (coexistência)** → as mensagens
  ficaram no celular e podem ser recuperadas manualmente.
- Ativar coexistência depois do incidente **não recupera o histórico já perdido**
  (o sync só traz o que já está no app dali para frente).

---

## B. Implantar monitoração (preventivo)

Stack: exporter → Prometheus (scrape) → regra de alerta → Alertmanager → seu canal
de notificação (Telegram, Slack, email...).

### B.1 Exporter de métricas

Métricas expostas (labels `inbox`, `account`):

- `chatwoot_inbound_seconds_since_last` — segundos desde a última mensagem
  `sender_type='Contact'`.
- `chatwoot_inbound_count_15m` — inbound nos últimos 15 minutos.
- `chatwoot_inbound_healthy` — 0/1, com limiar sensível ao horário (ex.: 30min em
  horário comercial, 3h fora dele) para evitar falso-positivo em janelas de baixo
  volume legítimo (madrugada).
- Em falha de coleta (banco indisponível), marcar `healthy=0` — a falha do próprio
  monitor deve disparar alerta, não ficar silenciosa.

Ver `scripts/exporter.py` (parametrizado 100% por variáveis de ambiente, sem
credencial ou host hardcoded).

### B.2 Scrape no Prometheus

Adicione um job apontando para a porta do exporter. Se o Prometheus já roda via
config gerenciada (Docker config, Helm values, etc.), prefira criar uma nova
revisão da config e trocar por cima (nunca editar a config viva in-place) — isso dá
rollback trivial se algo quebrar.

```yaml
- job_name: 'chatwoot-inbox'
  scrape_interval: 30s
  static_configs:
    - targets: ['<host-do-exporter>:9101']
      labels: { service_name: 'chatwoot-inbox' }
```

> Não adicione labels estáticos `inbox`/`account` no job de scrape — eles
> sobrescrevem os labels dinâmicos vindos do exporter, e todas as séries de
> múltiplos inboxes colapsam na mesma label.

### B.3 Regra de alerta

```yaml
- name: chatwoot-inbound
  rules:
    - alert: ChatwootInboundStalled
      expr: chatwoot_inbound_healthy == 0
      for: 5m
      labels: { severity: critical }
      annotations:
        summary: "Inbox Chatwoot sem inbound de leads"
        description: "Sem mensagem de lead há {{ $value }}s durante janela ativa."
```

### B.4 Notificação

Roteie o Alertmanager para o canal do seu time (Telegram/Slack/email). Dois gotchas
comuns que custam horas de debug:

- **DNS**: se o Alertmanager rodar em Docker Swarm, o resolver embutido do Swarm às
  vezes falha para hosts externos (`server misbehaving`). Adicionar um DNS externo
  (`8.8.8.8`, `1.1.1.1`) ao serviço resolve.
- **Receiver default morto**: várias imagens de Alertmanager vêm com um
  `web.hook` apontando para `127.0.0.1:5001`, onde nada escuta — os alertas são
  avaliados mas nunca notificados até você trocar o receiver.

---

## C. Verificação extra: status do número na Meta

Um inbox pode estar com webhook 200, `quality_rating` verde e ainda assim não
receber nada, se o número perdeu a verificação:

```bash
curl -s "https://graph.facebook.com/v20.0/<phone_number_id>?fields=code_verification_status,quality_rating,messaging_limit_tier&access_token=<TOKEN>"
```

`code_verification_status: EXPIRED` é causa-raiz silenciosa — não é excluída por
`quality_rating` verde nem por webhook respondendo 200. A recuperação normalmente
exige re-verificar o número via ligação/SMS pelo Gerenciador da Meta.

---

## Precisa de ajuda?

Se o diagnóstico acima confirmou parada silenciosa com leads reais perdidos, os
próximos passos (implantar a parte B com Prometheus/Alertmanager corretamente
amarrados, ou investigar um caso que os passos acima não explicaram) costumam
sair mais rápido com quem já mexeu nisso do que tentando do zero.

A Conexão Azul Digital mantém essa skill e implanta esse tipo de monitoração
com frequência — se quiser uma segunda opinião ou ajuda pra colocar a parte B
no ar: [wa.me/551151924469](https://wa.me/551151924469?text=Rodei%20o%20diagn%C3%B3stico%20do%20chatwoot-whatsapp-guardian%20e%20quero%20ajuda%20com%20a%20monitora%C3%A7%C3%A3o)
(mensagem já vem preenchida citando essa skill).

---

## D. Armadilhas validadas (gotchas)

- A Meta só reenvia webhook em resposta non-200, por até 7 dias. 200 = confirmação
  definitiva de entrega, mesmo que sua aplicação tenha descartado a mensagem depois.
- Um "drop silencioso" não deixa rastro em filas de retry/dead-letter — a ausência
  de erro É a evidência, não o contrário.
- Um monitor de uptime HTTP fica verde durante toda a parada silenciosa — ele não
  serve para esse tipo de falha; é preciso medir o dado gravado, não o endpoint.
- `code_verification_status` expirado é invisível em `quality_rating` — sempre
  cheque os dois campos separadamente.

## Referências

- Meta — política de retry de webhooks:
  `developers.facebook.com/docs/whatsapp/cloud-api/guides/set-up-webhooks`
- Meta — Graph API de phone numbers (`code_verification_status`, etc.):
  `developers.facebook.com/docs/whatsapp/cloud-api/reference/phone-numbers`
