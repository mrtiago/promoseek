# Arquitetura

```
canais do Telegram -> cliente "user" (sua conta) -> matching -> SQLite
                                                        |
                                                        +-> cliente "bot" -> seu privado
navegador -> FastAPI -> SQLite
Prometheus (opcional) -> /metrics
```

Um único processo Python reúne a página e os dois clientes do Telegram (Telethon).

| Arquivo | Responsabilidade |
|---|---|
| `app.py` | página, API e senha |
| `monitor.py` | conexão com o Telegram, reconexão e avisos |
| `matching.py` | decide se uma mensagem casa com uma palavra-chave |
| `db.py` | banco SQLite |
| `config.py` | leitura do `.env` e das variáveis de ambiente |
| `login.py` | primeiro login e mensagem de teste |

## Decisões

- **Duas identidades.** Bots não leem canais de terceiros, então a leitura usa a conta da pessoa. O aviso sai pelo bot.
- **A página abre mesmo sem o Telegram.** A conexão acontece em segundo plano e o motivo de uma falha aparece no topo.
- **Queda de conexão.** O Telethon tenta reconectar sem limite. Depois de 5 minutos fora do ar, o processo encerra com erro para o systemd ou o Docker reiniciar.
- **`/metrics` não pede senha.** Ela só informa se os clientes estão conectados.

## Limitações

- Mensagens editadas não são analisadas.
- Mensagens publicadas enquanto o Promoseek está desligado podem não gerar aviso.
