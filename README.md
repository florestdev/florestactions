# FlorestActions

**Multi-Language Build & Deploy Utility** — десктопная GUI-утилита для сборки, упаковки и публикации проектов на Python, Java, C++ и Arduino с автоматической загрузкой бинарников в GitHub Releases.

![Python](https://img.shields.io/badge/Python-3.8%2B-blue)
![Tkinter](https://img.shields.io/badge/GUI-Tkinter-green)
![License](https://img.shields.io/badge/License-Unlicense-yellow)

---

## 📖 Оглавление

- [Что это](#-что-это)
- [Возможности](#-возможности)
- [Установка](#-установка)
- [Быстрый старт](#-быстрый-старт)
- [Подробный разбор функционала](#-подробный-разбор-функционала)
  - [Главное окно](#главное-окно)
  - [Вкладка «Сборка»](#вкладка-сборка)
  - [Вкладка «Инструменты»](#вкладка-инструменты)
  - [Вкладка «Библиотеки»](#вкладка-библиотеки)
  - [Вкладка «GitHub»](#вкладка-github)
  - [Вкладка «Лог»](#вкладка-лог)
- [Сборка по языкам](#-сборка-по-языкам)
- [Авто-сборка (watchdog)](#-авто-сборка-watchdog)
- [Полный релиз на GitHub](#-полный-релиз-на-github)
- [Конфигурация](#-конфигурация)
- [Зависимости](#-зависимости)
- [Ограничения](#-ограничения)
- [Troubleshooting](#-troubleshooting)
- [Структура проекта](#-структура-проекта)

---

## 🎯 Что это

FlorestActions — это **локальный «мини-CI»** в одном Tkinter-окне. Он автоматизирует монотонный релизный цикл:

```
сборка → поиск бинарников → git push в main → GitHub Release + загрузка файлов
```

Идея вдохновлена GitHub Actions / Jenkins, но реализована как **десктопный инструмент для соло-разработчика**, которому не нужен полноценный CI-сервер.

**Для кого:**
- Open-source разработчики, которые часто выпускают бинарные релизы
- Соло-разработчики, которым лень каждый раз вручную заливать `.exe`/`.jar` в Releases
- Мультиязычные проекты (Python + Java + C++ + Arduino в одном месте)

---

## ✨ Возможности

| Категория | Что умеет |
|---|---|
| **Сборка** | Python (PyInstaller), Java (Maven/Gradle/javac), C++ (g++), Arduino (arduino-cli) |
| **Авто-сборка** | Наблюдение за папкой через `watchdog`, пересборка при изменении файлов |
| **Версионирование** | SemVer-бампы: `Patch+`, `Minor+`, `Major+` |
| **Инструменты** | Кастомные пути к `javac`, `java`, `mvn`, `gradle`, `g++`, `pyinstaller`, `arduino-cli` |
| **Библиотеки** | Отдельные списки зависимостей для каждого языка; `pip install -r` для Python |
| **GitHub** | Проверка токена, установка remote, обычный push, **полный релиз** с бинарниками |
| **Артефакты** | Агрессивный поиск бинарников по 10 папкам + фильтр по расширениям/размеру |
| **Очистка** | Удаление `build`, `dist`, `target`, `__pycache__`, `.pio`, `out` |
| **Логи** | Полный вывод команд в отдельной вкладке + консоль |

---

## 📦 Установка

### 1. Клонируй репозиторий

```bash
git clone https://github.com/yourname/FlorestActions.git
cd FlorestActions
```

### 2. Установи зависимости

```bash
pip install -r requirements.txt
```

### 3. Запусти

```bash
python florestactions.py
```

> 💡 Tkinter идёт в комплекте с Python на Windows/macOS. На Linux может понадобиться:
> ```bash
> sudo apt install python3-tk    # Debian/Ubuntu
> sudo dnf install python3-tkinter  # Fedora
> ```

---

## 🚀 Быстрый старт

1. **Выбери папку проекта** — верхняя строка → «Выбрать…».
2. **Укажи язык** — выпадающий список (`Python / Java / C++ / Arduino`).
3. **Задай версию** — вручную или кнопкой `Patch+`.
4. **Проверь инструменты** — вкладка «Инструменты» → «Проверить все инструменты».
5. **Собери** — `📦 Релизная сборка`.
6. **Опубликуй** — вкладка «GitHub» → токен + репозиторий → `🚀 ПОЛНЫЙ РЕЛИЗ`.

---

## 🔍 Подробный разбор функционала

### Главное окно

```
┌─────────────────────────────────────────────────────────────────┐
│ Проект: [C:\myproject            ] [Выбрать…] [Открыть]          │
│ Язык: [Python▾]  Версия: [1.0.0] [Patch+] [Minor+] [Major+]     │
│ ☐ Авто-сборка                                                    │
├─────────────────────────────────────────────────────────────────┤
│ [Сборка] [Инструменты] [Библиотеки] [GitHub] [Лог]              │
│                                                                  │
│  ... содержимое вкладки ...                                      │
│                                                                  │
├─────────────────────────────────────────────────────────────────┤
│ Готов                              Инструментов найдено: 5/7    │
└─────────────────────────────────────────────────────────────────┘
```

**Элементы:**
- **Проект** — путь к корню проекта (сохраняется в конфиг).
- **Язык** — переключатель между 4 языками; меняет список библиотек и логику сборки.
- **Версия** — SemVer-строка; кнопки бампают соответствующую часть.
- **Авто-сборка** — включает watchdog (см. [ниже](#-авто-сборка-watchdog)).
- **Статус-бар** — текущее состояние + количество найденных инструментов.

---

### Вкладка «Сборка»

#### Блок «Java / Система сборки»
- **Файл сборки** — путь к `pom.xml` / `build.gradle` / `build.gradle.kts`.
- **Авто-определение** — ищет в корне и `app/`: `pom.xml`, `build.gradle`, `build.gradle.kts`.
- **Main-Class** — необязательное поле, для информации.

#### Блок «Действия»
| Кнопка | Что делает |
|---|---|
| **▶ Обычная сборка** | Быстрая проверка: `py_compile` / `mvn compile` / `gradle classes` / `javac` / `g++` |
| **📦 Релизная сборка** | Полная упаковка: PyInstaller / `mvn package` / `gradle build` / `g++` |
| **🧹 Очистить** | Удаляет `build`, `dist`, `target`, `__pycache__`, `.pio`, `out` |
| **Проверить инструменты** | Обновляет статус вкладки «Инструменты» |

#### Блок «Опции Python (PyInstaller)»
- ✅ **Один файл** (`--onefile`) — единый `.exe`/бинарник.
- ⬜ **Показывать консоль** — если снята, добавляется `--noconsole` (для GUI).

#### Блок «Результат последней сборки»
Показывает путь к артефактам после успешной сборки.

---

### Вкладка «Инструменты»

Позволяет указать **полный путь** к исполняемым файлам, если их нет в `PATH`.

| Инструмент | Для чего |
|---|---|
| `javac` | Компиляция Java (fallback) |
| `java` | Запуск Java |
| `mvn` | Maven-сборка |
| `gradle` | Gradle-сборка |
| `g++` | C++ компиляция |
| `pyinstaller` | Python-упаковка |
| `arduino-cli` | Arduino-сборка |

**Кнопки:**
- **💾 Сохранить пути** — записывает в `florest_config.json`.
- **Проверить все инструменты** — выводит `✓/✗` и путь для каждого.

> 💡 Логика поиска: сначала кастомный путь → потом `shutil.which` → потом `.exe/.cmd/.bat` (Windows).

---

### Вкладка «Библиотеки»

Списки зависимостей **отдельно для каждого языка**.

**Действия:**
- **Добавить** — вводит имя в поле и добавляет в список текущего языка.
- **Удалить** — удаляет выбранную строку.
- **Установить**:
  - Python → генерирует `requirements.txt` + `pip install -r requirements.txt`
  - Остальные → сохраняет `libraries.txt` (просто список, без установки)

---

### Вкладка «GitHub»

#### Блок «Данные GitHub»
| Поле | Описание |
|---|---|
| **Personal Access Token** | Токен с правом `repo` (кнопка «Показать» временно раскрывает) |
| **Username** | Твой GitHub-логин |
| **Репозиторий** | `owner/repo` (можно вставить URL — нормализуется) |
| **Аутентификация** | `Token` (HTTPS) или `SSH` |

**Кнопки:**
- **🔑 Создать токен (2FA)** — открывает `https://github.com/settings/tokens/new`.
- **Проверить соединение** — `Github(auth=Auth.Token(...))` + `get_user()`.
- **Установить remote** — `git remote add/set-url origin <url>`.

#### Блок «Коммит и релиз»
| Поле | Поддерживает `{version}` |
|---|---|
| Сообщение коммита | ✅ |
| Название релиза | ✅ |
| Описание | ✅ |
| Draft | чекбокс |
| Pre-release | чекбокс |

#### Кнопки действий
| Кнопка | Что делает |
|---|---|
| **💾 Сохранить GitHub** | Пишет настройки в конфиг |
| **git push (обычный)** | `git add . && git commit && git push -u origin HEAD` |
| **🚀 ПОЛНЫЙ РЕЛИЗ** | См. [раздел ниже](#-полный-релиз-на-github) |

---

### Вкладка «Лог»

Полный вывод всех команд (`stdout` + `stderr`) с таймстампами. Дублируется в консоль. Кнопка «Очистить лог».

---

## 🛠 Сборка по языкам

### Python
- **Обычная:** `python -m py_compile main.py` (проверка синтаксиса)
- **Релизная:** `pyinstaller --noconfirm --clean [--onefile] [--noconsole] main.py`
- **Результат:** `dist/`
- **Точка входа ищется:** `main.py` → `app.py` → `__main__.py` → первый `*.py`

### Java
- **Maven:** `mvn -f pom.xml -q compile` / `package` → `target/`
- **Gradle:** `gradle -p <dir> classes` / `build` → `build/libs/`
- **javac (fallback):** `javac -encoding UTF-8 -d <project> *.java`

### C++
- **Всегда:** `g++ -std=c++17 -O2 -o app-<version>[.exe] *.cpp *.cc`
- **Результат:** корень проекта

### Arduino
- **Всегда:** `arduino-cli compile --fqbn <FQBN> .`
- **FQBN спрашивается диалогом** (например, `esp32:esp32:esp32`)
- **Результат:** в кэше `arduino-cli` (⚠️ не в папке проекта — для релиза копируй вручную)

Подробное пособие по каждому языку — см. отдельный документ (если есть) или раздел «Сборка по языкам».

---

## 👁 Авто-сборка (watchdog)

- Включается галочкой **«Авто-сборка»**.
- Требует `pip install watchdog`.
- Наблюдает за папкой проекта рекурсивно.
- **Cooldown:** 2.8 с между сборками.
- **Игнорирует:** `.git`, `__pycache__`, `.idea`, `build`, `dist`, `target`, `.class`, `.o`, `.pyc`, `.jar`, `.exe`, `.bin`.
- При изменении файла запускает **обычную** сборку (не релизную).

> ⚠️ Не включай для Arduino — сборка спрашивает FQBN диалогом, будет спамить.

---

## 🚀 Полный релиз на GitHub

Кнопка **«🚀 ПОЛНЫЙ РЕЛИЗ (код в main + бинарники)»** выполняет 4 шага:

### Шаг 1/4 — Обновление main
```bash
git init                              # если нет .git
git branch -M main
git add .
git commit -m "<commit_message>"
git push -u origin HEAD:main --force
```
> ⚠️ `--force` используется, чтобы гарантировать «код на GitHub = код в папке». Опасно при командной работе.

### Шаг 2/4 — Создание Release
```python
repo.create_git_release(
    tag=f"v{version}",
    name=release_name,
    message=release_body,
    draft=draft,
    prerelease=prerelease
)
```
Если тег уже существует — предлагает удалить старый релиз.

### Шаг 3/4 — Поиск артефактов
`find_artifacts()` ищет в:
- Папках: `dist`, `target`, `build`, `out`, `bin`, `release`, `releases`, `output`, `artifacts`, `pkg`, `package` (рекурсивно)
- Корне проекта

**Расширения:** `.exe .jar .bin .hex .elf .zip .tar.gz .7z .msi .dmg .appimage .deb .rpm .apk`

**Фильтр:** файлы > 1 КБ, без дубликатов.

### Шаг 4/4 — Загрузка
```python
for art in artifacts:
    release.upload_asset(str(art))
```

> ⚠️ Загружаются **файлы**, а не папки. PyInstaller без `--onefile` создаёт папку `dist/main/` — упакуй в `.zip` вручную.

---

## ⚙️ Конфигурация

Хранится в `florest_config.json` рядом со скриптом.

```json
{
  "project_path": "C:/myproject",
  "language": "Python",
  "version": "1.0.0",
  "auto_build": false,
  "libraries": {
    "Python": ["requests", "numpy"],
    "Java": [],
    "C++": [],
    "Arduino": []
  },
  "build": {
    "java_build_file": "",
    "java_main_class": "",
    "custom_tools": {
      "javac": "", "java": "", "mvn": "", "gradle": "",
      "g++": "", "pyinstaller": "", "arduino-cli": ""
    }
  },
  "github": {
    "token": "ghp_...",
    "username": "yourname",
    "repo": "yourname/myproject",
    "auth_type": "token",
    "commit_message": "Release v{version}",
    "release_name": "Release v{version}",
    "release_body": "Автоматический релиз FlorestActions\n\nВерсия: {version}",
    "draft_release": false,
    "prerelease": false
  }
}
```

> 🔒 **Безопасность:** токен хранится в plaintext. Не коммить `florest_config.json` в публичный репозиторий, добавь в `.gitignore`.

---

## 📋 Зависимости

### Обязательные
- **Python 3.8+**
- **tkinter** (идёт с Python на Windows/macOS; на Linux — `python3-tk`)

### Опциональные
| Пакет | Для чего | Без него |
|---|---|---|
| `watchdog` | Авто-сборка | Функция отключена, лог предупреждает |
| `PyGithub` | GitHub Release | Релизы недоступны, лог предупреждает |

### Внешние инструменты (по языкам)
- **Python:** `pyinstaller` (для релиза)
- **Java:** `mvn` **или** `gradle` **или** `javac` (JDK)
- **C++:** `g++` (MinGW/MSYS2 на Windows)
- **Arduino:** `arduino-cli`
- **GitHub:** `git`

---

## ⚠️ Ограничения

1. **Только GitHub** — не GitLab/Gitea/Bitbucket.
2. **Нет CI/CD** — локальный инструмент, не замена GitHub Actions.
3. **`--force` push в main** — может перезаписать чужие коммиты.
4. **Токен в plaintext** — не для shared-машин.
5. **Нет checksums/подписи** артефактов.
6. **Только файлы, не папки** — при загрузке артефактов.
7. **C++ собирается «в лоб»** — без CMake/Makefile, без `-l`/`-I` флагов.
8. **Arduino-бинарники вне проекта** — нужно копировать вручную перед релизом.
9. **Нет changelog-генерации** — пиши `release_body` вручную.
10. **Нет матрицы ОС** — бинарники не помечаются под платформу.

---

## 🧯 Troubleshooting

| Проблема | Решение |
|---|---|
| `⚠ watchdog не установлен` | `pip install watchdog` |
| `⚠ PyGithub не установлен` | `pip install PyGithub` |
| `Инструмент не найден` | Укажи полный путь во вкладке «Инструменты» |
| `Главный .py файл не найден` | Переименуй точку входа в `main.py`/`app.py` |
| `Maven (mvn) не найден!` | Установи Maven или укажи путь |
| `Gradle не найден` | Используй `gradlew` или укажи `gradle` |
| `g++ не найден!` | Установи MinGW/MSYS2 |
| `arduino-cli не найден` | Установи CLI: `arduino-cli` |
| `Push failed` | Проверь токен, remote, права `repo` |
| `Бинарники не найдены!` | Сначала нажми «📦 Релизная сборка» |
| `Релиз уже существует` | Подтверди удаление старого |
| Кириллица ломается в Java | `MAVEN_OPTS=-Dfile.encoding=UTF-8` |
| Антивирус ругается на `.exe` | Ложное срабатывание `--onefile`, попробуй без него |

---

## 📁 Структура проекта

```
FlorestActions/
├── florestactions.py      # основной скрипт (всё в одном файле)
├── florest_config.json    # конфиг (создаётся при первом запуске)
├── requirements.txt       # Python-зависимости
├── README.md              # этот файл
└── .gitignore             # игнорирует florest_config.json, build/, dist/...
```

**Архитектура скрипта:**

```
florestactions.py
├── Константы (CONFIG_FILE, DEFAULT_CONFIG, SUPPORTED_LANGUAGES)
├── Утилиты
│   ├── deep_update()      # мерж конфигов
│   ├── load_config()      # загрузка с дефолтами
│   ├── save_config()
│   ├── which()            # поиск исполняемого файла
│   ├── run_command()      # subprocess-обёртка
│   └── bump_version()     # SemVer
├── BuildHandler(FileSystemEventHandler)  # watchdog
└── FlorestActions(tk.Tk)  # главное окно
    ├── _create_ui()              # построение интерфейса
    │   ├── _create_build_tab()
    │   ├── _create_tools_tab()
    │   ├── _create_libs_tab()
    │   ├── _create_github_tab()
    │   └── _create_log_tab()
    ├── Логика конфига (load/save)
    ├── Сборка
    │   ├── _build()
    │   ├── _build_python()
    │   ├── _build_java()
    │   ├── _build_cpp()
    │   └── _build_arduino()
    ├── Watchdog (start/stop/toggle)
    └── GitHub
        ├── test_github_connection()
        ├── set_git_remote()
        ├── git_push()
        ├── find_artifacts()
        └── create_github_release()
```

---

## 🤝 Contributing

Pull requests приветствуются. Идеи для развития:

- [ ] Генерация `.github/workflows/release.yml` из GUI
- [ ] Changelog из git-коммитов
- [ ] Checksums (SHA256) для артефактов
- [ ] Шифрование токена через `keyring`
- [ ] Поддержка GitLab
- [ ] CMake/Makefile для C++
- [ ] Матрица ОС для артефактов
- [ ] Убрать `--force` push, сделать PR-флоу

---

## 📄 Лицензия

The Unlicense

---

## ⚠️ Disclaimer

`florest_config.json` содержит **Personal Access Token в открытом виде**. Не коммить его в публичные репозитории. Добавь в `.gitignore`:

```gitignore
florest_config.json
```
---

# requirements.txt

```txt
# ============================================================
# FlorestActions — Python dependencies
# Python 3.8+
# ============================================================

# --- Обязательные ---
# tkinter идёт в комплекте с Python на Windows/macOS.
# На Linux установи отдельно:
#   Debian/Ubuntu: sudo apt install python3-tk
#   Fedora:        sudo dnf install python3-tkinter

# --- Опциональные (но рекомендованные) ---

# Авто-сборка при изменении файлов (watchdog)
watchdog>=3.0.0

# GitHub Releases через API (PyGithub)
PyGithub>=2.1.1

# --- Зависимости PyGithub (ставятся автоматически) ---
# requests
# pyjwt[crypto]
# pynacl
# deprecated
# urllib3
```

> 💡 Если ставишь **только** базовую сборку (без авто-сборки и GitHub) — можно не устанавливать ничего: скрипт запустится и без `watchdog`/`PyGithub`, просто с предупреждениями в логе.


- **`LICENSE`** (MIT)
- **Скрипт `run.sh` / `run.bat`** для запуска в один клик
- **Раздел README под конкретный язык** (углублённый, как отдельное пособие)
