# oc-skills

Менеджер скиллов для [OpenCode v2](https://opencode.ai/docs/). Устанавливает скиллы один раз: вручную их можно вызывать везде, а автоподбор включается отдельно для каждого проекта.

## Установка

Нужны OpenCode v2, Git и Python 3.12+. Держите клон в постоянной папке: команда `oc-skills` запускается из него.

**Linux / WSL**
```bash
git clone https://github.com/TXTX661/oc-skills.git
cd oc-skills
bash install.sh
```

**Windows 11:** после клонирования запустите `.\install.ps1` в PowerShell на локальном диске NTFS. Нативная интеграция с OpenCode Desktop пока не проверена. Если OpenCode работает внутри WSL, используйте инструкцию для Linux.

## Использование

### Вызвать скилл вручную

Введите в чате OpenCode `/имя-скилла` и задачу, например:

```text
/frontend-design Сделай первый экран лендинга
```

Для ручного вызова `enable` не нужен. Из терминала с установленным OpenCode CLI можно запустить `oc-skills run frontend-design "Сделай первый экран лендинга"`.

### Включить или отключить автоподбор в проекте

В терминале перейдите в папку проекта. После `enable` или `disable` укажите **имя скилла**, **название набора** или несколько имён через пробел. `enable` позволяет агенту самому выбирать эти скиллы, когда они подходят к задаче. `disable` убирает их из автоподбора; ручные `/команды` остаются.

```bash
cd ~/Work/my-project
oc-skills enable design tdd         # Набор для дизайна + скилл TDD
oc-skills disable ui-ux-pro-max      # Отключить только один скилл из design
oc-skills disable design            # Отключить оставшиеся скиллы design; tdd останется
oc-skills status                    # Посмотреть, что включено
oc-skills disable all               # Снять все локальные подключения oc-skills
```

Доступные наборы:

- `design` — `frontend-design`, `ui-ux-pro-max`, `web-design-guidelines`.
- `matt` — скиллы Мэтта Покока. Скиллы, которые автор оставил только для ручного вызова, не включаются автоматически.
- `custom` — ваши скиллы из `skills/`.
- `all` — все наборы.

`oc-skills list` показывает имена скиллов и их статус. Для раздельного управления проектами запускайте команды в корне нужного репозитория или укажите путь: `oc-skills --project "/путь/к/проекту" enable design`. Вложенные папки наследуют настройки: отключайте унаследованные скиллы в той папке, где они были включены.

## Свои скиллы и синхронизация

1. Добавьте `skills/<имя>/SKILL.md` с полями `name` и `description` ([формат OpenCode](https://opencode.ai/docs/skills/)). Положите вспомогательные файлы рядом и запустите `oc-skills install`. Для скиллов, которые не хотите публиковать, используйте отдельный приватный репозиторий.
2. Сохраните изменения в Git и отправьте их через `git push`. На другом устройстве выполните `git pull` в клоне менеджера, затем `oc-skills install`: он использует зафиксированные в `sources.lock.json` версии.
3. Чтобы перенести подключения проекта, выполните в нём `oc-skills export skills-profile.json`. Перенесите файл на другое устройство и запустите там `oc-skills import skills-profile.json` из папки проекта. Импорт добавляет скиллы из списка к уже включённым.

`oc-skills update` загружает свежие версии скиллов без изменения файла фиксации. `oc-skills doctor` проверяет установку и ссылки.

## Лицензия

Менеджер — [MIT](LICENSE). Скиллы загружаются из оригинальных репозиториев: [Matt Pocock](https://github.com/mattpocock/skills), [Anthropic](https://github.com/anthropics/skills), [Vercel](https://github.com/vercel-labs/agent-skills) и [Next Level Builder](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill). Для них действуют условия авторов.
