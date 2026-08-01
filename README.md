# Chatwoot Claude Skills — Conexão Azul Digital

Skills para operar e diagnosticar **Chatwoot + WhatsApp Cloud API com IA** usando
[Claude Code](https://claude.ai/code) (ou qualquer agente compatível com Agent Skills).
Read-only por padrão — nenhum script altera dados do seu Chatwoot.

## 1 Skill incluída

| Skill | Versão | Função |
|-------|--------|--------|
| [`chatwoot-whatsapp-guardian`](skills/chatwoot-whatsapp-guardian/) | 1.0.0 | Diagnosticar e monitorar **parada silenciosa de recebimento de leads** via WhatsApp Cloud API — causa-raiz (Meta responde 200 antes de processar, não reenvia), playbook de diagnóstico read-only + exporter Prometheus |

---

## Instalação rápida (Claude Code Desktop ou VS Code)

```bash
# 1. Clone o repositório
git clone https://github.com/conexaoazul/chatwoot-claude-skills.git
cd chatwoot-claude-skills

# 2. Copie a skill para o seu projeto Claude Code
cp -r skills/ /caminho/do/seu/projeto/.claude/skills/

# 3. Configure o .env (copie o exemplo e preencha) — só necessário pra parte B (monitoração)
cp .env.example .env
```

## Configuração mínima (.env — só para o exporter da parte B)

```bash
DB_HOST=localhost
DB_PORT=5432
DB_NAME=chatwoot_production
DB_USER=seu_usuario
DB_PASS=sua_senha
INBOX_ID=1                # ID do inbox WhatsApp Cloud a monitorar
```

## Como usar com Claude Code

```
Leia skills/chatwoot-whatsapp-guardian/SKILL.md e me ajude a diagnosticar
por que meu inbox WhatsApp parou de receber mensagens.
```

```
Leia skills/chatwoot-whatsapp-guardian/SKILL.md e me ajude a implantar
a monitoração preventiva (parte B) pro meu inbox mais crítico.
```

## Rodar o exporter direto (sem Claude Code)

```bash
pip3 install prometheus_client psycopg2-binary
export DB_HOST=localhost DB_PORT=5432 DB_NAME=chatwoot_production \
       DB_USER=seu_usuario DB_PASS=sua_senha INBOX_ID=1
python3 skills/chatwoot-whatsapp-guardian/scripts/exporter.py
# métricas em http://localhost:9101/metrics
```

## Suporte e planos

Essa skill é **livre e aberta**. Para quem quer o diagnóstico rodado por alguém
que já mexeu nisso, ou a monitoração (parte B) implantada e operada:
veja [`PLANS.md`](PLANS.md).

Skill mantida por [Conexão Azul Digital](https://conexaoazul.com).
Dúvida ou incidente real? [wa.me/551151924469](https://wa.me/551151924469?text=Vim%20do%20reposit%C3%B3rio%20chatwoot-claude-skills%20no%20GitHub).
