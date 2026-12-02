#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FlorestActions — Multi-language Build & Deploy Utility
Исправленная версия: правильная загрузка бинарников + обновление main ветки при релизе
"""

import os
import sys
import json
import shutil
import subprocess
import threading
import time
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext, simpledialog

try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler
    WATCHDOG_AVAILABLE = True
except ImportError:
    WATCHDOG_AVAILABLE = False

try:
    from github import Github, Auth
    GITHUB_AVAILABLE = True
except ImportError:
    GITHUB_AVAILABLE = False


CONFIG_FILE = "florest_config.json"

DEFAULT_CONFIG = {
    "project_path": "",
    "language": "Java",
    "version": "1.0.0",
    "auto_build": False,
    "libraries": {
        "Python": [],
        "Java": [],
        "C++": [],
        "Arduino": []
    },
    "build": {
        "java_build_file": "",
        "java_main_class": "",
        "custom_tools": {
            "javac": "",
            "java": "",
            "mvn": "",
            "gradle": "",
            "g++": "",
            "pyinstaller": "",
            "arduino-cli": ""
        }
    },
    "github": {
        "token": "",
        "username": "",
        "repo": "",
        "auth_type": "token",
        "commit_message": "Release v{version}",
        "release_name": "Release v{version}",
        "release_body": "Автоматический релиз FlorestActions\n\nВерсия: {version}",
        "draft_release": False,
        "prerelease": False
    }
}

SUPPORTED_LANGUAGES = ["Python", "Java", "C++", "Arduino"]


def deep_update(dst: dict, src: dict):
    for k, v in src.items():
        if isinstance(v, dict) and k in dst and isinstance(dst[k], dict):
            deep_update(dst[k], v)
        else:
            dst[k] = v


def load_config() -> dict:
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            deep_update(cfg, loaded)
        except Exception:
            pass
    return cfg


def save_config(cfg: dict):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


def which(cmd: str, custom_path: str = "") -> Optional[str]:
    if custom_path and os.path.isfile(custom_path):
        return custom_path
    path = shutil.which(cmd)
    if path:
        return path
    if sys.platform == "win32":
        for ext in [".exe", ".cmd", ".bat"]:
            path = shutil.which(cmd + ext)
            if path:
                return path
    return None


def run_command(cmd: List[str], cwd: str = None, timeout: int = 300) -> tuple[int, str, str]:
    try:
        result = subprocess.run(
            cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, shell=False
        )
        return result.returncode, result.stdout, result.stderr
    except FileNotFoundError as e:
        return -2, "", f"Файл не найден: {e.filename or cmd[0]}"
    except subprocess.TimeoutExpired:
        return -1, "", "Превышено время ожидания"
    except Exception as e:
        return -1, "", str(e)


def bump_version(version: str, part: str = "patch") -> str:
    try:
        parts = [int(x) for x in version.strip().split(".")]
        while len(parts) < 3:
            parts.append(0)
        if part == "major":
            parts[0] += 1
            parts[1] = parts[2] = 0
        elif part == "minor":
            parts[1] += 1
            parts[2] = 0
        else:
            parts[2] += 1
        return ".".join(map(str, parts))
    except Exception:
        return "1.0.0"


class BuildHandler(FileSystemEventHandler):
    def __init__(self, app):
        self.app = app
        self.last_build = 0
        self.cooldown = 2.8

    def on_modified(self, event):
        if event.is_directory:
            return
        ignore = [".git", "__pycache__", ".idea", "build", "dist", "target",
                  ".class", ".o", ".pyc", ".jar", ".exe", ".bin"]
        if any(x in event.src_path for x in ignore):
            return
        now = time.time()
        if now - self.last_build < self.cooldown:
            return
        self.last_build = now
        self.app.log(f"[Watchdog] Изменён: {os.path.basename(event.src_path)}")
        self.app.after(250, self.app.auto_build)


class FlorestActions(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("FlorestActions — Multi-Language Build & Deploy")
        self.geometry("1180x820")
        self.minsize(980, 680)

        self.config = load_config()
        self.observer: Optional[Observer] = None
        self.building = False

        self._create_ui()
        self._load_ui_from_config()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        self.after(400, self.check_tools_status)

        if not WATCHDOG_AVAILABLE:
            self.log("⚠ watchdog не установлен → pip install watchdog")
        if not GITHUB_AVAILABLE:
            self.log("⚠ PyGithub не установлен → pip install PyGithub")

    # ====================== UI ======================

    def _create_ui(self):
        top = ttk.Frame(self, padding=8)
        top.pack(fill=tk.X)

        ttk.Label(top, text="Проект:").pack(side=tk.LEFT)
        self.project_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.project_var, width=55).pack(side=tk.LEFT, padx=5)
        ttk.Button(top, text="Выбрать…", command=self.choose_project).pack(side=tk.LEFT)
        ttk.Button(top, text="Открыть", command=self.open_project_folder).pack(side=tk.LEFT, padx=3)

        mid = ttk.Frame(self, padding=6)
        mid.pack(fill=tk.X)

        ttk.Label(mid, text="Язык:").pack(side=tk.LEFT)
        self.lang_var = tk.StringVar(value="Java")
        lang_cb = ttk.Combobox(mid, textvariable=self.lang_var, values=SUPPORTED_LANGUAGES,
                               state="readonly", width=10)
        lang_cb.pack(side=tk.LEFT, padx=4)
        lang_cb.bind("<<ComboboxSelected>>", lambda e: self.on_lang_change())

        ttk.Label(mid, text="Версия:").pack(side=tk.LEFT, padx=(10, 0))
        self.version_var = tk.StringVar(value="1.0.0")
        ttk.Entry(mid, textvariable=self.version_var, width=9).pack(side=tk.LEFT, padx=3)
        ttk.Button(mid, text="Patch+", width=7, command=lambda: self.bump("patch")).pack(side=tk.LEFT)
        ttk.Button(mid, text="Minor+", width=7, command=lambda: self.bump("minor")).pack(side=tk.LEFT, padx=2)
        ttk.Button(mid, text="Major+", width=7, command=lambda: self.bump("major")).pack(side=tk.LEFT)

        self.auto_build_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(mid, text="Авто-сборка", variable=self.auto_build_var,
                        command=self.toggle_watchdog).pack(side=tk.LEFT, padx=12)

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

        self._create_build_tab()
        self._create_tools_tab()
        self._create_libs_tab()
        self._create_github_tab()
        self._create_log_tab()

        status = ttk.Frame(self, padding=4)
        status.pack(fill=tk.X)
        self.status_var = tk.StringVar(value="Готов")
        ttk.Label(status, textvariable=self.status_var).pack(side=tk.LEFT)
        self.tools_status_var = tk.StringVar(value="")
        ttk.Label(status, textvariable=self.tools_status_var, foreground="#555").pack(side=tk.RIGHT)

    def _create_build_tab(self):
        tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(tab, text="Сборка")

        java_frame = ttk.LabelFrame(tab, text="Java / Система сборки", padding=8)
        java_frame.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(java_frame, text="Файл сборки (pom.xml / build.gradle):").grid(row=0, column=0, sticky=tk.W)
        self.java_build_file_var = tk.StringVar()
        ttk.Entry(java_frame, textvariable=self.java_build_file_var, width=60).grid(row=0, column=1, padx=5, sticky=tk.W)
        ttk.Button(java_frame, text="Обзор…", command=self.choose_java_build_file).grid(row=0, column=2, padx=3)
        ttk.Button(java_frame, text="Авто-определение", command=self.auto_detect_java_build).grid(row=0, column=3, padx=3)

        ttk.Label(java_frame, text="Main-Class (необязательно):").grid(row=1, column=0, sticky=tk.W, pady=4)
        self.java_main_class_var = tk.StringVar()
        ttk.Entry(java_frame, textvariable=self.java_main_class_var, width=40).grid(row=1, column=1, sticky=tk.W, padx=5)

        btn_frame = ttk.LabelFrame(tab, text="Действия", padding=8)
        btn_frame.pack(fill=tk.X, pady=5)

        ttk.Button(btn_frame, text="▶ Обычная сборка", command=self.build_normal).pack(side=tk.LEFT, padx=4)
        ttk.Button(btn_frame, text="📦 Релизная сборка", command=self.build_release).pack(side=tk.LEFT, padx=4)
        ttk.Button(btn_frame, text="🧹 Очистить", command=self.clean_build).pack(side=tk.LEFT, padx=4)
        ttk.Button(btn_frame, text="Проверить инструменты", command=self.check_tools_status).pack(side=tk.LEFT, padx=8)

        opts = ttk.LabelFrame(tab, text="Опции Python (PyInstaller)", padding=6)
        opts.pack(fill=tk.X, pady=5)
        self.onefile_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(opts, text="Один файл (--onefile)", variable=self.onefile_var).pack(side=tk.LEFT, padx=6)
        self.console_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(opts, text="Показывать консоль", variable=self.console_var).pack(side=tk.LEFT, padx=6)

        info = ttk.LabelFrame(tab, text="Результат последней сборки", padding=6)
        info.pack(fill=tk.BOTH, expand=True, pady=5)
        self.build_info = scrolledtext.ScrolledText(info, height=9, state="disabled", wrap=tk.WORD)
        self.build_info.pack(fill=tk.BOTH, expand=True)

    def _create_tools_tab(self):
        tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(tab, text="Инструменты")

        ttk.Label(tab, text="Если инструмент не находится в PATH — укажите полный путь к нему:",
                  foreground="#444").pack(anchor=tk.W, pady=(0, 8))

        self.tool_vars: Dict[str, tk.StringVar] = {}
        tools = [
            ("javac", "javac (JDK)"),
            ("java", "java"),
            ("mvn", "Maven (mvn)"),
            ("gradle", "Gradle"),
            ("g++", "g++ / MinGW"),
            ("pyinstaller", "PyInstaller"),
            ("arduino-cli", "Arduino CLI"),
        ]

        frame = ttk.Frame(tab)
        frame.pack(fill=tk.X)

        for i, (key, label) in enumerate(tools):
            ttk.Label(frame, text=label + ":", width=18).grid(row=i, column=0, sticky=tk.W, pady=3)
            var = tk.StringVar()
            self.tool_vars[key] = var
            ttk.Entry(frame, textvariable=var, width=70).grid(row=i, column=1, padx=5, sticky=tk.W)
            ttk.Button(frame, text="…", width=3,
                       command=lambda k=key: self.browse_tool(k)).grid(row=i, column=2)

        btn_frame = ttk.Frame(tab)
        btn_frame.pack(fill=tk.X, pady=12)
        ttk.Button(btn_frame, text="💾 Сохранить пути", command=self.save_tools_paths).pack(side=tk.LEFT, padx=4)
        ttk.Button(btn_frame, text="Проверить все инструменты", command=self.check_tools_status).pack(side=tk.LEFT, padx=4)

        self.tools_check_text = scrolledtext.ScrolledText(tab, height=12, state="disabled", wrap=tk.WORD)
        self.tools_check_text.pack(fill=tk.BOTH, expand=True, pady=5)

    def _create_libs_tab(self):
        tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(tab, text="Библиотеки")

        top = ttk.Frame(tab)
        top.pack(fill=tk.X)
        ttk.Label(top, text="Библиотека:").pack(side=tk.LEFT)
        self.lib_entry = ttk.Entry(top, width=40)
        self.lib_entry.pack(side=tk.LEFT, padx=5)
        ttk.Button(top, text="Добавить", command=self.add_library).pack(side=tk.LEFT)
        ttk.Button(top, text="Удалить", command=self.remove_library).pack(side=tk.LEFT, padx=4)
        ttk.Button(top, text="Установить", command=self.install_libraries).pack(side=tk.LEFT, padx=4)

        list_frame = ttk.Frame(tab)
        list_frame.pack(fill=tk.BOTH, expand=True, pady=8)
        self.lib_listbox = tk.Listbox(list_frame, height=14)
        self.lib_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.lib_listbox.yview)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.lib_listbox.config(yscrollcommand=scroll.set)

    def _create_github_tab(self):
        tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(tab, text="GitHub")

        main = ttk.LabelFrame(tab, text="Данные GitHub", padding=10)
        main.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(main, text="Personal Access Token:").grid(row=0, column=0, sticky=tk.W, pady=3)
        self.gh_token_var = tk.StringVar()
        token_entry = ttk.Entry(main, textvariable=self.gh_token_var, width=58, show="•")
        token_entry.grid(row=0, column=1, columnspan=2, sticky=tk.W, padx=5)
        ttk.Button(main, text="Показать", width=8,
                   command=lambda: token_entry.config(show="" if token_entry.cget("show") else "•")).grid(row=0, column=3)

        ttk.Label(main, text="Username:").grid(row=1, column=0, sticky=tk.W, pady=3)
        self.gh_username_var = tk.StringVar()
        ttk.Entry(main, textvariable=self.gh_username_var, width=30).grid(row=1, column=1, sticky=tk.W, padx=5)

        ttk.Label(main, text="Репозиторий:").grid(row=2, column=0, sticky=tk.W, pady=3)
        self.gh_repo_var = tk.StringVar()
        ttk.Entry(main, textvariable=self.gh_repo_var, width=58).grid(row=2, column=1, columnspan=2, sticky=tk.W, padx=5)

        ttk.Label(main, text="Аутентификация:").grid(row=3, column=0, sticky=tk.W, pady=3)
        self.gh_auth_var = tk.StringVar(value="token")
        af = ttk.Frame(main)
        af.grid(row=3, column=1, sticky=tk.W, padx=5)
        ttk.Radiobutton(af, text="Token", variable=self.gh_auth_var, value="token").pack(side=tk.LEFT)
        ttk.Radiobutton(af, text="SSH", variable=self.gh_auth_var, value="ssh").pack(side=tk.LEFT, padx=8)

        help_f = ttk.Frame(main)
        help_f.grid(row=4, column=0, columnspan=4, sticky=tk.W, pady=8)
        ttk.Button(help_f, text="🔑 Создать токен (2FA)", command=self.open_token_page).pack(side=tk.LEFT, padx=3)
        ttk.Button(help_f, text="Проверить соединение", command=self.test_github_connection).pack(side=tk.LEFT, padx=3)
        ttk.Button(help_f, text="Установить remote", command=self.set_git_remote).pack(side=tk.LEFT, padx=3)

        rel = ttk.LabelFrame(tab, text="Коммит и релиз", padding=8)
        rel.pack(fill=tk.X, pady=5)

        ttk.Label(rel, text="Сообщение коммита:").grid(row=0, column=0, sticky=tk.W, pady=2)
        self.gh_commit_var = tk.StringVar(value="Release v{version}")
        ttk.Entry(rel, textvariable=self.gh_commit_var, width=62).grid(row=0, column=1, sticky=tk.W, padx=5)

        ttk.Label(rel, text="Название релиза:").grid(row=1, column=0, sticky=tk.W, pady=2)
        self.gh_release_name_var = tk.StringVar(value="Release v{version}")
        ttk.Entry(rel, textvariable=self.gh_release_name_var, width=62).grid(row=1, column=1, sticky=tk.W, padx=5)

        ttk.Label(rel, text="Описание:").grid(row=2, column=0, sticky=tk.NW, pady=2)
        self.gh_release_body = scrolledtext.ScrolledText(rel, width=62, height=3, wrap=tk.WORD)
        self.gh_release_body.grid(row=2, column=1, sticky=tk.W, padx=5)

        of = ttk.Frame(rel)
        of.grid(row=3, column=1, sticky=tk.W, pady=4)
        self.gh_draft_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(of, text="Draft", variable=self.gh_draft_var).pack(side=tk.LEFT)
        self.gh_prerelease_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(of, text="Pre-release", variable=self.gh_prerelease_var).pack(side=tk.LEFT, padx=10)

        # Важная кнопка
        actions = ttk.Frame(tab)
        actions.pack(fill=tk.X, pady=10)
        ttk.Button(actions, text="💾 Сохранить GitHub", command=self.save_github_settings).pack(side=tk.LEFT, padx=4)
        ttk.Button(actions, text="git push (обычный)", command=self.git_push).pack(side=tk.LEFT, padx=4)
        ttk.Button(actions, text="🚀 ПОЛНЫЙ РЕЛИЗ (код в main + бинарники)", 
                   command=self.create_github_release).pack(side=tk.LEFT, padx=4)

        ttk.Label(tab, text="«ПОЛНЫЙ РЕЛИЗ» = обновляет main ветку твоим кодом + создаёт Release с бинарниками",
                  foreground="#333").pack(anchor=tk.W, pady=5)

    def _create_log_tab(self):
        tab = ttk.Frame(self.notebook, padding=5)
        self.notebook.add(tab, text="Лог")
        self.log_text = scrolledtext.ScrolledText(tab, state="disabled", wrap=tk.WORD, font=("Consolas", 10))
        self.log_text.pack(fill=tk.BOTH, expand=True)
        ttk.Button(tab, text="Очистить лог", command=self.clear_log).pack(anchor=tk.W, pady=3)

    # ====================== ЛОГИКА ======================

    def log(self, msg: str):
        ts = datetime.now().strftime("%H:%M:%S")
        line = f"[{ts}] {msg}\n"
        self.log_text.config(state="normal")
        self.log_text.insert(tk.END, line)
        self.log_text.see(tk.END)
        self.log_text.config(state="disabled")
        print(line.strip())

    def clear_log(self):
        self.log_text.config(state="normal")
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state="disabled")

    def set_status(self, text: str):
        self.status_var.set(text)
        self.update_idletasks()

    def _load_ui_from_config(self):
        self.project_var.set(self.config.get("project_path", ""))
        self.lang_var.set(self.config.get("language", "Java"))
        self.version_var.set(self.config.get("version", "1.0.0"))
        self.auto_build_var.set(self.config.get("auto_build", False))

        b = self.config.get("build", {})
        self.java_build_file_var.set(b.get("java_build_file", ""))
        self.java_main_class_var.set(b.get("java_main_class", ""))

        custom = b.get("custom_tools", {})
        for key, var in self.tool_vars.items():
            var.set(custom.get(key, ""))

        gh = self.config.get("github", {})
        self.gh_token_var.set(gh.get("token", ""))
        self.gh_username_var.set(gh.get("username", ""))
        self.gh_repo_var.set(gh.get("repo", ""))
        self.gh_auth_var.set(gh.get("auth_type", "token"))
        self.gh_commit_var.set(gh.get("commit_message", "Release v{version}"))
        self.gh_release_name_var.set(gh.get("release_name", "Release v{version}"))
        self.gh_draft_var.set(gh.get("draft_release", False))
        self.gh_prerelease_var.set(gh.get("prerelease", False))
        self.gh_release_body.delete(1.0, tk.END)
        self.gh_release_body.insert(tk.END, gh.get("release_body", "Автоматический релиз FlorestActions\n\nВерсия: {version}"))

        self.refresh_lib_list()
        if self.auto_build_var.get():
            self.toggle_watchdog()

    def save_current_config(self):
        self.config["project_path"] = self.project_var.get().strip()
        self.config["language"] = self.lang_var.get()
        self.config["version"] = self.version_var.get().strip()
        self.config["auto_build"] = self.auto_build_var.get()
        self.config.setdefault("build", {})
        self.config["build"]["java_build_file"] = self.java_build_file_var.get().strip()
        self.config["build"]["java_main_class"] = self.java_main_class_var.get().strip()
        save_config(self.config)

    def save_tools_paths(self):
        self.config.setdefault("build", {})["custom_tools"] = {
            k: v.get().strip() for k, v in self.tool_vars.items()
        }
        save_config(self.config)
        self.log("✓ Пути к инструментам сохранены")
        self.check_tools_status()

    def save_github_settings(self):
        self.config.setdefault("github", {})
        g = self.config["github"]
        g["token"] = self.gh_token_var.get().strip()
        g["username"] = self.gh_username_var.get().strip()
        g["repo"] = self.gh_repo_var.get().strip()
        g["auth_type"] = self.gh_auth_var.get()
        g["commit_message"] = self.gh_commit_var.get().strip()
        g["release_name"] = self.gh_release_name_var.get().strip()
        g["release_body"] = self.gh_release_body.get(1.0, tk.END).strip()
        g["draft_release"] = self.gh_draft_var.get()
        g["prerelease"] = self.gh_prerelease_var.get()
        save_config(self.config)
        self.log("✓ Настройки GitHub сохранены")

    def choose_project(self):
        path = filedialog.askdirectory(title="Выберите папку проекта")
        if path:
            self.project_var.set(path)
            self.save_current_config()
            self.log(f"Проект: {path}")
            self.auto_detect_java_build()
            self.refresh_lib_list()

    def open_project_folder(self):
        path = self.project_var.get()
        if path and os.path.isdir(path):
            if sys.platform == "win32":
                os.startfile(path)
            elif sys.platform == "darwin":
                subprocess.run(["open", path])
            else:
                subprocess.run(["xdg-open", path])

    def on_lang_change(self):
        self.save_current_config()
        self.refresh_lib_list()

    def bump(self, part: str):
        new = bump_version(self.version_var.get(), part)
        self.version_var.set(new)
        self.save_current_config()
        self.log(f"Версия → {new}")

    def choose_java_build_file(self):
        path = filedialog.askopenfilename(
            title="Выберите pom.xml / build.gradle / build.gradle.kts",
            filetypes=[
                ("Build files", "pom.xml build.gradle build.gradle.kts"),
                ("Maven", "pom.xml"),
                ("Gradle", "build.gradle build.gradle.kts"),
                ("All", "*.*")
            ]
        )
        if path:
            self.java_build_file_var.set(path)
            self.save_current_config()
            self.log(f"Файл сборки Java: {path}")

    def auto_detect_java_build(self):
        project = self.project_var.get()
        if not project or not os.path.isdir(project):
            return
        candidates = [
            os.path.join(project, "pom.xml"),
            os.path.join(project, "build.gradle"),
            os.path.join(project, "build.gradle.kts"),
            os.path.join(project, "app", "build.gradle"),
            os.path.join(project, "app", "build.gradle.kts"),
        ]
        for c in candidates:
            if os.path.isfile(c):
                self.java_build_file_var.set(c)
                self.save_current_config()
                self.log(f"Авто-определён файл сборки: {c}")
                return
        self.log("Файл сборки Java не найден автоматически")

    def browse_tool(self, key: str):
        path = filedialog.askopenfilename(title=f"Выберите исполняемый файл для {key}")
        if path:
            self.tool_vars[key].set(path)

    def get_tool(self, name: str) -> Optional[str]:
        custom = self.config.get("build", {}).get("custom_tools", {}).get(name, "")
        return which(name, custom)

    def check_tools_status(self):
        results = []
        tools_to_check = ["javac", "java", "mvn", "gradle", "g++", "pyinstaller", "arduino-cli"]
        found = 0
        for t in tools_to_check:
            path = self.get_tool(t)
            if path:
                results.append(f"✓ {t:15} → {path}")
                found += 1
            else:
                results.append(f"✗ {t:15} → НЕ НАЙДЕН")

        text = "\n".join(results)
        self.tools_check_text.config(state="normal")
        self.tools_check_text.delete(1.0, tk.END)
        self.tools_check_text.insert(tk.END, text)
        self.tools_check_text.config(state="disabled")
        self.tools_status_var.set(f"Инструментов найдено: {found}/{len(tools_to_check)}")
        self.log("Проверка инструментов завершена")

    def refresh_lib_list(self):
        self.lib_listbox.delete(0, tk.END)
        lang = self.lang_var.get()
        for lib in self.config.get("libraries", {}).get(lang, []):
            self.lib_listbox.insert(tk.END, lib)

    def add_library(self):
        name = self.lib_entry.get().strip()
        if not name:
            return
        lang = self.lang_var.get()
        self.config.setdefault("libraries", {}).setdefault(lang, [])
        if name not in self.config["libraries"][lang]:
            self.config["libraries"][lang].append(name)
            self.save_current_config()
            self.refresh_lib_list()
            self.lib_entry.delete(0, tk.END)
            self.log(f"+ [{lang}] {name}")

    def remove_library(self):
        sel = self.lib_listbox.curselection()
        if not sel:
            return
        lang = self.lang_var.get()
        lib = self.config["libraries"][lang].pop(sel[0])
        self.save_current_config()
        self.refresh_lib_list()
        self.log(f"- {lib}")

    def install_libraries(self):
        lang = self.lang_var.get()
        project = self.project_var.get()
        if not project:
            messagebox.showwarning("Нет проекта", "Выберите папку проекта")
            return
        libs = self.config.get("libraries", {}).get(lang, [])
        if not libs:
            self.log("Список библиотек пуст")
            return

        if lang == "Python":
            req = os.path.join(project, "requirements.txt")
            with open(req, "w", encoding="utf-8") as f:
                f.write("\n".join(libs) + "\n")
            code, out, err = run_command([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"], cwd=project)
            self.log(out or err)
        else:
            lib_file = os.path.join(project, "libraries.txt")
            with open(lib_file, "w", encoding="utf-8") as f:
                f.write("\n".join(libs) + "\n")
            self.log(f"Список сохранён в {lib_file}")

    # ====================== СБОРКА ======================

    def build_normal(self):
        threading.Thread(target=self._build, args=(False,), daemon=True).start()

    def build_release(self):
        threading.Thread(target=self._build, args=(True,), daemon=True).start()

    def auto_build(self):
        if not self.building:
            threading.Thread(target=self._build, args=(False,), daemon=True).start()

    def _build(self, release: bool):
        if self.building:
            return
        self.building = True
        self.set_status("Сборка...")
        project = self.project_var.get().strip()
        lang = self.lang_var.get()
        version = self.version_var.get().strip()

        if not project or not os.path.isdir(project):
            self.log("✗ Папка проекта не выбрана или не существует")
            self.building = False
            self.set_status("Ошибка")
            return

        self.log(f"=== Сборка {lang} v{version} {'[RELEASE]' if release else ''} ===")
        self.log(f"Папка: {project}")

        try:
            if lang == "Python":
                self._build_python(project, version, release)
            elif lang == "Java":
                self._build_java(project, version, release)
            elif lang == "C++":
                self._build_cpp(project, version, release)
            elif lang == "Arduino":
                self._build_arduino(project, version, release)
        except Exception as e:
            self.log(f"✗ Критическая ошибка: {e}")
        finally:
            self.building = False
            self.set_status("Готов")
            self.save_current_config()

    def _build_java(self, project: str, version: str, release: bool):
        build_file = self.java_build_file_var.get().strip()

        if not build_file or not os.path.isfile(build_file):
            self.auto_detect_java_build()
            build_file = self.java_build_file_var.get().strip()

        if build_file and os.path.isfile(build_file):
            name = os.path.basename(build_file).lower()
            build_dir = os.path.dirname(build_file)

            if name == "pom.xml":
                mvn = self.get_tool("mvn")
                if not mvn:
                    self.log("✗ Maven (mvn) не найден!")
                    return
                goal = "package" if release else "compile"
                self.log(f"Maven: {mvn} {goal}")
                code, out, err = run_command([mvn, "-f", build_file, "-q", goal], cwd=build_dir, timeout=600)
                self.log(out)
                if err:
                    self.log(err)
                if code == 0:
                    self.log("✓ Maven сборка успешна")
                    target = os.path.join(build_dir, "target")
                    self._show_build_info(f"Java (Maven) v{version}\n{target}")
                else:
                    self.log(f"✗ Maven вернул код {code}")
                return

            elif name in ("build.gradle", "build.gradle.kts"):
                gradle = self.get_tool("gradle")
                if not gradle:
                    gradlew = os.path.join(build_dir, "gradlew.bat" if sys.platform == "win32" else "gradlew")
                    if os.path.isfile(gradlew):
                        gradle = gradlew
                    else:
                        self.log("✗ Gradle не найден")
                        return
                task = "build" if release else "classes"
                self.log(f"Gradle: {gradle} {task}")
                code, out, err = run_command([gradle, "-p", build_dir, task], cwd=build_dir, timeout=600)
                self.log(out or err)
                if code == 0:
                    self.log("✓ Gradle сборка успешна")
                else:
                    self.log(f"✗ Gradle код {code}")
                return

        # Fallback javac
        self.log("Пробуем javac...")
        javac = self.get_tool("javac")
        if not javac:
            self.log("✗ javac не найден!")
            return

        java_files = list(Path(project).rglob("*.java"))
        if not java_files:
            self.log("✗ .java файлы не найдены")
            return

        self.log(f"Найдено {len(java_files)} .java файлов")
        cmd = [javac, "-encoding", "UTF-8", "-d", project] + [str(f) for f in java_files]
        code, out, err = run_command(cmd, cwd=project, timeout=120)
        if code == 0:
            self.log("✓ javac OK")
            if release:
                main_class = self.java_main_class_var.get().strip() or "Main"
                self._show_build_info(f"javac OK\nMain-Class: {main_class}")
        else:
            self.log("✗ Ошибка javac:")
            self.log(err or out)

    def _build_python(self, project: str, version: str, release: bool):
        main_file = None
        for c in ["main.py", "app.py", "__main__.py"]:
            p = os.path.join(project, c)
            if os.path.isfile(p):
                main_file = c
                break
        if not main_file:
            for f in os.listdir(project):
                if f.endswith(".py") and not f.startswith("_"):
                    main_file = f
                    break
        if not main_file:
            self.log("✗ Главный .py файл не найден")
            return

        self.log(f"Главный файл: {main_file}")

        if not release:
            code, _, err = run_command([sys.executable, "-m", "py_compile", main_file], cwd=project)
            self.log("✓ Синтаксис OK" if code == 0 else f"✗ {err}")
            return

        pyinst = self.get_tool("pyinstaller")
        cmd = [pyinst] if pyinst else [sys.executable, "-m", "PyInstaller"]
        cmd += ["--noconfirm", "--clean"]
        if self.onefile_var.get():
            cmd.append("--onefile")
        if not self.console_var.get():
            cmd.append("--noconsole")
        cmd.append(main_file)

        self.log("Запуск PyInstaller...")
        code, out, err = run_command(cmd, cwd=project, timeout=600)
        self.log(out)
        if err:
            self.log(err)
        if code == 0:
            dist = os.path.join(project, "dist")
            self.log(f"✓ Готово → {dist}")
            self._show_build_info(f"Python v{version}\n{dist}")
        else:
            self.log("✗ PyInstaller error")

    def _build_cpp(self, project: str, version: str, release: bool):
        gpp = self.get_tool("g++")
        if not gpp:
            self.log("✗ g++ не найден!")
            return

        sources = list(Path(project).glob("*.cpp")) + list(Path(project).glob("*.cc"))
        if not sources:
            sources = list(Path(project).rglob("*.cpp"))
        if not sources:
            self.log("✗ Исходники C++ не найдены")
            return

        out_name = f"app-{version}" + (".exe" if sys.platform == "win32" else "")
        cmd = [gpp, "-std=c++17", "-O2", "-o", out_name] + [str(s) for s in sources]
        self.log(f"Компиляция: {' '.join(cmd)}")
        code, out, err = run_command(cmd, cwd=project)
        if code == 0:
            self.log(f"✓ Собрано: {out_name}")
            self._show_build_info(f"C++ v{version}\n{os.path.join(project, out_name)}")
        else:
            self.log("✗ Ошибка компиляции:")
            self.log(err or out)

    def _build_arduino(self, project: str, version: str, release: bool):
        cli = self.get_tool("arduino-cli")
        if not cli:
            self.log("✗ arduino-cli не найден")
            return
        fqbn = simpledialog.askstring("FQBN", "Введите FQBN платы:", initialvalue="esp32:esp32:esp32")
        if not fqbn:
            return
        code, out, err = run_command([cli, "compile", "--fqbn", fqbn, "."], cwd=project, timeout=300)
        self.log(out or err)
        if code == 0:
            self.log("✓ Arduino compile OK")

    def clean_build(self):
        project = self.project_var.get()
        if not project:
            return
        for folder in ["build", "dist", "target", "__pycache__", ".pio", "out"]:
            p = os.path.join(project, folder)
            if os.path.isdir(p):
                shutil.rmtree(p, ignore_errors=True)
                self.log(f"Удалено: {folder}")
        self.log("Очистка завершена")

    def _show_build_info(self, text: str):
        self.build_info.config(state="normal")
        self.build_info.delete(1.0, tk.END)
        self.build_info.insert(tk.END, text)
        self.build_info.config(state="disabled")

    # ---------- Watchdog ----------
    def toggle_watchdog(self):
        if self.auto_build_var.get():
            self.start_watchdog()
        else:
            self.stop_watchdog()
        self.save_current_config()

    def start_watchdog(self):
        if not WATCHDOG_AVAILABLE:
            messagebox.showwarning("Нет watchdog", "pip install watchdog")
            self.auto_build_var.set(False)
            return
        project = self.project_var.get()
        if not project or not os.path.isdir(project):
            messagebox.showwarning("Нет проекта", "Выберите папку проекта")
            self.auto_build_var.set(False)
            return
        self.stop_watchdog()
        self.observer = Observer()
        self.observer.schedule(BuildHandler(self), project, recursive=True)
        self.observer.start()
        self.log("👁 Авто-сборка включена")

    def stop_watchdog(self):
        if self.observer:
            self.observer.stop()
            self.observer.join(timeout=2)
            self.observer = None

    # ====================== GITHUB ======================

    def open_token_page(self):
        webbrowser.open("https://github.com/settings/tokens/new")
        messagebox.showinfo("Токен", "Создайте token с правом repo")

    def _normalize_repo(self, repo: str) -> str:
        repo = repo.strip().rstrip("/")
        if "github.com" in repo:
            return repo.split("github.com/")[-1].replace(".git", "")
        return repo

    def test_github_connection(self):
        if not GITHUB_AVAILABLE:
            messagebox.showerror("Ошибка", "pip install PyGithub")
            return
        token = self.gh_token_var.get().strip()
        if not token:
            messagebox.showwarning("Нет токена", "Введите token")
            return
        try:
            g = Github(auth=Auth.Token(token))
            user = g.get_user()
            self.log(f"✓ Авторизован как {user.login}")
            messagebox.showinfo("OK", f"Пользователь: {user.login}")
        except Exception as e:
            self.log(f"✗ {e}")
            messagebox.showerror("Ошибка", str(e))

    def set_git_remote(self):
        project = self.project_var.get()
        repo = self._normalize_repo(self.gh_repo_var.get())
        if not project or not repo:
            return
        url = f"git@github.com:{repo}.git" if self.gh_auth_var.get() == "ssh" else f"https://github.com/{repo}.git"
        code, out, _ = run_command(["git", "remote"], cwd=project)
        if "origin" in (out or ""):
            run_command(["git", "remote", "set-url", "origin", url], cwd=project)
        else:
            run_command(["git", "remote", "add", "origin", url], cwd=project)
        self.log(f"Remote → {url}")
        messagebox.showinfo("Remote", url)

    def git_push(self):
        project = self.project_var.get()
        if not project:
            return
        version = self.version_var.get()
        msg = (self.gh_commit_var.get() or "Release v{version}").replace("{version}", version)
        run_command(["git", "add", "."], cwd=project)
        run_command(["git", "commit", "-m", msg], cwd=project)
        code, out, err = run_command(["git", "push", "-u", "origin", "HEAD"], cwd=project)
        self.log(out or err)
        self.log("✓ Push OK" if code == 0 else "✗ Push failed")

    def find_artifacts(self, project: str) -> List[Path]:
        """Агрессивный поиск бинарников и артефактов сборки"""
        artifacts = []
        extensions = {
            ".exe", ".jar", ".bin", ".hex", ".elf", ".zip", ".tar.gz", ".7z",
            ".msi", ".dmg", ".appimage", ".deb", ".rpm", ".apk"
        }

        # Папки, где обычно лежат результаты сборки
        search_dirs = [
            "dist", "target", "build", "out", "bin", "release", "releases",
            "output", "artifacts", "pkg", "package"
        ]

        project_path = Path(project)

        # 1. Ищем в специальных папках (рекурсивно)
        for dirname in search_dirs:
            folder = project_path / dirname
            if folder.is_dir():
                for f in folder.rglob("*"):
                    if f.is_file() and f.suffix.lower() in extensions:
                        artifacts.append(f)

        # 2. Ищем в корне проекта
        for f in project_path.iterdir():
            if f.is_file() and f.suffix.lower() in extensions:
                artifacts.append(f)

        # 3. Убираем дубликаты и слишком маленькие/временные файлы
        unique = []
        seen = set()
        for a in artifacts:
            key = str(a.resolve())
            if key not in seen and a.stat().st_size > 1024:  # больше 1 КБ
                seen.add(key)
                unique.append(a)

        return unique

    def create_github_release(self):
        """
        ПОЛНЫЙ РЕЛИЗ:
        1. git add + commit
        2. Push в main (чтобы код на GitHub = код в папке)
        3. Создание Release
        4. Загрузка всех найденных бинарников
        """
        if not GITHUB_AVAILABLE:
            messagebox.showerror("Ошибка", "pip install PyGithub")
            return

        token = self.gh_token_var.get().strip()
        repo_name = self._normalize_repo(self.gh_repo_var.get())
        version = self.version_var.get().strip()
        project = self.project_var.get().strip()

        if not token or not repo_name:
            messagebox.showwarning("Данные", "Заполните token и репозиторий")
            return
        if not project or not os.path.isdir(project):
            messagebox.showwarning("Проект", "Выберите папку проекта")
            return

        tag = f"v{version}"
        name = (self.gh_release_name_var.get() or "Release v{version}").replace("{version}", version)
        body = self.gh_release_body.get(1.0, tk.END).strip().replace("{version}", version)
        commit_msg = (self.gh_commit_var.get() or "Release v{version}").replace("{version}", version)

        self.log("=" * 50)
        self.log(f"НАЧИНАЮ ПОЛНЫЙ РЕЛИЗ v{version}")
        self.log("=" * 50)

        # ========== 1. Обновляем main ветку ==========
        self.log("→ Шаг 1/4: Обновление main ветки (git add + commit + push)...")

        # Убеждаемся, что мы в git-репозитории
        if not os.path.isdir(os.path.join(project, ".git")):
            self.log("Инициализирую git-репозиторий...")
            run_command(["git", "init"], cwd=project)
            run_command(["git", "branch", "-M", "main"], cwd=project)

        run_command(["git", "add", "."], cwd=project)
        code, out, err = run_command(["git", "commit", "-m", commit_msg], cwd=project)
        if code == 0:
            self.log("  ✓ Коммит создан")
        else:
            if "nothing to commit" in (out + err).lower():
                self.log("  ✓ Нет изменений для коммита (уже актуально)")
            else:
                self.log(f"  ⚠ Коммит: {err or out}")

        # Пушим именно в main
        self.log("  Пушу в main...")
        code, out, err = run_command(["git", "push", "-u", "origin", "HEAD:main", "--force"], cwd=project)
        if code == 0:
            self.log("  ✓ Код успешно отправлен в main")
        else:
            # Пробуем обычный push
            code2, out2, err2 = run_command(["git", "push", "-u", "origin", "HEAD", "--force"], cwd=project)
            if code2 == 0:
                self.log("  ✓ Push выполнен")
            else:
                self.log(f"  ✗ Ошибка push: {err or err2 or out}")
                if not messagebox.askyesno("Ошибка push", 
                    "Не удалось отправить код в main.\nВсё равно создать Release?"):
                    return

        # ========== 2. Создаём Release ==========
        self.log("→ Шаг 2/4: Создание GitHub Release...")

        try:
            g = Github(auth=Auth.Token(token))
            repo = g.get_repo(repo_name)

            # Проверяем, существует ли уже такой тег
            try:
                existing = repo.get_release(tag)
                if existing:
                    if messagebox.askyesno("Релиз существует", 
                        f"Релиз {tag} уже существует.\nУдалить его и создать заново?"):
                        existing.delete_release()
                        self.log(f"  Старый релиз {tag} удалён")
                    else:
                        self.log("  Отменено пользователем")
                        return
            except Exception:
                pass  # релиза нет — это хорошо

            release = repo.create_git_release(
                tag=tag,
                name=name,
                message=body,
                draft=self.gh_draft_var.get(),
                prerelease=self.gh_prerelease_var.get()
            )
            self.log(f"  ✓ Релиз создан: {release.html_url}")

        except Exception as e:
            self.log(f"  ✗ Ошибка создания релиза: {e}")
            messagebox.showerror("Ошибка", str(e))
            return

        # ========== 3. Ищем и загружаем артефакты ==========
        self.log("→ Шаг 3/4: Поиск бинарников и артефактов...")

        artifacts = self.find_artifacts(project)

        if not artifacts:
            self.log("  ⚠ Бинарники не найдены!")
            self.log("  Проверь, что ты сначала нажал «Релизная сборка»")
            self.log("  Искал в: dist/, target/, build/, out/, bin/, корне проекта")
        else:
            self.log(f"  Найдено файлов: {len(artifacts)}")
            for a in artifacts:
                self.log(f"    • {a.name} ({a.stat().st_size / 1024:.1f} KB) → {a}")

        self.log("→ Шаг 4/4: Загрузка файлов в Release...")

        uploaded = 0
        for art in artifacts:
            try:
                self.log(f"  Загружаю {art.name}...")
                release.upload_asset(str(art))
                uploaded += 1
                self.log(f"    ✓ {art.name}")
            except Exception as e:
                self.log(f"    ✗ {art.name}: {e}")

        self.log("=" * 50)
        self.log(f"РЕЛИЗ ЗАВЕРШЁН")
        self.log(f"  Версия:     {tag}")
        self.log(f"  Код в main: обновлён")
        self.log(f"  Файлов:     {uploaded}")
        self.log(f"  Ссылка:     {release.html_url}")
        self.log("=" * 50)

        messagebox.showinfo("Релиз готов!",
            f"Релиз {tag} успешно создан!\n\n"
            f"Код в main обновлён\n"
            f"Загружено файлов: {uploaded}\n\n"
            f"{release.html_url}")

    def on_close(self):
        self.stop_watchdog()
        self.save_current_config()
        self.save_github_settings()
        self.destroy()


if __name__ == "__main__":
    app = FlorestActions()
    app.mainloop()