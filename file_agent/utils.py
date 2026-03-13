import json
import os
import re
from pathlib import Path
from typing import Dict, List, Set, Tuple


DEFAULT_MEMORY = {"keyword_rules": {}}


def load_memory(memory_path: Path) -> Dict:
    if not memory_path.exists():
        save_memory(memory_path, DEFAULT_MEMORY)
        return DEFAULT_MEMORY.copy()

    try:
        with memory_path.open("r", encoding="utf-8") as file:
            data = json.load(file)
            if "keyword_rules" not in data or not isinstance(data["keyword_rules"], dict):
                data["keyword_rules"] = {}
            return data
    except (json.JSONDecodeError, OSError):
        backup_path = memory_path.with_suffix(".broken.json")
        try:
            memory_path.replace(backup_path)
        except OSError:
            pass
        save_memory(memory_path, DEFAULT_MEMORY)
        return DEFAULT_MEMORY.copy()


def save_memory(memory_path: Path, memory: Dict) -> None:
    memory_path.parent.mkdir(parents=True, exist_ok=True)
    with memory_path.open("w", encoding="utf-8") as file:
        json.dump(memory, file, indent=2)


def normalize_text(text: str) -> str:
    return text.lower().strip()


def tokenize_filename(filename: str) -> List[str]:
    stem = Path(filename).stem
    stem_lower = normalize_text(stem)
    tokens = re.findall(r"[a-z0-9]+", stem_lower)
    return tokens


def contains_structured_folders(directory: Path) -> List[str]:
    structured_markers = {".git", ".hg", ".svn", "__pycache__"}
    found = []
    for child in directory.iterdir():
        if child.is_dir() and child.name in structured_markers:
            found.append(child.name)
    return sorted(found)


def is_hidden_or_system(path: Path) -> bool:
    name = path.name
    if name.startswith("."):
        return True
    hidden_names = {
        "System Volume Information",
        "$RECYCLE.BIN",
        "AppData",
        "desktop.ini",
        "thumbs.db",
        "Thumbs.db",
        ".DS_Store",
    }
    return name in hidden_names


def collect_files(
    base_directory: Path,
    recursive: bool,
    ignored_directories: Set[str],
) -> Tuple[List[Path], List[str]]:
    files: List[Path] = []
    skipped_notes: List[str] = []

    if recursive:
        for root, directories, filenames in os.walk(base_directory):
            root_path = Path(root)
            filtered_directories = []
            for directory_name in directories:
                directory_path = root_path / directory_name
                if directory_name in ignored_directories or is_hidden_or_system(directory_path):
                    skipped_notes.append(f"Skipped directory: {directory_path}")
                    continue
                filtered_directories.append(directory_name)
            directories[:] = filtered_directories

            for filename in filenames:
                file_path = root_path / filename
                if is_hidden_or_system(file_path):
                    skipped_notes.append(f"Skipped hidden/system file: {file_path}")
                    continue
                files.append(file_path)
    else:
        for item in base_directory.iterdir():
            if item.is_dir():
                continue
            if is_hidden_or_system(item):
                skipped_notes.append(f"Skipped hidden/system file: {item}")
                continue
            files.append(item)

    return files, skipped_notes


def ask_choice(question: str, choices: List[str]) -> str:
    while True:
        print(question)
        for index, choice in enumerate(choices, start=1):
            print(f"  {index}. {choice}")
        user_input = input("Choose an option number: ").strip()
        normalized_input = user_input.lower()
        if user_input.isdigit():
            selected_index = int(user_input)
            if 1 <= selected_index <= len(choices):
                return choices[selected_index - 1]
        for choice in choices:
            if normalized_input == choice.lower():
                return choice
        print("Invalid selection. Please try again.\n")


def ask_yes_no(question: str, default: bool = False) -> bool:
    prompt = "[Y/n]" if default else "[y/N]"
    while True:
        user_input = input(f"{question} {prompt}: ").strip().lower()
        if not user_input:
            return default
        if user_input in {"y", "yes"}:
            return True
        if user_input in {"n", "no"}:
            return False
        print("Please answer with y or n.")


# UI Enhancement Functions (Simple, cross-platform)
def print_header(text: str) -> None:
    print(f"\n{'=' * 80}")
    print(f"  {text}")
    print(f"{'=' * 80}\n")


def print_success(text: str) -> None:
    print(f"✓ {text}")


def print_error(text: str) -> None:
    print(f"✗ {text}")


def print_warning(text: str) -> None:
    print(f"⚠ {text}")


def print_info(text: str) -> None:
    print(f"ℹ {text}")