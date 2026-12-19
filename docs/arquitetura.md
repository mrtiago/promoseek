# Arquitetura

```
canais do Telegram -> cliente "user" (sua conta) -> handle_message -> SQLite
                                                          |
                                                          +-> cliente "bot" -> seu privado
navegador -> FastAPI :8888 -> SQLite
Prometheus (opcional) -> /metrics
```

Um único processo Python 3.13 (uvicorn) reúne FastAPI 0.137 e dois clientes Telethon 1.44.

## Como uma mensagem vira aviso

1. O cliente `user` recebe toda mensagem nova dos canais em que a conta está.
2. O nome cadastrado é comparado com o username ou o título do canal.
3. Cada palavra-chave ativa é procurada por `matching.py`, que ignora maiúsculas, acentos, espaços e pontuação.
4. Havendo match, grava em `matches` e envia o texto (até 800 caracteres) com o link.

Mensagens editadas não são analisadas.

## Banco (`monitor.db`, SQLite)

- `groups`: canais e se estão ativos
- `keywords`: palavras de cada canal
- `matches`: histórico de avisos
- `config`: vazia, sem uso no código atual

## API

| Rota | Função |
|---|---|
| `GET /` | interface |
| `GET, POST /api/groups` | listar, criar |
| `PATCH, DELETE /api/groups/{id}` | ativar, remover |
| `POST /api/groups/{id}/keywords` | criar palavra |
| `PATCH, DELETE /api/keywords/{id}` | ativar, remover |
| `GET, DELETE /api/matches` | histórico, limpar tudo |
| `GET /api/my-groups` | canais da conta |
| `GET /api/status` | conexão real e contadores |
| `GET /metrics` | `promoseek_telegram_connected` para o Prometheus |

## Proteção contra queda

- Reconexão sem limite de tentativas, a cada 5 s.
- Watchdog: 5 minutos sem conexão encerram o processo e o systemd o reinicia.
- `/metrics` permite criar um alerta externo quando a conexão cair.
