# Promoseek

Monitor pessoal de promoções no Telegram. Ele lê os canais em que a sua conta está inscrita, procura palavras-chave em cada mensagem nova e avisa no seu privado por um bot. Canais e palavras são configurados em uma página web.

Cada pessoa roda a sua própria cópia, com a própria conta e o próprio bot.

## Antes de instalar

Você precisa de três coisas do Telegram:

1. **API ID e API hash**: entre em https://my.telegram.org e abra "API development tools".
2. **Um bot**: converse com o `@BotFather`, use `/newbot` e guarde o token. Depois abra o seu bot e aperte **Start**, senão ele não consegue escrever para você.
3. **Seu id numérico**: o `@userinfobot` informa.

## Instalar com Docker

```
git clone https://github.com/mrtiago/promoseek.git
cd promoseek
cp .env.example .env
chmod 600 .env
```

Preencha o `.env`, faça o login (o Telegram pede telefone e código) e inicie:

```
docker compose run --rm promoseek python login.py
docker compose up -d
```

Abra http://localhost:8888.

## Instalar sem Docker

Precisa de Python 3.11 ou mais novo.

```
python -m venv venv
venv/bin/pip install -r requirements.txt
cp .env.example .env
chmod 600 .env
venv/bin/python login.py
venv/bin/uvicorn app:app --port 8888
```

No Windows, pule o `chmod` e troque `venv/bin/` por `venv\Scripts\`.

Para rodar como serviço no Linux, crie um usuário `promoseek`, instale em `/opt/promoseek` com esse usuário como dono e copie `deploy/promoseek.service` para `/etc/systemd/system/`.

## Usar

1. Digite o nome de um canal em que você já está inscrito e selecione na lista.
2. Adicione palavras-chave a ele.

Se a página não ficar "Online", ela mostra o motivo no topo. Se pedir um novo login, pare o Promoseek antes de rodar o `login.py`.

### Como a busca funciona

Maiúsculas, acentos, espaços e pontuação são ignorados, mas a ordem dos termos importa.

| Palavra-chave | Encontra | Não encontra |
|---|---|---|
| `5060ti 16` | "RTX 5060 Ti 16GB", "5060TI, 16 GB" | "5060 Ti 8GB", "5060 Ti Infinity 16GB" |
| `5060ti 16 -radeon` | o mesmo, menos anúncios que citam Radeon | |
| `vader 5` | "Vader 5 Pro" | "Darth Vader - 5 anos de garantia" |

## Segurança

- Por padrão a página só abre no próprio computador. Antes de abrir na rede local, defina `PROMOSEEK_PASSWORD`. Sem senha, ela só responde por IP ou `localhost`, não por nome de domínio. Não exponha na internet sem HTTPS.
- Os arquivos `*.session` dão acesso à sua conta do Telegram. Trate-os como senha, assim como o `.env`.
- Não use a mesma sessão em duas máquinas ao mesmo tempo: o Telegram pode invalidá-la.
- O Promoseek usa a sua conta pessoal pela API do Telegram. Leia os [termos da API](https://core.telegram.org/api/terms).

## Desenvolver

```
pip install -r requirements-dev.txt
python -m unittest -v
```

Os testes não acessam o Telegram. Veja [docs/arquitetura.md](docs/arquitetura.md).

## Licença

[MIT](LICENSE)
