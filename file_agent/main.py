from pathlib import Path
from typing import List, Set

from organizer import FileOrganizer
from llm_classifier import LLMClassifier
from utils import (
    ask_yes_no,
    collect_files,
    contains_structured_folders,
    load_memory,
    save_memory,
    print_header,
    print_success,
    print_warning,
    print_error,
    print_info,
    tokenize_filename,
)


def choose_directory() -> Path:
    while True:
        user_input = input("Enter directory path to organize: ").strip().strip('"')
        directory = Path(user_input)
        if directory.exists() and directory.is_dir():
            return directory
        print("Invalid directory. Please try again.\n")


def print_scan_summary(files: List[Path], skipped_notes: List[str]) -> None:
    print(f"\nFound {len(files)} files to process.")
    if skipped_notes:
        print("Skipped (hidden/system):")
        for note in skipped_notes[:5]:
            print(f"  - {note.split('/')[-1]}")
        if len(skipped_notes) > 5:
            print(f"  ... and {len(skipped_notes) - 5} more")


def run_agent() -> None:
    print_header("Autonomous File Organizer Agent (LLM-Based)")
    base_directory = choose_directory()

    memory_path = Path(__file__).parent / "memory.json"
    memory = load_memory(memory_path)
    organizer = FileOrganizer(base_directory)

    print_info("\nInitializing Ollama (local) classifier...")
    try:
        llm_classifier = LLMClassifier(api_provider="ollama")
        print_success("✓ LLM classifier ready.")
    except Exception as error:
        print_error(f"LLM initialization failed: {error}")
        return

    structured = contains_structured_folders(base_directory)
    if structured:
        print_warning("\nStructured folders detected in selected directory:")
        for folder_name in structured:
            print(f"  - {folder_name}")
        print("  These will be skipped for safety.")

    is_downloads_folder = base_directory.name.lower() == "downloads"
    downloads_safe_mode = ask_yes_no(
        "Enable Downloads Safe Mode (top-level files only, keep subfolders untouched)?",
        default=is_downloads_folder,
    )

    recursive = ask_yes_no("Scan subfolders recursively?", default=False)
    if downloads_safe_mode and recursive:
        print("Downloads Safe Mode is ON, so recursive scan is disabled automatically.")
        recursive = False

    dry_run = ask_yes_no("Enable dry-run mode (preview without moving)?", default=False)
    cleanup_empty_folders = ask_yes_no("Delete empty folders after moving files?", default=True)

    ignored_directories: Set[str] = {
        ".git",
        ".hg",
        ".svn",
        "__pycache__",
        ".idea",
        ".vscode",
    }

    files, skipped_notes = collect_files(base_directory, recursive=recursive, ignored_directories=ignored_directories)
    print_scan_summary(files, skipped_notes)

    if not files:
        print("No files to organize. Exiting.")
        return

    classifications = []
    for file_path in files:
        result = llm_classifier.classify(file_path)
        classifications.append(result)

    plan = organizer.build_plan(classifications)
    organizer.show_preview(plan)

    if ask_yes_no("Do you want to make corrections to the plan?", default=False):
        plan = organizer.interactive_correction(
            plan=plan,
            base_directory=base_directory,
            memory=memory,
        )
        organizer.show_preview(plan)

    if not ask_yes_no("Proceed with this plan?", default=False):
        print_warning("Operation cancelled. No files moved.")
        save_memory(memory_path, memory)
        return

    if dry_run:
        print_info("\nDry-run is ON. Files will NOT be moved in this execution.")

    outcomes = organizer.execute_plan(plan, dry_run=dry_run)

    # Auto-learning: save successful LLM classifications to memory
    if not dry_run:
        learned_count = 0
        for idx, outcome in enumerate(outcomes):
            if outcome.status == "moved" and idx < len(plan):
                plan_item = plan[idx]
                # Check if this was an LLM classification (not heuristic or memory)
                if "LLM (ollama)" in plan_item.reason:
                    tokens = tokenize_filename(plan_item.source.name)
                    if tokens:
                        # Save the first meaningful token
                        keyword = tokens[0]
                        if keyword and len(keyword) > 2:  # Skip very short tokens
                            memory.setdefault("keyword_rules", {})[keyword] = plan_item.category
                            learned_count += 1
        if learned_count > 0:
            print(f"\n✓ Auto-learned {learned_count} new keyword(s) for faster future classification.")

    removed_directories = []
    if cleanup_empty_folders:
        protected_names = set(ignored_directories)
        protected_names.update(result.category for result in classifications)
        removed_directories = organizer.cleanup_empty_directories(
            outcomes,
            protected_names=protected_names,
            dry_run=dry_run,
        )

    moved_count = sum(1 for item in outcomes if item.status == "moved")
    dry_run_count = sum(1 for item in outcomes if item.status == "dry-run")
    skipped_count = sum(1 for item in outcomes if item.status == "skipped")
    error_count = sum(1 for item in outcomes if item.status == "error")

    print_header("Execution Report")
    print_success(f"✓ Moved: {moved_count}")
    if dry_run_count:
        print_info(f"○ Dry-run: {dry_run_count}")
    if skipped_count:
        print_warning(f"⊘ Skipped: {skipped_count}")
    if error_count:
        print_error(f"✗ Errors: {error_count}")
    print_info(f"✓ Empty folders removed: {len(removed_directories)}")

    if removed_directories:
        print("\nRemoved empty folders:")
        for directory in removed_directories:
            print(f"  - {directory}")

    if error_count:
        print_error("\nError details:")
        for item in outcomes:
            if item.status == "error":
                print(f"  - {item.source.name}: {item.message}")

    save_memory(memory_path, memory)
    print_success("\n✓ Memory saved. Session complete!")


if __name__ == "__main__":
    run_agent()
