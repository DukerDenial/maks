# Схема VPN-настроек на 3 декабря 2026

Секреты (UUID клиентов, токены, `webBasePath` панели) в документ не включены.

## 1. Общая схема

```
                         Интернет
                            │
                            ▼ 443 / 80 / 9444
        ┌───────────────────────────────────────────┐
        │ RU VDS (relay), 193.233.112.89, debian12   │
        │ nginx stream: SNI-разделитель              │
        └───────────────────────────────────────────┘
              │                          │
   SNI = pc-pomosh-zelenograd.ru         │ любой другой SNI / без SNI
              │                          │ + порт 9444 + ACME (:80)
              ▼                          ▼
     сайт-заглушка               ┌─────────────────────────────┐
     127.0.0.1:8443              │ Германия, 43.245.226.95      │
     (на самом relay)            │ nginx → Xray (VLESS+XHTTP)   │
                                 └─────────────────────────────┘
                                          │
                                          ▼
                                       Интернет
```

- Клиент подключается к relay по **голому IP, без SNI**.
- Helsinki (`31.76.19.123`, ранее `152.234.227.113`/`152.234.227.185`) в схеме **больше не участвует**.

## 2. Relay: 193.233.112.89

| Компонент | Настройка |
|---|---|
| nginx stream, порт 443 | `ssl_preread`; `pc-pomosh-zelenograd.ru` → `127.0.0.1:8443`, остальное → `43.245.226.95:443` |
| Порт 9444 | пересылка на `43.245.226.95:9444` (HTTP-прокси) |
| Порт 80 | `default_server`: `/.well-known/acme-challenge/` → `proxy_pass http://43.245.226.95`; прочее → 301 на `https://pc-pomosh-zelenograd.ru` |
| Заглушка | `127.0.0.1:8443`, `root /var/www/site`, сертификат на домен |
| Домен | A-запись `pc-pomosh-zelenograd.ru` → 193.233.112.89 |

**ufw:**

```
22/tcp    ALLOW  Anywhere
80/tcp    ALLOW  Anywhere
443/tcp   ALLOW  Anywhere
9444/tcp  ALLOW  83.69.212.38        (сервер мониторинга)
```

Файлы: `/etc/nginx/nginx.conf`, `/etc/nginx/proxy.conf`.

## 3. Германия: 43.245.226.95 (de-vm-pico-107520)

| Компонент | Настройка |
|---|---|
| nginx `:443` (ssl, http2, `default_server`) | сертификат на IP `193.233.112.89`; `/gl-assets` → `127.0.0.1:10000` (Xray); остальное — статика `/var/www/greenlane` |
| nginx `:80` (`default_server`, `sites-enabled/default`) | `include snippets/acme.conf` → `/.well-known/acme-challenge/` из `/var/www/acme` |
| Xray (3x-ui) | VLESS + XHTTP, `127.0.0.1:10000` (внутренний inbound), `*:9444` (HTTP-прокси) |
| 3x-ui панель | `127.0.0.1:38417` (только localhost), сервер подписок `*:2096` (закрыт ufw) |
| Панель через nginx | `include /etc/nginx/snippets/panel.conf` в `greenlane-ip.conf`; **рекомендуется закомментировать**, доступ только через SSH-туннель |

**ufw:**

```
22/tcp    ALLOW  Anywhere
80/tcp    ALLOW  193.233.112.89
443/tcp   ALLOW  193.233.112.89
9444/tcp  ALLOW  193.233.112.89
```

**Доступ к панели:**

```bash
ssh -L 38417:127.0.0.1:38417 root@43.245.226.95
# в браузере: http://127.0.0.1:38417/<WEB_BASE_PATH>/
```

## 4. Сертификат и автопродление (Германия)

| Параметр | Значение |
|---|---|
| Идентификатор | IP `193.233.112.89` |
| Профиль / ключ | `shortlived` (6 дней) / ECDSA |
| certbot | venv `/opt/certbot`, симлинк `/usr/local/bin/certbot` |
| Файлы | `/etc/letsencrypt/live/193.233.112.89/` (симлинки на `archive/`) |
| Аутентификатор | `webroot`, `/var/www/acme` |
| Хуки | `deploy`: `reload-nginx.sh` (`systemctl reload nginx`); pre/post-хуки удалены |
| Таймер | `certbot-renew.timer`, 03:00 и 15:00 (± 30 минут) |
| Текущий срок | `notBefore=Dec 3 06:04:25`, `notAfter=Dec 9 22:04:24` 2026 GMT |
| Бэкапы | `/root/le-backup/`, `/root/hooks-bak/` |

Путь проверки продления:

```
Let's Encrypt → http://193.233.112.89:80 (relay) → proxy_pass → 43.245.226.95:80 → /var/www/acme
```

## 5. Telegram-бот (bot.py)

```
LINK_HOST=193.233.112.89
LINK_PORT=443
LINK_SNI=none
LINK_INSECURE=0
XHTTP_PATH=/gl-assets
XHTTP_MODE=packet-up
FP=chrome
```

Ссылка: `vless://<UUID>@193.233.112.89:443?encryption=none&security=tls&fp=chrome&alpn=h2&allowInsecure…`/`type=xhttp&path=%2Fgl-assets&mode=packet-up` (без `sni` и `host`; `allowInsecure` только при `LINK_INSECURE=1`).

## 6. Что видит внешний сканер

| Адрес | Результат |
|---|---|
| Relay `:443` | обычный сайт-заглушка (либо через SNI-разделитель, либо отдача с Германии) |
| Relay `:80` | редирект на `https://pc-pomosh-zelenograd.ru` |
| Relay `:9444` | `filtered` (только 83.69.212.38) |
| Германия `:443/:9444/:80` | `filtered` (только relay) |
| Германия `:22` | открыт (SSH) |
| Панель 3x-ui | не должна быть видна снаружи (после отключения `panel.conf`) |

## 7. Что осталось сделать

- [ ] Закомментировать `include /etc/nginx/snippets/panel.conf;` в `greenlane-ip.conf` и проверить, что панель по IP не открывается.
- [ ] Сменить `webBasePath` в x-ui (прежний путь был в чате).
- [ ] SSH на обоих серверах: `PasswordAuthentication no`, `fail2ban` включён, по возможности ограничить 22 порт своим IP.
- [ ] 7–8 декабря: `certbot certificates`, проверить, что продление прошло само.
- [ ] Алерт на срок сертификата (менее 36 часов) в Grafana/Alertmanager.
- [ ] Раздать пользователям новые ссылки из бота.
- [ ] Проверить рабочий ПК с Kaspersky отдельно.
