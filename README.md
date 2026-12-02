# Agente Financeiro API

Backend multi-tenant para um SaaS/app financeiro, projetado para operar em
free-tier e para migrar de SQLite para PostgreSQL sem alterar as regras de
negócio. A API recebe lançamentos estruturados, mensagens de WhatsApp/Telegram
e comandos em linguagem natural.

## Arquitetura

```text
api.py                  Entrada FastAPI, autenticação e webhooks
servicos.py             Casos de uso e confirmação de lançamentos
interpretador.py        Interface local + fallback JSON estrito opcional
validacoes.py           Modelos Pydantic v2 e validação monetária
banco.py                Fachada de banco e utilidades de data
config.py               Configuração via .env
infra/database.py       Conexões SQLite com context manager e schema
infra/repositories.py   Repository Pattern (transações, orçamento, etc.)
tempo.py                Relógio com fuso configurável
legado/                 Código antigo preservado como referência
tests/                  Testes de domínio, segurança e API
```

O domínio depende de contratos de repositório, não de SQLite. Para migrar para
PostgreSQL basta implementar os mesmos protocolos de `infra/repositories.py` e
injetar uma nova implementação em `Repositories`; `servicos.py` permanece
independente da infraestrutura.

### Multi-tenant

Todas as entidades persistidas exigem `user_id`, as queries filtram por esse
campo e operações de atualização de pendências validam simultaneamente `id` e
`user_id`. A autenticação pode ser feita com Bearer Token ou `X-API-Key`.

Para separar usuários em produção, configure um token por usuário:

```dotenv
API_KEYS=user-a:token-forte-a,user-b:token-forte-b
```

Tokens mapeados não aceitam troca de identidade por `X-User-ID`. O modo de
token compartilhado existe apenas para desenvolvimento local e usa
`X-User-ID`/`DEFAULT_USER_ID`, somente quando
`ALLOW_USER_HEADER_WITH_SHARED_KEY=true`. O padrão seguro é `false`; nesse
modo o token compartilhado sempre usa `DEFAULT_USER_ID`.

## Banco e datas

O banco novo é `banco.db` e não reutiliza o formato antigo de `financeiro.db`.
Valores monetários são persistidos em centavos inteiros para evitar erros de
ponto flutuante. As datas são armazenadas estritamente como
`YYYY-MM-DD HH:MM:SS`; a formatação `DD/MM/YYYY` é feita somente na
apresentação. O schema possui os índices compostos:

- `transactions(user_id, data)`
- `transactions(user_id, categoria)`

Todas as conexões usam context managers e todas as consultas SQL são
parametrizadas.

## Setup local

Requer Python 3.12+.

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux/macOS
source .venv/bin/activate

python -m pip install -r requirements-dev.txt
copy .env.example .env   # Windows
# cp .env.example .env   # Linux/macOS
```

Edite `.env` e preencha `API_KEY` e `WEBHOOK_SECRET` com segredos **gerados por você**
(`python -c "import secrets; print(secrets.token_urlsafe(32))"`). Em produção,
configure também `API_KEYS`. A API **se recusa a iniciar** se algum segredo estiver
vazio, com menos de 32 caracteres ou for um valor de exemplo. Nunca versione `.env`.

Inicie a API:

```bash
python -m uvicorn api:app --reload --port 8000
```

Documentação interativa: `http://localhost:8000/docs`.

O `__main__` usa `HOST=127.0.0.1` por padrão. Para expor a API, defina `HOST`
explicitamente e coloque-a atrás de HTTPS/proxy.

## Endpoints

Todos os endpoints financeiros exigem `Authorization: Bearer <token>` ou
`X-API-Key: <token>`.

- `GET /health` — health check público.
- `POST /transactions` — cria lançamento validado.
- `GET /transactions` — lista com filtros `data_inicio`, `data_fim` e
  `categoria`.
- `GET /summary` — totais por período.
- `GET /balance` — saldo do usuário autenticado.
- `POST /budget` e `GET /budget` — orçamento.
- `POST /interpret` — testa o interpretador sem persistir.
- `POST /webhooks/{provider}` — `whatsapp` ou `telegram`; requer HMAC-SHA256
  em `X-Webhook-Signature` sobre o corpo JSON bruto.

Exemplo de assinatura:

```json
{"user_id": "5511999999999", "message": "gastei 25,90 mercado", "message_id": "wamid-123"}
```

```python
import hashlib
import hmac

body = b'{"user_id":"5511999999999","message":"gastei 25,90 mercado","message_id":"wamid-123"}'
hmac.new(WEBHOOK_SECRET.encode(), body, hashlib.sha256).hexdigest()
```

Pré-requisito: o HMAC usa `WEBHOOK_SECRET`, `WHATSAPP_WEBHOOK_SECRET` ou
`TELEGRAM_WEBHOOK_SECRET`, conforme o provedor. A validação também exige o
token de API, evitando processamento anônimo. O `user_id` e o `message_id`
precisam estar **dentro** do corpo assinado; o header `X-User-ID` é ignorado no
webhook. `message_id` é obrigatório: a chave de idempotência é
`(user_id, message_id)`, nunca o texto da mensagem. O controle é adequado para
um único processo; múltiplas instâncias exigiriam coordenação no banco.
O corpo máximo é `MAX_BODY_BYTES` (64 KB por padrão). O rate limit em memória é
`RATE_LIMIT_PER_MINUTE` (30 por usuário por minuto) e também vale para um único
processo.

## Interpretador híbrido

O caminho padrão é 100% local: normalização de texto, regex e regras rápidas,
com custo zero. O fallback externo é opcional, desativado por padrão e deve
retornar JSON estrito contendo `tipo`, `valor`, `categoria` e `conta`.
`FallbackJsonEstrito` valida a resposta antes de qualquer gravação.

As variáveis `LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL` e
`LLM_TIMEOUT_SECONDS` preparam a integração com Gemini Flash ou Groq
free-tier. Sem elas, nenhuma chamada externa é feita.

## CLI

O CLI usa `local-user` por padrão:

```bash
python main.py "gastei 25,90 mercado"
python main.py --user-id cliente-1 "recebi 1000 salario"
```

O comando cria uma pendência; responda com `sim` ou `cancelar` pela API/CLI
para concluir o fluxo.

## Testes

```bash
python -m pytest -q
```

A suíte cobre isolamento entre usuários, cálculos financeiros, valores e
entradas inválidas, autenticação, endpoints da API, webhook assinado,
idempotência, migrações, fuso horário e robustez do webhook.

## Segurança e produção

- Use HTTPS e tokens longos e aleatórios.
- Prefira `API_KEYS` a um token compartilhado.
- Restrinja `CORS_ORIGINS` ao domínio do app.
- Mantenha `WEBHOOK_SECRET` fora do repositório.
- Faça backup do SQLite em volume persistente somente em ambientes gratuitos
  pequenos; para escala, migre para PostgreSQL.
- Rotacione tokens comprometidos e monitore respostas `401`/`422`.

## Roadmap free-tier

1. **SQLite gerenciado**: Fly.io/Render free tier com volume persistente e
   `uvicorn`.
2. **PostgreSQL gerenciado**: Supabase ou Neon free tier; implementar
   `PostgreSQLRepositories` reutilizando o mesmo Protocol.
3. **Webhooks**: Cloudflare Tunnel ou endpoint público do provedor para
   WhatsApp Cloud API/Telegram.
4. **IA gratuita opcional**: Gemini Flash ou Groq com limite de uso, timeout e
   fallback para “não entendi”.
5. **Observabilidade**: logs estruturados, health check e alertas de erro.
6. **Escala**: migrar o scheduler para Cron/Queue e usar pool de conexões.