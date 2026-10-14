# IntelliSort - Autonomous File Organizer

## Project Overview

IntelliSort organizes messy folders by sorting files into category folders. It uses three methods in order: learned keyword rules, extension-based heuristics, and Ollama LLM for unclear files.

I built this because manual organizing takes too long. Most tools use only file extensions or need cloud APIs. This one learns from you, runs local, and shows a preview before moving anything.

## Key Features

**Hybrid Classification**

Checks memory first (keyword rules from past sessions), then extension heuristics for known types (.jpg, .py, .zip, etc.), then falls back to Ollama LLM only for ambiguous files like PDFs or text docs with unclear names. This keeps most files fast without AI calls.

**Move Plan Preview**

Shows full list of planned moves before doing anything. You can review every file and its target category. Nothing moves until you confirm.

**Interactive Corrections**

Pick specific files to reassign to different categories. The tool asks which keyword to remember for that file, so it gets the same type right next time.

**Duplicate Handling**

If a file with the same name exists in the target folder, you choose: delete the old one, keep both (new file gets renamed), or skip. No silent overwrites.

**Recursive Scanning**

Can scan subfolders or just top-level files. Downloads folder triggers safe mode by default (top-level only) to avoid messing with app data in subfolders.

**Persistent Memory**

Keyword rules save to memory.json after each run. Auto-learns from successful LLM classifications and from your manual corrections. Gets faster over time as more keywords get saved.

## Tech Stack

- Python 3 (tested on 3.10+)
- Ollama (local LLM runtime, installed separately)
- Standard library only (shutil, json, os, pathlib, subprocess)

No external pip packages needed.

## How It Works

```
User selects folder
        |
        v
Check for structured folders (.git, __pycache__) -> skip these
        |
        v
Collect files (recursive or top-level based on user choice)
        |
        v
For each file:
  1. Check memory.json keywords -> match? use saved category
  2. Check file extension -> known type? use heuristic rule
  3. Call Ollama LLM -> parse JSON response for category
        |
        v
Build move plan and show preview table
        |
        v
User can correct files interactively (optional)
        |
        v
Confirm plan -> execute moves (or dry-run)
        |
        v
Auto-learn: save first token from LLM-classified filenames to memory
        |
        v
Clean up empty folders (skip protected names)
        |
        v
Save memory.json
```

The hybrid approach means common files sort instantly. Only unclear docs need the LLM, which is slower but smarter.

## Setup Instructions

### 1. Install Python

Download Python 3.10 or higher: https://www.python.org/downloads/

### 2. Install Ollama

Download Ollama: https://ollama.ai/

After installing, pull a model:

```bash
ollama pull llama2
```

You can use other models:

```bash
ollama pull mistral
ollama pull codellama
```

### 3. Clone the Repo

```bash
git clone https://github.com/Ilakiya-01/Autonomous-file-organizer.git
cd Autonomous-file-organizer
```

### 4. Run It

```bash
python file_agent/main.py
```

The tool will ask:

- Which folder to organize (enter full path)
- Downloads safe mode (default yes if folder is "Downloads")
- Scan subfolders recursively (default no)
- Dry-run mode to preview without moving (default no)
- Delete empty folders after (default yes)

Then it shows the plan. You can correct files or proceed.

### Environment Variables

These are optional:

```bash
OLLAMA_MODEL=llama2        # Model name (default: llama2)
OLLAMA_CMD=ollama          # Path to ollama.exe if not in PATH
OLLAMA_TIMEOUT=120         # Timeout in seconds for LLM call (default: 120)
```

Set them before running if you want to change defaults.

## Demo

See IntelliSort in action:
[Presentation and Screenshots](https://drive.google.com/drive/folders/1alywMwpio1FtJdgSIIlm1W4LC6MHtbI0?usp=drive_link)

## Categories

Common categories:

- Documents, Images, Videos, Audio
- Code, Data, Database
- Archives, Installers
- Career, Finance, Projects, Study
- Meetings and presentations, Achievements
- Uncategorized (for weird files)

New categories get created when the LLM suggests them or when you correct a file to a new category name.

## Limitations

**Important safety notes:**

- No undo feature. Once files move, they stay moved unless you manually move them back. Always use dry-run first.
- Duplicate handling deletes the old file if you choose "Delete existing and replace". There is no recycle bin or backup.
- If two source files have the same name and go to the same category, the second one will trigger duplicate handling. This is interactive but can be confusing if you miss it.
- Empty folder cleanup removes metadata files (desktop.ini, thumbs.db, .DS_Store) without asking. These are standard system files but some users may want to keep them.

**Technical limitations:**

- Requires Ollama installed locally (~4GB for a model). Without Ollama, files that don't match memory or extension rules get marked "Uncategorized".
- First run on a messy folder is slow because many files hit the LLM classifier. Subsequent runs are faster as memory builds up.
- Memory.json grows over time. Each successful LLM classification adds a keyword. After hundreds of files, keyword matching could slow down.
- No test suite. Code has not been verified with automated tests.
- Error handling is basic. If a file move fails (locked file, permission error), it logs the error but continues with other files. No retry logic.
- No logging to file. You can see errors in the console during the run, but there's no persistent log for debugging later.
- Windows paths work fine. Linux/Mac support is untested (uses pathlib which should be cross-platform, but folder names and hidden file detection are Windows-focused).
- No support for network drives, symlinks, or special file types.

**Known gaps:**

- No requirements.txt (stdlib only, so not critical but good practice)
- No configuration file for custom categories or rules
- Memory learning only saves the first token from the filename. Files like "final_report_v2.pdf" would save "final" as the keyword, which might not be specific enough.

## Future Improvements

**High priority:**

- Add unit tests for classifier and organizer logic
- Add undo/rollback support (track moves in a log file, allow reverse operation)
- Safer duplicate handling (move old file to temp folder instead of deleting)
- Add file logging for debugging failed runs
- Memory pruning to remove unused or conflicting rules

**Medium priority:**

- Configurable category templates (let users define their own folder structure)
- Cross-platform testing and fixes for Linux/Mac
- Support for reading file content (first few lines of text files) to improve classification
- Parallel file processing for large folders (1000+ files)

**Nice to have:**

- Web UI for easier interaction
- Google Drive / OneDrive integration
- Scheduled auto-organize for specific folders
- Confidence threshold setting (skip LLM if confidence is below X%)
- GUI version with drag-and-drop interface
