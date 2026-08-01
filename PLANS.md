# Planos — Chatwoot WhatsApp Guardian

Modelo open-core: a skill de diagnóstico é livre; o que é pago é a implantação da
monitoração contínua e a operação em volta dela.

| Plano | Preço | Para quem | Entrega |
|-------|-------|-----------|---------|
| **Grátis** | R$ 0 | Quem quer diagnosticar um incidente já acontecido, ou se virar sozinho | Skill completa (playbook A + gotchas) |
| **Diagnóstico Expresso** | **R$ 300** (one-shot) | Inbox parou agora e você precisa saber o tamanho do estrago | Call 30-45min + diagnóstico completo (A.1–A.5) rodado no seu ambiente + relatório de recuperabilidade |
| **Guardian Setup** | **R$ 600** (one-shot) | Quer a monitoração (parte B) implantada e validada | Exporter + Prometheus + alerta configurados no seu ambiente + teste end-to-end + treino básico |
| **Guardian Managed** | **R$ 290/mês** | Não quer ter que olhar dashboard | Setup incluso + monitoramos por você + alerta chega no seu canal + 1 revisão trimestral de limiares |

## Por que isso converte bem como isca

- O achado do diagnóstico é concreto e mensurável: "você perdeu X leads entre HH:MM e
  HH:MM, e aqui está por quê" — não é uma promessa abstrata de valor.
- A dor é recorrente por natureza (webhook silencioso pode voltar a falhar), então o
  Grátis abre a porta e o Managed fecha naturalmente.
- Reforça autoridade técnica: poucos operadores de WhatsApp Cloud API sabem
  diagnosticar "ack-and-drop" — a maioria só olha uptime HTTP e erra o diagnóstico.
