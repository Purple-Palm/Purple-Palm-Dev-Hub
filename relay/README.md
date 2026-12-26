# Сервер отчётов

Программы Purple Palm открыты, поэтому ключ GitHub в них хранить нельзя. Отчёты с ноутбуков, на которых это разрешено,
приходят на этот сервер: Worker в Cloudflare. Он проверяет каждый отчёт и записывает его в закрытый репозиторий
`Purple-Palm/arch-update-cactus-reports`.

| Отчёт | Кто отправляет | Папка | Метка issue |
|---|---|---|---|
| Итог обновления системы | Arch Update | `logs/` | `ок`, `предупреждения`, `проблемы`, `не начато`, `chromebook` |
| Данные ноутбука | хаб | `laptops/` | `ноутбук` |
| Ошибка программы | хаб | `errors/` | `ошибка` |
| Работа программ за сутки | хаб | `daily/` | `работа программ` |

- У каждого ноутбука свой ID из 8 знаков и своя ветка `logs-ID`. Файл называется `ПАПКА/ГГГГ/ММ/ID-ДАТА-ВРЕМЯ…`.
- О каждом отчёте создаётся issue с моделью ноутбука, итогом и концом журнала. Если обновление прошло без замечаний или
  это отчёт за сутки, issue сразу закрывается. Открытыми остаются те, которые требуют внимания.

Настройка выполняется в браузере. Бесплатных тарифов GitHub и Cloudflare достаточно, банковская карта не нужна.

## Обновление кода

1. Откройте [worker.js](worker.js) и нажмите **Copy raw file** (значок копирования над кодом справа).
2. Откройте https://dash.cloudflare.com → **Workers & Pages** → `arch-update-reports` → **Edit code**.
3. Выделите весь код в редакторе (Ctrl+A), вставьте новый (Ctrl+V) и нажмите **Deploy**.
4. Проверьте **Settings** → **Observability**: журнал **Workers Logs** должен оставаться выключенным.

Настройки `REPO` и `GITHUB_TOKEN` сохраняются. Отчёты, которые прежняя версия не принимала, хранятся на ноутбуках
и отправляются в течение часа.

## Первая настройка

### 1. Закрытый репозиторий

1. Откройте https://github.com/new?name=arch-update-cactus-reports&visibility=private. Имя и видимость **Private** уже
   заполнены.
2. Включите **Add README**. Ветки ноутбуков создаются от первого коммита, а в пустом репозитории его нет.
3. Нажмите **Create repository**.
4. Чтобы отчёты не приходили на почту: **Watch** → **Participating and @mentions**, а в настройках аккаунта
   **Notifications** → **Customize email updates** не должно быть галочки **Include your own updates**.

### 2. Токен GitHub

1. Откройте https://github.com/settings/personal-access-tokens/new?name=arch-update-reports&expires_in=366&contents=write&issues=write.
2. **Resource owner**: `Purple-Palm`.
3. **Repository access**: **Only select repositories** → `arch-update-cactus-reports`. Другие репозитории не добавляйте.
4. **Permissions**: **Contents** и **Issues** со значением **Read and write**. **Metadata** GitHub добавляет сам.
5. **Generate token**. Скопируйте токен: GitHub показывает его один раз. Он нужен только на следующем шаге.

### 3. Worker в Cloudflare

1. Зарегистрируйтесь: https://dash.cloudflare.com/sign-up. Тариф выбирать не нужно.
2. **Workers & Pages** → **Create** → **Start with Hello World!** Имя: `arch-update-reports`. Нажмите **Deploy**.
   Если Cloudflare предложит выбрать поддомен, укажите нейтральный: он будет виден в открытом коде программ.
3. **Edit code** → удалите пример, вставьте код из [worker.js](worker.js) → **Deploy**.
4. **Settings** → **Variables and Secrets** → **Add**:
   - тип **Text**, имя `REPO`, значение `Purple-Palm/arch-update-cactus-reports`;
   - тип **Secret**, имя `GITHUB_TOKEN`, значение: токен из предыдущего шага.

   Нажмите **Deploy**.
5. **Settings** → **Observability** → выключите **Workers Logs** и сохраните. Cloudflare включает этот журнал сам и
   хранит в нём IP-адрес отправителя, а программы обещают, что адреса не сохраняются.
6. Скопируйте адрес со страницы Worker (**Domains & Routes**). В браузере он отвечает
   `{"ok":false,"error":"сюда отчёты отправляют методом POST"}`.

Адрес с `/report` в конце записан в программах: `ADDRESS` в `lib/report.py` хаба и `ENDPOINT` в `lib/report.py`
Arch Update.

## Проверка

```bash
curl -sS https://АДРЕС/report -H 'Content-Type: application/json' --data @- <<EOF
{"schema": 2, "id": "00000000", "time": "$(date -u +%Y-%m-%dT%H:%M:%SZ)", "program": "purple-palm-hub", "version": "0000000",
 "kind": "error", "title": "Проверка сервера", "device": {"vendor": "Test", "model": "Test"}, "data": {}, "log": "строка журнала"}
EOF
```

Ответ `{"ok":true,"issue":…}` означает, что отчёт записан. В репозитории появятся issue с меткой `ошибка` и ветка
`logs-00000000`. Их можно удалить.

| Ответ | Причина | Действие |
|---|---|---|
| `Hello World!` | в Worker остался код-пример | вставьте код и нажмите **Deploy** |
| 400 | отчёт не прошёл проверку, в ответе указано поле | сверьте отчёт с примером. Если указано поле `schema`, обновите код |
| 404 | неверный путь | адрес должен заканчиваться на `/report` |
| 429 | превышен предел отчётов | повторите через час |
| 502 | GitHub не принял запись | проверьте срок и права токена и наличие README в репозитории |
| 503 | не заданы `REPO` и `GITHUB_TOKEN` или GitHub просит подождать | проверьте настройки Worker |
| 1101, 1102 | сбой Worker | проверьте, что код вставлен целиком |

## Удаление отчётов одного ноутбука

ID указан в окне хаба: «Настройки» → «Содержимое отчётов».

1. Файлы: https://github.com/Purple-Palm/arch-update-cactus-reports/branches/all → ветка `logs-ID` → **Delete branch**.
2. Issues: в поиске укажите `is:issue ID in:title`, откройте каждый и нажмите **Delete issue**.
3. Удалите письма GitHub об этих issues, если они приходили.

Удалённая ветка ещё некоторое время доступна владельцу по прямой ссылке на коммит. Полностью стереть её может поддержка
GitHub или удаление всего репозитория.

## Замена токена

1. GitHub → **Settings** → **Developer settings** → **Fine-grained tokens** → `arch-update-reports` → **Regenerate token**.
2. Cloudflare → Worker → **Settings** → **Variables and Secrets** → `GITHUB_TOKEN` → вставьте новый токен → **Deploy**.

Пока токен не действует, отчёты хранятся на ноутбуках (до 20 на каждом) и отправляются после замены.

## Выключение

- На время: удалите `GITHUB_TOKEN` в настройках Worker.
- Полностью: удалите Worker и токен. Репозиторий с отчётами можно сохранить.

## Безопасность

- Токен даёт доступ только к файлам и issues одного закрытого репозитория. Cloudflare хранит его зашифрованным.
- Адрес сервера открыт, поэтому принимаются только отчёты установленного вида размером до 1,5 МиБ. Пределы: 6 запросов
  в час с одного адреса, 6 отчётов в час с одного ноутбука, всего 20 отчётов в час и 60 в сутки.
- IP-адрес отправителя не сохраняется и не передаётся: для подсчёта запросов в памяти хранится только его хэш.

Проверки: `node --test relay/test.mjs`, `python3 tests/test_report.py`.
