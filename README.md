# Promoseek

**Português** | [English](README.en.md)

Monitor pessoal de promoções no Telegram. Ele lê os canais em que a sua conta está inscrita, procura palavras-chave em cada mensagem nova e avisa no seu privado por um bot. Canais e palavras são configurados em uma página web.

Cada pessoa roda a sua própria cópia, com a própria conta e o próprio bot.

## Antes de instalar

Você precisa de quatro valores do Telegram, que vão no arquivo `.env`. Reserve uns minutos e anote cada um.

### 1. Crie o seu bot

É ele que vai te mandar os avisos.

1. No Telegram, abra o [@BotFather](https://t.me/BotFather), que é o bot oficial para criar bots, e aperte **Start** (ou **Iniciar**).
2. Mande `/newbot` e responda às perguntas. A conversa é em inglês e fica parecida com esta:

```
Você:       /newbot
BotFather:  Alright, a new bot. How are we going to call it?
            (qual vai ser o nome do bot?)
Você:       Minhas promoções
BotFather:  Now let's choose a username. It must end in `bot`.
            (qual vai ser o usuário? precisa terminar em "bot")
Você:       promocoes_da_ana_bot
BotFather:  Done! You will find it at t.me/promocoes_da_ana_bot
            Use this token to access the HTTP API:
            123456789:AAExemploDeToken
```

- O **nome** é livre e pode ser trocado depois.
- O **usuário** precisa ser único no Telegram, ter de 5 a 32 letras sem acento, números ou `_`, e terminar em `bot`. Se já existir, o BotFather pede outro.
- A última linha é o **token**. Copie inteiro, com os números, os dois-pontos e o resto: é o `TG_BOT_TOKEN`.

3. Abra o link `t.me/...` que ele mandou e aperte **Start**. Sem isso, o bot não consegue escrever para você.

O token controla o bot, então trate-o como senha. Se vazar, mande `/token` ao BotFather para gerar outro.

### 2. Descubra o seu id

Abra o [@userinfobot](https://t.me/userinfobot), um bot de terceiros, e aperte **Start**. Ele responde com o seu `Id`, só números: é o `TG_CHAT_ID`. Não use o seu `@usuario` nem o id do bot.

### 3. Pegue o API ID e o API hash

Eles permitem que o Promoseek leia os canais com a sua conta.

1. Entre em https://my.telegram.org com o seu telefone, no formato `+5511999999999`. O código chega **no próprio Telegram**, não por SMS.
2. Abra **API development tools**.
3. Preencha **App title** e **Short name** com qualquer nome, como `promoseek`, e crie. O resto pode ficar como está.
4. Copie o **App api_id** (`TG_API_ID`) e o **App api_hash** (`TG_API_HASH`). O hash é secreto e o Telegram não deixa trocá-lo.

### Como fica o `.env`

Você cria esse arquivo durante a instalação, logo abaixo. Preenchido, ele começa assim:

```
TG_API_ID=1234567
TG_API_HASH=0123abcd...
TG_BOT_TOKEN=123456789:AAExemploDeToken
TG_CHAT_ID=987654321
```

O `login.py` confere tudo: no fim, o seu bot te manda "Promoseek is ready.".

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
```

Preencha o `.env` e então:

```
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
