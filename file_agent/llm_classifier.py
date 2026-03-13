"""Minimal Ollama-based file classifier with heuristics and auto-learning."""

import json
import os
import subprocess
from pathlib import Path

from classifier import ClassificationResult


class LLMClassifier:
    """Classifier using local Ollama runtime."""

    def __init__(self, api_provider: str = "ollama"):
        if api_provider.lower() != "ollama":
            raise ValueError("This build only supports the local Ollama provider")
        self.api_provider = "ollama"

    def classify(self, file_path: Path) -> ClassificationResult:
        filename = file_path.name
        extension = file_path.suffix.lower()
        lower_name = filename.lower()

        # Check memory keywords FIRST for files that might have specific context
        try:
            memory_path = Path(__file__).parent / "memory.json"
            if memory_path.exists():
                with memory_path.open("r", encoding="utf-8") as f:
                    memory = json.load(f)
                    rules = memory.get("keyword_rules", {}) if isinstance(memory, dict) else {}
                    for keyword, cat in rules.items():
                        if keyword and keyword.lower() in lower_name:
                            return ClassificationResult(
                                file_path=file_path,
                                category=cat,
                                reason=f"memory rule: {keyword}",
                            )
        except Exception:
            pass

        # Extension heuristic for specific file types (not ambiguous documents)
        specific_extension_map = {
            ".jpg": "Images",
            ".jpeg": "Images",
            ".png": "Images",
            ".mp3": "Audio",
            ".wav": "Audio",
            ".mp4": "Videos",
            ".mov": "Videos",
            ".zip": "Archives",
            ".exe": "Installers",
            ".py": "Code",
            ".java": "Code",
            ".html": "Code",
            ".css": "Code",
            ".js": "Code",
            ".ts": "Code",
            ".jsx": "Code",
            ".tsx": "Code",
            ".cpp": "Code",
            ".c": "Code",
            ".h": "Code",
            ".cs": "Code",
            ".php": "Code",
            ".rb": "Code",
            ".go": "Code",
            ".rs": "Code",
            ".swift": "Code",
            ".kt": "Code",
            ".sql": "Database",
            ".json": "Data",
            ".csv": "Data",
            ".xlsx": "Data",
            ".xml": "Data",
            ".pptx": "Meetings and presentations",
            ".tmp": "Uncategorized",
        }

        # handle multi-suffix like .tar.gz
        if lower_name.endswith(".tar.gz"):
            return ClassificationResult(
                file_path=file_path,
                category="Archives",
                reason="heuristic by extension: .tar.gz",
            )

        if extension in specific_extension_map:
            return ClassificationResult(
                file_path=file_path,
                category=specific_extension_map[extension],
                reason=f"heuristic by extension: {extension}",
            )

        # Generic document extensions - use as fallback only
        generic_doc_extensions = {".txt", ".pdf", ".docx", ".doc"}
        if extension in generic_doc_extensions:
            return ClassificationResult(
                file_path=file_path,
                category="Documents",
                reason=f"heuristic by extension: {extension}",
            )

        # No heuristic matched - call Ollama LLM for intelligent classification
        prompt = self._build_prompt(filename, Path(filename).stem, extension)

        model_name = os.environ.get("OLLAMA_MODEL", "llama2")
        ollama_cmd = os.environ.get("OLLAMA_CMD", "ollama")
        timeout = int(os.environ.get("OLLAMA_TIMEOUT", "120"))

        try:
            proc = subprocess.run(
                [ollama_cmd, "run", model_name],
                input=prompt,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
            )
            if proc.returncode != 0:
                raise RuntimeError(proc.stderr.strip() or "ollama error")
            llm_response = proc.stdout.strip()
            return self._parse_llm_response(llm_response, file_path)
        except FileNotFoundError:
            return ClassificationResult(
                file_path=file_path,
                category="Uncategorized",
                reason="ollama CLI not found. Install Ollama or set OLLAMA_CMD to the executable path",
            )
        except Exception as e:
            return ClassificationResult(
                file_path=file_path,
                category="Uncategorized",
                reason=f"LLM error: {e}",
            )

    def _build_prompt(self, filename: str, stem: str, extension: str) -> str:
        return f"""You are a helpful file organization assistant. Classify this file into ONE category.

File: {filename}
Name: {stem}
Extension: {extension}

PRIORITY: Use common categories first: Documents, Images, Videos, Audio, Code, Data, Database, Archives, Installers, Software, Career, Finance, Projects, Study, Meetings and presentations, Achievements

If the file clearly belongs to a different category (like Recipes, Health & Fitness, Games), you may suggest a NEW category name.

If the filename is weird, unclear, or doesn't fit anywhere, use "Uncategorized" (NOT "Unknown").

Respond ONLY in JSON format (no markdown, no extra text):
{{
  "category": "<category name>",
  "reasoning": "<brief reason (1 sentence)>",
  "confidence": "<high|medium|low>"
}}

Examples:
{{"category": "Documents", "reasoning": "Professional PDF document", "confidence": "high"}}
{{"category": "Recipes", "reasoning": "Recipe file with cooking instructions", "confidence": "high"}}
{{"category": "Uncategorized", "reasoning": "Unclear file type with random name", "confidence": "low"}}"""

    def _parse_llm_response(self, llm_response: str, file_path: Path) -> ClassificationResult:
        try:
            # Strip markdown code blocks if present
            response = llm_response.strip()
            if "```json" in response.lower():
                response = response.split("```json", 1)[1].split("```", 1)[0]
            elif "```" in response:
                response = response.split("```", 1)[1].split("```", 1)[0]
            
            # Extract JSON object
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            if json_start == -1 or json_end == 0:
                raise ValueError("No JSON object found")
            
            json_str = response[json_start:json_end]
            data = json.loads(json_str)
            
            category = data.get("category", "Uncategorized").strip()
            reasoning = data.get("reasoning", "LLM classification")
            confidence = data.get("confidence", "medium").lower()
            
            # Normalize common variations
            if not category or category.lower() == "unknown":
                category = "Uncategorized"
            
            reason = f"LLM (ollama): {reasoning} [{confidence}]"
            return ClassificationResult(file_path=file_path, category=category, reason=reason)
        except Exception:
            return ClassificationResult(
                file_path=file_path,
                category="Uncategorized",
                reason="LLM response parsing failed",
            )

