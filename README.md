# Promoseek

Monitor pessoal de promoções no Telegram. Ele lê os canais em que a sua conta está inscrita, procura palavras-chave em cada mensagem nova e avisa no seu privado por um bot. Canais e palavras são configurados em uma página web.

## Segurança: leia antes de instalar

- **A interface não tem login.** Use só em rede local confiável e nunca exponha a porta na internet.
- Os arquivos `*.session` dão acesso à sua conta do Telegram. Trate-os como senha.
- Credenciais entram por variáveis de ambiente. Não as escreva no código.

## Instalação (Debian)

1. Crie `/opt/telegram-monitor` e copie `app.py`, `matching.py`, `templates/` e `requirements.txt`.
2. Crie o ambiente: `python3 -m venv venv && venv/bin/pip install -r requirements.txt`.
3. Copie `deploy/telegram-monitor.service.example` para `/etc/systemd/system/telegram-monitor.service`, restrinja com `chmod 600` e preencha:
   - `TG_API_ID` e `TG_API_HASH`: https://my.telegram.org
   - `TG_BOT_TOKEN`: `@BotFather`
   - `TG_CHAT_ID`: seu id numérico no Telegram
4. Mande uma mensagem qualquer para o seu bot. Sem isso ele não consegue escrever para você.
5. Faça o primeiro login à mão, porque o Telegram pede telefone e código: exporte as quatro variáveis e rode `venv/bin/uvicorn app:app --port 8888`.
6. Encerre e ative o serviço: `systemctl enable --now telegram-monitor`.

Não use a mesma sessão em duas máquinas ao mesmo tempo: o Telegram pode invalidá-la.

## Como a busca funciona

Maiúsculas, acentos, espaços e pontuação são ignorados, mas a ordem dos termos importa. `5060ti 16` encontra "RTX 5060 Ti 16GB" e "5060TI, 16 GB", e não encontra "5060 Ti 8GB".

Os termos precisam estar em sequência: "5060 Ti Infinity 16GB" não é encontrado por `5060ti 16`.

Para reduzir avisos errados:

- Termos separados por quebra de linha ou por travessão não são juntados: `vader 5` não encontra "Darth Vader - 5 anos de garantia".
- Uma palavra com `-` na frente exclui: `5060ti 16 -radeon` ignora anúncios que citam Radeon.

## Testes

```
python -m unittest -v
```

Veja também [docs/arquitetura.md](docs/arquitetura.md).
