# oc-skills

Менеджер скиллов для [OpenCode v2](https://opencode.ai/docs/). Устанавливает скиллы Мэтта Покока и три скилла для дизайна: `frontend-design`, `ui-ux-pro-max` и `web-design-guidelines`.

## Установка

Нужны Git и Python 3.12+. Храни клон в постоянной папке.

```bash
git clone https://github.com/TXTX661/oc-skills.git
cd oc-skills
bash install.sh
```

На **Windows 11** после клонирования запусти `.\install.ps1` в PowerShell на локальном диске NTFS. Для OpenCode Desktop используй команды `/имя-скилла` в чате. Установщик для Windows подготовлен; работа в нативном Desktop ещё не проверена. В WSL используй Linux-инструкцию для OpenCode, работающего внутри WSL.

## Использование

```text
oc-skills list                   список скиллов
oc-skills status                 что включено в проекте
oc-skills enable design          включить набор для дизайна
oc-skills enable matt            включить набор Мэтта
oc-skills enable tdd code-review  включить отдельные скиллы
oc-skills disable design         отключить набор (all — все)
oc-skills update                 получить свежие версии скиллов
oc-skills doctor                 проверить установку
```

Запускай `enable` и `disable` из проекта или укажи `--project ПУТЬ`. Без подключения все скиллы доступны вручную: например, `/frontend-design Сделай первый экран`. Некоторые скиллы Мэтта автор оставил только для ручного вызова. Для настройки трекера и документации в проекте есть `/setup-matt-pocock-skills`.

## Свои скиллы и синхронизация

- Добавь `skills/<имя>/SKILL.md` с полями `name` и `description` и положи рядом нужные файлы. Пример формата — в [доках OpenCode](https://opencode.ai/docs/skills/). Запусти `oc-skills install`, затем при желании `oc-skills enable custom` в проекте. Для личных скиллов используй закрытый форк или отдельный приватный клон-репозиторий.
- Сохраняй изменения в Git (`git add`, `git commit`, `git push`). На другом устройстве сделай `git pull` в клоне менеджера, затем `oc-skills install`. Эта команда использует версии из `sources.lock.json`, одинаковые на всех устройствах.
- Чтобы перенести настройки конкретного проекта, сохрани `oc-skills export skills-profile.json` и перенеси этот файл через Git или другим способом. В том же проекте на другом устройстве выполни `oc-skills import skills-profile.json`. Файл содержит только имена включённых скиллов.

Код менеджера — MIT. Скиллы скачиваются из [mattpocock/skills](https://github.com/mattpocock/skills), [anthropics/skills](https://github.com/anthropics/skills), [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills) и [nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) и сохраняют условия своих авторов.
