#!/usr/bin/env python3
"""Manage the user's OpenCode skills, with project-local opt-in for discovery."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor


HOME = Path.home()
WINDOWS = os.name == "nt"
REPO = Path(__file__).resolve().parent
CONFIG = Path(os.getenv("XDG_CONFIG_HOME") or HOME / ".config") / "opencode"
if os.getenv("OC_SKILLS_CONFIG"):
    CONFIG = Path(os.environ["OC_SKILLS_CONFIG"]).expanduser().absolute()
STORE = Path(os.getenv("XDG_DATA_HOME") or HOME / ".local/share") / "oc-skills"
if WINDOWS and not os.getenv("XDG_DATA_HOME"):
    STORE = Path(os.environ["LOCALAPPDATA"]) / "oc-skills"
CURRENT = STORE / "current"
LOCAL = Path(".opencode/skills/oc-skills")
IGNORE = "# oc-skills: локальные ссылки на скиллы OpenCode\n*\n"
REPOS = {
    "matt": "mattpocock/skills",
    "anthropic": "anthropics/skills",
    "vercel": "vercel-labs/agent-skills",
    "uix": "nextlevelbuilder/ui-ux-pro-max-skill",
}
MATT = {
    "ask-matt": "Подобрать скилл или порядок действий",
    "code-review": "Проверить изменения, стандарты кода и соответствие ТЗ",
    "codebase-design": "Спроектировать интерфейсы и границы модулей",
    "diagnosing-bugs": "Воспроизвести ошибку и найти её причину",
    "domain-modeling": "Уточнить термины, глоссарий и архитектурные решения",
    "grill-with-docs": "Уточнить замысел и оформить проектные решения",
    "implement": "Реализовать задачу по спецификации или тикетам",
    "implement-spec": "Реализовать спецификацию по связанным задачам",
    "improve-codebase-architecture": "Провести аудит архитектуры и подготовить HTML-отчёт",
    "pr": "Подготовить описание pull request",
    "prototype": "Сделать прототип логики или варианты интерфейса",
    "research": "Исследовать вопрос и записать выводы с источниками",
    "retro": "Разобрать сессию и предложить улучшения",
    "setup-matt-pocock-skills": "Настроить трекер задач и документацию проекта",
    "tdd": "Разработать функциональность через тесты",
    "to-spec": "Превратить обсуждение в спецификацию",
    "to-tickets": "Разбить план на задачи и определить зависимости",
    "triage": "Разобрать и классифицировать задачи и запросы",
    "wayfinder": "Спланировать большой проект через ключевые решения",
    "wizard": "Создать интерактивный Bash-помощник",
    "grill-me": "Уточнить идею или план вопросами по одному",
    "grilling": "Проверить предположения и выявить пробелы в плане",
    "handoff": "Подготовить контекст для следующей сессии",
    "teach": "Организовать обучение по выбранной теме",
    "to-questionnaire": "Подготовить вопросы для другого человека",
    "wait-what": "Объяснить предыдущий ответ проще и понятнее",
    "writing-for-agents": "Подготовить инструкции, AGENTS.md и скиллы",
}
DESIGN = {
    "frontend-design": "Создать визуальную концепцию и вёрстку лендинга или интерфейса",
    "ui-ux-pro-max": "Подобрать дизайн-систему, палитру, типографику и UX-паттерны",
    "web-design-guidelines": "Проверить интерфейс, доступность и удобство использования",
}
CUSTOM = {}
CATALOG = MATT | DESIGN
GROUPS = {"matt": MATT, "design": DESIGN, "custom": CUSTOM, "all": CATALOG}

INTERVIEW = "grill-with-docs"
SETUP = "project-setup"
SETUP_DESCRIPTION = "Подобрать пресет скиллов для проекта по итогам интервью о проекте"
MINI = ("tdd", "diagnosing-bugs")
CLI = ("codebase-design", "tdd", "diagnosing-bugs", "code-review")
APP = (*CLI, "prototype", "frontend-design", "ui-ux-pro-max")
WEB = (*APP, "web-design-guidelines")
WEB_LARGE = (*WEB, "research", "domain-modeling", "pr")
PRESETS = {
    "mini": ("Скрипт, бот, мини-утилита или прототип", MINI),
    "cli": ("CLI, библиотека, бэкенд или API без интерфейса", CLI),
    "app": ("Портативное или десктопное приложение с окном", APP),
    "web": ("Сайт или веб-приложение", WEB),
    "web-large": ("Крупный сайт или веб-продукт", WEB_LARGE),
}


def show_presets():
    for name, (description, skills) in PRESETS.items():
        print(f"{name} ({len(skills)}) — {description}\n  {', '.join(skills)}")
    print("Подобрать пресет в чате OpenCode: /project-setup в корне проекта.")
    print("oc-skills preset ИМЯ заменяет все локальные подключения oc-skills в проекте.")


def load_custom():
    for entry in sorted((REPO / "skills").glob("*/SKILL.md")):
        name = entry.parent.name
        if (name in CATALOG or name in GROUPS or name == SETUP
                or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name)):
            raise ValueError(f"Недопустимое или занятое имя скилла: {name}")
        CUSTOM[name] = f"Свой скилл: {name}"
    CATALOG.update(CUSTOM)


def prompt(name, task):
    extra = " Для интервью используй также скилл `grilling`." if name == "grill-me" else ""
    return (f"Я вызываю скилл `{name}`. Загрузи его инструментом skill с id "
            f"`{name}` и следуй его инструкциям.{extra}\n\n{task}").strip()


def command(name):
    desc = json.dumps(CATALOG[name], ensure_ascii=False)
    return f"---\ndescription: {desc}\n---\n{prompt(name, '$ARGUMENTS')}\n"


def setup_command():
    desc = json.dumps(SETUP_DESCRIPTION, ensure_ascii=False)
    return f"---\ndescription: {desc}\n---\n{prompt(SETUP, '$ARGUMENTS')}\n"


def global_links(names):
    for name in names:
        yield CONFIG / "skills" / name, CURRENT / "manual" / name
        yield CONFIG / "commands" / f"{name}.md", CURRENT / "commands" / f"{name}.md"


def original(name):
    group = "matt" if name in MATT else "design" if name in DESIGN else "custom"
    return CURRENT / group / name


def project_skill(name):
    # Only presets and their exported profiles opt into the project interview.
    if name == INTERVIEW:
        return REPO / "presets" / name
    return original(name)


def junction(path):
    return WINDOWS and path.is_junction()


def present(path):
    return path.exists() or path.is_symlink() or junction(path)


def owned(path, target):
    if path.is_symlink() or junction(path):
        link = path.readlink()
        if WINDOWS:
            return Path(str(link).removeprefix("\\\\?\\")) == target
        return link == target
    if WINDOWS and target.parent == CURRENT / "commands" and path.is_file() and target.is_file():
        return path.read_bytes() == target.read_bytes()
    return False


def register(path, target):
    if WINDOWS and target.is_dir():
        # CPython can create NTFS junctions without launching PowerShell per skill.
        import _winapi
        _winapi.CreateJunction(str(target), str(path))
    elif WINDOWS:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
            tmp.write(target.read_bytes())
        temporary = Path(tmp.name)
        try:
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
    else:
        path.symlink_to(target)


def unregister(path):
    if junction(path):
        path.rmdir()
    else:
        path.unlink()


def installed():
    manifest = CURRENT / "manifest.json"
    if manifest.is_file():
        return json.loads(manifest.read_text(encoding="utf-8"))
    return {}


def check_links(names):
    for path, target in global_links(names):
        if present(path) and not owned(path, target):
            raise ValueError(f"Чужой файл или ссылка: {path}. Изменения отменены.")
    if present(CURRENT) and (not installed() or junction(CURRENT)
                             or CURRENT.is_symlink() != (not WINDOWS)):
        raise ValueError(f"Неизвестное хранилище: {CURRENT}")


def checksum(root):
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if path.is_symlink() or junction(path):
            raise ValueError(f"Неожиданная ссылка в наборе: {path}")
        if path.is_file() and "__pycache__" not in path.parts and path != root / "manifest.json":
            digest.update(str(path.relative_to(root)).encode() + b"\0")
            digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def source(repos, name):
    if name in CUSTOM:
        return REPO / "skills" / name
    if name in MATT:
        roots = [repos / "matt/skills" / group for group in ("engineering", "productivity")]
        return next((root / name for root in roots if (root / name).is_dir()), roots[0] / name)
    return repos / {
        "frontend-design": "anthropic/skills/frontend-design",
        "web-design-guidelines": "vercel/skills/web-design-guidelines",
        "ui-ux-pro-max": "uix/.claude/skills/ui-ux-pro-max",
    }[name]


def prepare(repos, release, commits):
    """Keep upstream skill files; only the global entry points disable discovery."""
    (release / "commands").mkdir(parents=True)
    (release / "licenses").mkdir()
    auto = []
    for key in REPOS:
        root = repos / key
        license_file = root / "LICENSE"
        if license_file.is_file() and not license_file.is_symlink():
            shutil.copyfile(license_file, release / "licenses" / f"{key}.txt")
    for name in CATALOG:
        src = source(repos, name)
        base = REPO / "skills" if name in CUSTOM else repos
        if not src.resolve().is_relative_to(base.resolve()) or src.is_symlink() or junction(src):
            raise ValueError(f"Недопустимый путь скилла: {src}")
        dest = release / original(name).relative_to(CURRENT)
        if any(p.is_symlink() or junction(p) for p in src.rglob("*")):
            raise ValueError(f"Ссылки внутри исходного скилла: {name}")
        shutil.copytree(src, dest, symlinks=True, ignore=shutil.ignore_patterns("__pycache__"))
        text = (dest / "SKILL.md").read_text(encoding="utf-8")
        header, sep, body = text.removeprefix("---\n").partition("\n---\n")
        if (not text.startswith("---\n") or not sep or not body.strip()
                or f"name: {name}" not in header.splitlines()
                or not re.search(r"(?m)^description: .+", header)):
            raise ValueError(f"Неожиданный формат SKILL.md: {name}")
        manual = "disable-model-invocation: true" in header.splitlines()
        if "opencode/autoinvoke" in header or ("disable-model-invocation" in header and not manual):
            raise ValueError(f"Проверьте изменения правил автовызова в {name}")
        folder = release / "manual" / name
        # Share all assets, including the UI/UX search database, via hard links.
        shutil.copytree(dest, folder, copy_function=shutil.copy2 if WINDOWS else os.link)
        if not manual:
            auto.append(name)
            entry = folder / "SKILL.md"
            entry.unlink()
            entry.write_text(f"---\n{header}\ndisable-model-invocation: true\n---\n{body}", encoding="utf-8")
        (release / "commands" / f"{name}.md").write_text(command(name), encoding="utf-8")
    setup = REPO / "presets" / SETUP
    if (setup.is_symlink() or junction(setup) or not (setup / "SKILL.md").is_file()
            or any(p.is_symlink() or junction(p) for p in setup.rglob("*"))):
        raise ValueError(f"Неожиданный формат SKILL.md: {SETUP}")
    setup_dest = release / "manual" / SETUP
    shutil.copytree(setup, setup_dest)
    text = (setup_dest / "SKILL.md").read_text(encoding="utf-8")
    header, sep, body = text.removeprefix("---\n").partition("\n---\n")
    if (not text.startswith("---\n") or not sep or not body.strip()
            or f"name: {SETUP}" not in header.splitlines()
            or not re.search(r"(?m)^description: .+", header)
            or "disable-model-invocation: true" not in header.splitlines()):
        raise ValueError(f"Неожиданный формат SKILL.md: {SETUP}")
    (release / "commands" / f"{SETUP}.md").write_text(setup_command(), encoding="utf-8")
    info = {"commits": commits, "skills": list(CATALOG), "auto": auto, "setup": SETUP,
            "sha256": checksum(release)}
    (release / "manifest.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    return info


def install(repos, commits):
    old = installed()
    old_names = set(old.get("skills", MATT | DESIGN if old else {}))
    check_links(sorted(old_names | CATALOG.keys() | {SETUP}))
    STORE.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=STORE) as work:
        work = Path(work)
        stage = work / "stage"
        info = prepare(repos, stage, commits)
        if WINDOWS:
            old_dir = work / "previous"
            if CURRENT.exists():
                if checksum(CURRENT) != old["sha256"]:
                    raise ValueError(f"Файлы изменены: {CURRENT}. Сохранены без перезаписи.")
                CURRENT.rename(old_dir)
            try:
                stage.rename(CURRENT)
            except OSError:
                if old_dir.exists():
                    old_dir.rename(CURRENT)
                raise
        else:
            release = STORE / ("release-" + info["sha256"][:16])
            if release.exists():
                if release.is_symlink() or checksum(release) != info["sha256"]:
                    raise ValueError(f"Файлы изменены: {release}. Сохранены без перезаписи.")
                shutil.copyfile(stage / "manifest.json", release / "manifest.json")
            else:
                stage.rename(release)
            pointer = work / "current"
            pointer.symlink_to(release.name)
            pointer.replace(CURRENT)
        for path, target in global_links([*CATALOG, SETUP]):
            path.parent.mkdir(parents=True, exist_ok=True)
            if not owned(path, target):
                register(path, target)
        for path, _ in global_links(sorted(old_names - CATALOG.keys() - {SETUP})):
            if present(path):
                unregister(path)
    print(f"Установлено: {len(CATALOG)}. Автоподбор: {len(info['auto'])} оригинальных скиллов"
          f" в пресетах {', '.join(PRESETS)}.")
    print("В проекте откройте чат OpenCode и введите /project-setup.")
    print("При необходимости обновите список в OpenCode командой /reload.")


def fetch_archive(repo, ref, path):
    """Get a GitHub ZIP on Windows, where Desktop users may not have Git."""
    import stat
    import zipfile
    from urllib.request import urlopen

    archive = path.with_suffix(".zip")
    with urlopen(f"https://codeload.github.com/{repo}/zip/{ref}", timeout=90) as response:
        with archive.open("xb") as out:
            shutil.copyfileobj(response, out)
    try:
        contents = zipfile.ZipFile(archive)
    except zipfile.BadZipFile as exc:
        raise ValueError(f"Не удалось прочитать ZIP от GitHub: {repo}") from exc
    with contents as z:
        commit = z.comment.decode("ascii")
        if not re.fullmatch(r"[0-9a-f]{40}", commit) or ref not in ("HEAD", commit):
            raise ValueError(f"Неверная версия архива {repo}")
        prefix = f"{repo.split('/')[-1]}-{ref}/"
        for entry in z.infolist():
            if not entry.filename.startswith(prefix):
                raise ValueError(f"Неожиданный корень архива {repo}")
            name = entry.filename[len(prefix):]
            if entry.is_dir() or not (name == "LICENSE" or name.startswith(("skills/", ".claude/skills/"))):
                continue
            if (stat.S_ISLNK(entry.external_attr >> 16) or "\\" in name or ":" in name
                    or any(not part or part.endswith((" ", ".")) for part in name.split("/"))):
                raise ValueError(f"Недопустимый путь в архиве {repo}: {name}")
            dest = path / name
            if not dest.resolve().is_relative_to(path.resolve()):
                raise ValueError(f"Путь вне архива {repo}: {name}")
            dest.parent.mkdir(parents=True, exist_ok=True)
            with z.open(entry) as src, dest.open("xb") as out:
                shutil.copyfileobj(src, out)
    return commit


def update(locked=False):
    revisions = json.loads((REPO / "sources.lock.json").read_text(encoding="utf-8")) if locked else {}
    with tempfile.TemporaryDirectory(prefix="oc-skills-") as tmp:
        def fetch(key):
            url = f"https://github.com/{REPOS[key]}.git"
            path = Path(tmp) / key
            if locked:
                remote_ref = revisions[REPOS[key]]
                if not re.fullmatch(r"[0-9a-f]{40}", remote_ref):
                    raise ValueError(f"Неверный commit для {REPOS[key]}")
            else:
                remote_ref = "HEAD"
            if WINDOWS:
                return fetch_archive(REPOS[key], remote_ref, path)
            subprocess.run(["git", "init", "-q", path], check=True)
            git = ["git", "-C", path, "-c", "core.autocrlf=false"]
            subprocess.run([*git, "fetch", "-q", "--depth=1", "--no-tags", url, remote_ref],
                           check=True, timeout=180)
            subprocess.run([*git, "checkout", "-q", "--detach", "FETCH_HEAD"], check=True)
            return subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
        with ThreadPoolExecutor(max_workers=4) as pool:
            commits = dict(zip(REPOS.values(), pool.map(fetch, REPOS)))
        install(Path(tmp), commits)


def project_root(explicit):
    if explicit:
        root = Path(explicit).expanduser().resolve(strict=True)
        if not root.is_dir():
            raise ValueError(f"Не каталог: {root}")
        return root
    cwd = Path.cwd()
    for directory in [cwd, *cwd.parents]:
        if (directory / ".git").exists() or (directory / LOCAL / ".gitignore").is_file():
            return directory
        if directory in (HOME, HOME / "Work"):
            break
    return cwd


def validate(root):
    if root == root.parent or root in (HOME, HOME / "Work", HOME / ".config", HOME / ".local"):
        raise ValueError(f"{root} — общая папка. Перейдите в проект или укажите --project ПУТЬ.")
    path = root
    for part in LOCAL.parts:
        path /= part
        if path.is_symlink() or junction(path) or (path.exists() and not path.is_dir()):
            raise ValueError(f"Небезопасный путь: {path}")
    marker = path / ".gitignore"
    if path.exists() and (marker.is_symlink() or not marker.is_file()
                          or marker.read_text(encoding="utf-8") != IGNORE):
        raise ValueError(f"Каталог не принадлежит oc-skills: {path}")


def active(root):
    folder = root / LOCAL
    if not folder.is_dir():
        return set()
    return {p.name for p in folder.iterdir() if p.name != ".gitignore" and owned(p, project_skill(p.name))}


def inherited(root):
    return set().union(*(active(parent) for parent in root.parents))


def selection(items):
    names = set()
    for item in items:
        if item in GROUPS:
            names.update(GROUPS[item])
        elif item in CATALOG:
            names.add(item)
        else:
            raise ValueError(f"Неизвестный скилл или набор: {item}. См. oc-skills list.")
    return names


def check_selection(folder, names, before):
    for name in sorted(names):
        if ((name not in before and present(folder / name)) or present(folder.parent / name)
                or present(folder.parent / f"{name}.md")):
            raise ValueError(f"В проекте уже есть собственный скилл {name}. Изменения отменены.")
        if not (project_skill(name) / "SKILL.md").is_file():
            raise ValueError(f"Отсутствует {name}. См. oc-skills doctor.")
    if INTERVIEW in names:
        for helper in ("grilling", "domain-modeling"):
            path = CONFIG / "skills" / helper
            if not owned(path, CURRENT / "manual" / helper) or not (path / "SKILL.md").is_file():
                raise ValueError(f"Для {INTERVIEW} нужен {helper}. См. oc-skills doctor.")


def apply_links(folder, missing, remove):
    """Add first and roll back a failed switch to the previous selection."""
    marker = folder / ".gitignore"
    added, removed = [], []
    try:
        if missing and not folder.exists():
            folder.mkdir(parents=True)
            marker.write_text(IGNORE, encoding="utf-8")
        for name in sorted(missing):
            register(folder / name, project_skill(name))
            added.append(name)
        for name in sorted(remove):
            unregister(folder / name)
            removed.append(name)
    except (OSError, subprocess.SubprocessError):
        for name in removed:
            register(folder / name, project_skill(name))
        for name in added:
            unregister(folder / name)
        raise
    finally:
        if folder.exists() and list(folder.iterdir()) == [marker]:
            marker.unlink()
            folder.rmdir()


def change(root, action, requested, auto):
    validate(root)
    before = active(root)
    if action == "enable":
        desired = before | (requested & auto)
    elif action == "disable":
        desired = before - requested
    else:  # preset replaces the local selection; import extends it.
        unavailable = requested - auto - {INTERVIEW}
        if unavailable:
            raise ValueError("Недоступны для автоподбора: " + ", ".join(sorted(unavailable)))
        desired = requested if action == "preset" else before | requested

    missing, remove = desired - before, before - desired
    check_selection(root / LOCAL, desired if action == "preset" else missing, before)
    apply_links(root / LOCAL, missing, remove)
    if action != "disable":
        print(f"Подключено: {len(missing)}.")
    if action in ("disable", "preset"):
        print(f"Отключено: {len(remove)}.")
    if action == "enable" and requested - auto - before:
        skipped = requested - auto - before
        print("Пропущены (ручной вызов у автора): " + ", ".join(sorted(skipped)))
        if INTERVIEW in skipped:
            print("grill-with-docs вызывается вручную: /grill-with-docs или через /project-setup.")
    status(root, auto)


def color(text, code):
    if sys.stdout.isatty() and "NO_COLOR" not in os.environ:
        return f"\033[{code}m{text}\033[0m"
    return text


def status(root, auto, detailed=False):
    here, parents = active(root), inherited(root)
    auto = auto | {INTERVIEW}
    enabled = (here | parents) & auto
    print(f"Проект: {root}")
    preset = next((name for name, (_, skills) in PRESETS.items() if here == set(skills)), None)
    print("Локальный пресет: " + (preset or ("свой набор" if here else "нет")))
    if detailed:
        for group in ("design", "matt", "custom"):
            if not GROUPS[group]:
                continue
            print(color(f"\n{group} ({len(GROUPS[group])})", 1))
            for name, description in GROUPS[group].items():
                if name in enabled:
                    state = color("● вкл.   ", 32)
                elif name not in auto:
                    state = color("◇ вручную", 33)
                else:
                    state = color("○ выкл.  ", 90)
                print(f"  {state}  /{name:<30} {description}")
    else:
        for name in sorted(here & auto):
            print(color("  ● ", 32) + f"{name:<30} {CATALOG[name]}")
    if here - auto:
        print("Устаревшие подключения (очистить: oc-skills disable all): " + ", ".join(sorted(here - auto)))
    if parents:
        print("Из родительских папок: " + ", ".join(sorted(parents)))
    if INTERVIEW in enabled:
        print("grill-with-docs: проектная версия, может обновлять GLOSSARY.md и фиксировать решения в ADR.")
    print(f"Автоподбор: {len(enabled)}/{len(auto)}. Вручную: {len(CATALOG)}. Список: oc-skills list")


def doctor(root, info):
    check_links([*CATALOG, SETUP])
    for path, target in global_links([*CATALOG, SETUP]):
        if not owned(path, target) or not path.exists():
            raise ValueError(f"Повреждена регистрация: {path}. Выполните oc-skills update.")
    if checksum(CURRENT.resolve()) != info["sha256"]:
        raise ValueError("Содержимое набора изменилось с момента установки.")
    if present(root / LOCAL):
        validate(root)
        available = set(info["auto"]) | {INTERVIEW}
        for link in (root / LOCAL).iterdir():
            if link.name == ".gitignore":
                continue
            if (link.name not in available
                    or not owned(link, project_skill(link.name)) or not (link / "SKILL.md").is_file()):
                raise ValueError(f"Неизвестный файл или повреждённая ссылка: {link}")
    print(color(f"Исправны: {len(CATALOG) + 1} скиллов, {len(CATALOG) + 1} команд и файлы набора.", 32))
    for repo, commit in info["commits"].items():
        print(f"  {repo:<39} {commit[:12]}")
    status(root, set(info["auto"]))


HELP = """Управление скиллами OpenCode

  oc-skills list                     Все скиллы и описания
  oc-skills status                   Что подключено к текущему проекту
  oc-skills presets                  Состав пресетов mini, cli, app, web, web-large
  oc-skills preset web               Заменить локальный набор пресетом web
  oc-skills enable design            Подключить набор для дизайна
  oc-skills enable matt              Подключить скиллы Мэтта с автовызовом
  oc-skills enable tdd code-review   Подключить отдельные скиллы
  oc-skills disable design           Отключить набор в этом проекте
  oc-skills disable all              Убрать все ссылки oc-skills проекта
  oc-skills run grill-me "Мой план"  Открыть OpenCode и вызвать скилл
  oc-skills install                  Установить зафиксированные версии
  oc-skills update                   Скачать актуальные версии с GitHub
  oc-skills export profile.json      Сохранить список скиллов проекта
  oc-skills import profile.json      Подключить скиллы из списка
  oc-skills doctor                   Проверить файлы и ссылки

В OpenCode откройте корень проекта и введите /project-setup: скилл проведёт
интервью grill-with-docs, запишет решения в GLOSSARY.md и ADR и включит
подходящий пресет. Пресеты: mini, cli, app, web, web-large.
Наборы: matt, design, custom, all. Можно перечислить несколько через пробел.
Пресет заменяет локальные подключения oc-skills, включая свои скиллы.
По умолчанию используется корень Git или текущая папка. Явное указание:
  oc-skills --project ~/Work/site enable design
Настройки действуют и во вложенных папках. В OpenCode можно всегда
вызвать /имя-скилла с текстом задачи. Пример: /tdd Добавь тест формы.
Для первичной настройки трекера и документации: /setup-matt-pocock-skills
"""

def main():
    parser = argparse.ArgumentParser(usage="oc-skills [--project ПУТЬ] КОМАНДА [СКИЛЛЫ…]",
                                     description=HELP, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-p", "--project", metavar="ПУТЬ", help="точная папка проекта")
    parser.add_argument("action", nargs="?", choices=[
        "list", "status", "presets", "preset", "enable", "disable", "run",
        "doctor", "install", "update", "export", "import", "help",
    ])
    parser.add_argument("items", nargs="*")
    args = parser.parse_intermixed_args()
    if not args.action or args.action == "help":
        print(HELP)
        return
    if args.action == "preset":
        if len(args.items) != 1 or args.items[0] not in PRESETS:
            raise ValueError("Укажите один пресет: " + ", ".join(PRESETS) + ". См. oc-skills presets.")
    elif args.action in ("export", "import"):
        if len(args.items) != 1:
            raise ValueError("Укажите путь к JSON-файлу.")
    elif args.action in ("enable", "disable", "run"):
        if not args.items:
            raise ValueError("Укажите имя скилла или набора. См. oc-skills list.")
    elif args.items:
        raise ValueError(f"Лишние аргументы: {' '.join(args.items)}")
    if args.action == "presets":
        show_presets()
        return
    load_custom()
    if args.action in ("install", "update"):
        update(locked=args.action == "install")
        return
    info = installed()
    if not info:
        raise ValueError("Скиллы не установлены. Выполните oc-skills install.")
    if set(info.get("skills", MATT | DESIGN)) != CATALOG.keys():
        raise ValueError("Каталог изменился. Выполните oc-skills install или oc-skills update.")
    auto = set(info["auto"])
    root = project_root(args.project)
    if args.action == "run":
        name, *words = args.items
        if name not in CATALOG:
            raise ValueError(f"Укажите один скилл из oc-skills list: {name}")
        executable = shutil.which("opencode")
        if not executable:
            raise ValueError("OpenCode CLI не найден в PATH. В Desktop используйте /" + name)
        result = subprocess.run([executable, "--prompt", prompt(name, " ".join(words))],
                                cwd=root if args.project else None)
        sys.exit(result.returncode)
    elif args.action == "preset":
        change(root, "preset", set(PRESETS[args.items[0]][1]), auto)
    elif args.action in ("enable", "disable"):
        names = selection(args.items)
        if args.action == "disable" and "all" in args.items:
            names.update(active(root))
        change(root, args.action, names, auto)
    elif args.action == "export":
        names = sorted(active(root) & (auto | {INTERVIEW}))
        Path(args.items[0]).write_text(json.dumps({"skills": names}, indent=2) + "\n", encoding="utf-8")
    elif args.action == "import":
        profile = json.loads(Path(args.items[0]).read_text(encoding="utf-8"))
        if (not isinstance(profile, dict) or not isinstance(profile.get("skills"), list)
                or any(not isinstance(name, str) for name in profile["skills"])):
            raise ValueError("Профиль должен содержать список установленных скиллов с автовызовом.")
        change(root, "import", set(profile["skills"]), auto)
    elif args.action == "doctor":
        doctor(root, info)
    else:
        status(root, auto, args.action == "list")


if __name__ == "__main__":
    if WINDOWS:
        # Redirected output otherwise uses the system ANSI code page.
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(f"oc-skills: {exc}")
