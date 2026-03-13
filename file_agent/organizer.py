import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Set

from classifier import ClassificationResult
from utils import ask_choice, tokenize_filename


@dataclass
class MovePlanItem:
    source: Path
    category: str
    target: Path
    reason: str


@dataclass
class MoveOutcome:
    source: Path
    target: Optional[Path]
    status: str
    message: str


class FileOrganizer:
    def __init__(self, base_directory: Path):
        self.base_directory = base_directory

    def build_plan(self, classifications: List[ClassificationResult]) -> List[MovePlanItem]:
        plan = []
        for item in classifications:
            target_directory = self.base_directory / item.category
            target_path = target_directory / item.file_path.name
            plan.append(
                MovePlanItem(
                    source=item.file_path,
                    category=item.category,
                    target=target_path,
                    reason=item.reason,
                )
            )
        return plan

    def show_preview(self, plan: List[MovePlanItem]) -> None:
        print("\n" + "=" * 80)
        print("  PREVIEW - Planned File Movements")
        print("=" * 80)
        if not plan:
            print("  No files to move.")
            print("=" * 80 + "\n")
            return
        for index, item in enumerate(plan, start=1):
            print(
                f"  {index:2d}. {item.source.name[:40]:40s} → {item.category}/{item.target.name[:25]:25s}"
            )
            print(f"      Reason: {item.reason}")
        print("=" * 80 + "\n")

    def execute_plan(self, plan: List[MovePlanItem], dry_run: bool = False) -> List[MoveOutcome]:
        outcomes: List[MoveOutcome] = []

        for item in plan:
            try:
                if dry_run:
                    outcomes.append(
                        MoveOutcome(
                            source=item.source,
                            target=item.target,
                            status="dry-run",
                            message="No file moved (dry-run mode).",
                        )
                    )
                    continue

                item.target.parent.mkdir(parents=True, exist_ok=True)

                final_target = self._resolve_duplicate_target(item.source, item.target)
                if final_target is None:
                    outcomes.append(
                        MoveOutcome(
                            source=item.source,
                            target=None,
                            status="skipped",
                            message="Skipped by user due to duplicate target.",
                        )
                    )
                    continue

                shutil.move(str(item.source), str(final_target))
                outcomes.append(
                    MoveOutcome(
                        source=item.source,
                        target=final_target,
                        status="moved",
                        message="Moved successfully.",
                    )
                )
            except Exception as error:
                outcomes.append(
                    MoveOutcome(
                        source=item.source,
                        target=item.target,
                        status="error",
                        message=f"Move failed: {error}",
                    )
                )

        return outcomes

    def cleanup_empty_directories(
        self,
        outcomes: List[MoveOutcome],
        protected_names: Set[str],
        dry_run: bool = False,
    ) -> List[Path]:
        removed_directories: List[Path] = []
        removed_set: Set[Path] = set()
        candidate_directories = {
            item.source.parent
            for item in outcomes
            if item.status == "moved" and item.source.parent != self.base_directory
        }
        candidate_directories.update(
            path for path in self.base_directory.rglob("*") if path.is_dir() and path != self.base_directory
        )

        for directory in sorted(candidate_directories, key=lambda path: len(path.parts), reverse=True):
            current = directory
            while True:
                if self._is_protected_directory(current, protected_names):
                    break
                if current in removed_set:
                    current = current.parent
                    continue
                if not current.exists() or not current.is_dir():
                    break
                try:
                    self._remove_ignorable_metadata_files(current, dry_run=dry_run)
                    if any(current.iterdir()):
                        break
                    if not dry_run:
                        current.rmdir()
                    removed_directories.append(current)
                    removed_set.add(current)
                    if current.parent == self.base_directory:
                        break
                    current = current.parent
                except OSError:
                    break

        return removed_directories

    def _resolve_duplicate_target(self, source: Path, target: Path) -> Optional[Path]:
        if not target.exists():
            return target

        choice = ask_choice(
            (
                f"Duplicate detected: '{target.name}' already exists in '{target.parent.name}'. "
                "Choose what to do:"
            ),
            [
                "Delete existing and replace",
                "Keep both (rename new file)",
                "Skip this file",
            ],
        )

        if choice == "Delete existing and replace":
            try:
                target.unlink()
                return target
            except Exception as error:
                print(f"Could not delete existing file '{target}': {error}")
                return None

        if choice == "Keep both (rename new file)":
            return self._next_available_name(source, target)

        return None

    def _next_available_name(self, source: Path, target: Path) -> Path:
        stem = target.stem
        suffix = target.suffix
        parent = target.parent
        counter = 1
        while True:
            candidate = parent / f"{stem}({counter}){suffix}"
            if not candidate.exists():
                return candidate
            counter += 1

    def _is_protected_directory(self, directory: Path, protected_names: Set[str]) -> bool:
        if directory == self.base_directory:
            return True
        return directory.name in protected_names

    def interactive_correction(
        self,
        plan: List[MovePlanItem],
        base_directory: Path,
        memory: Dict,
    ) -> List[MovePlanItem]:
        print("\nEnter file numbers to correct (comma-separated, e.g., 1,5,10), or 'done' to finish:")
        while True:
            user_input = input("> ").strip().lower()
            if user_input in {"done", "d", ""}:
                break

            try:
                indices = [int(x.strip()) - 1 for x in user_input.split(",")]
                for index in indices:
                    if 0 <= index < len(plan):
                        item = plan[index]
                        print(f"\nCorrecting: {item.source.name}")
                        print(f"  Current category: {item.category}")
                        new_category = input("  Enter new category: ").strip()
                        if not new_category:
                            print("  Skipped (no category entered).")
                            continue

                        tokens = tokenize_filename(item.source.name)
                        if tokens:
                            options = tokens + ["Skip learning", "Enter custom keyword"]
                            selected_keyword = ask_choice(
                                f"  Choose a keyword to remember for '{item.source.name}':",
                                options,
                            )
                            if selected_keyword == "Enter custom keyword":
                                custom_keyword = input("  Enter your keyword: ").strip().lower()
                                if custom_keyword:
                                    memory.setdefault("keyword_rules", {})[custom_keyword] = new_category
                                    print(f"  ✓ Learned: '{custom_keyword}' → {new_category}")
                            elif selected_keyword != "Skip learning":
                                # Update memory directly instead of calling classifier method
                                memory.setdefault("keyword_rules", {})[selected_keyword.lower()] = new_category
                                print(f"  ✓ Learned: '{selected_keyword}' → {new_category}")

                        new_target = base_directory / new_category / item.source.name
                        plan[index] = MovePlanItem(
                            source=item.source,
                            category=new_category,
                            target=new_target,
                            reason=f"user correction: {item.reason}",
                        )
                        print(f"  ✓ Updated to: {new_category}")
                    else:
                        print(f"  Invalid index: {index + 1}")
            except ValueError:
                print("  Invalid input. Use numbers separated by commas.")

            print("\nEnter more file numbers to correct, or 'done' to finish:")

        return plan

    def _remove_ignorable_metadata_files(self, directory: Path, dry_run: bool) -> None:
        ignorable_files = {"desktop.ini", "thumbs.db", ".ds_store"}
        for child in directory.iterdir():
            if not child.is_file():
                continue
            if child.name.lower() not in ignorable_files:
                continue
            try:
                if not dry_run:
                    child.unlink()
            except OSError:
                continue
