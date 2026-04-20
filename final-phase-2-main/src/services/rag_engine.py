# src/services/rag_engine.py
from typing import List, Dict
import yaml
from datetime import datetime
import re

from src.services.bedrock_llm import BedrockLLM
from src.services.vector_store import VectorStore
from src.services.knowledge_base import KnowledgeBase
from src.utils.parser import LogParser
from src.services.local_llm import LocalLLM


class RAGEngine:
    def __init__(self, config_path="config.yaml"):
        with open(config_path, "r") as f:
            self.config = yaml.safe_load(f)

        self.vector_store = VectorStore(index_name="kb_index", config_path=config_path)
        self.knowledge_base = KnowledgeBase(config_path=config_path)
        self.parser = LogParser()
        self.llm = BedrockLLM()

        print("🧠 RAG Engine initialized")
        print(f"📚 Knowledge Base Entries: {len(self.knowledge_base.entries)}")
        print(f"📊 Vector Store Size: {self.vector_store.size()}")

    # -------------------------------------------------
    # LOG SEARCH
    # -------------------------------------------------

    def find_exact_matches(self, query: str, log_text: str) -> List[str]:
        matches = []
        query_lower = query.lower()

        for line in log_text.split("\n"):
            if query_lower in line.lower() and "ERROR" in line:
                matches.append(line)

        return matches

    def find_similar_errors(self, query: str, log_text: str) -> List[str]:
        keywords = ["timeout", "failed", "error", "crash", "connection", "latency"]
        query_words = query.lower().split()

        results = set()
        for line in log_text.split("\n"):
            if "ERROR" not in line:
                continue

            line_lower = line.lower()
            for word in query_words + keywords:
                if len(word) > 3 and word in line_lower:
                    results.add(line)
                    break

        return list(results)

    # -------------------------------------------------
    # KB SOLUTIONS
    # -------------------------------------------------

    
    # -------------------------------------------------
    # MAIN PIPELINE
    # -------------------------------------------------
    # KB SOLUTIONS
    # -------------------------------------------------

    def get_relevant_solutions(self, error_lines: List[str]) -> List[Dict]:
        solutions = []

        for line in error_lines[:5]:
            code_match = re.search(r"Code=([A-Z_]+)", line)
            query = code_match.group(1) if code_match else line

            kb_results = self.knowledge_base.search_solutions(query)

            for kb in kb_results[:1]:
                solutions.append({
                    "error": kb.get("error_type", "Known Issue"),
                    "solution": "\n".join(kb.get("solution_steps", [])),
                    "confidence": kb.get("confidence", "Medium"),
                    "exact_match": True,
                    "source_line": line[:120]
                })

        return solutions


        # 🔹 Step 2: fallback (if less results)
        if len(solutions) < 5:
            for kb in self.knowledge_base.entries:

                error_type = kb.get("error_type", "Known Issue")

                if error_type in seen_errors:
                    continue

                seen_errors.add(error_type)

                solutions.append({
                    "error": error_type,
                    "solution": "\n".join(kb.get("solution_steps", [])),
                    "confidence": kb.get("confidence", "Low"),
                    "exact_match": False
                })

                if len(solutions) >= 5:
                    break

        return solutions
    def process_query(
        self,
        query: str,
        log_data: Dict,
        zone: str = None,
        client: str = None
    ) -> Dict:

        if not log_data or "raw" not in log_data:
            return {"error": "No log data available"}

        log_text = log_data["raw"]

        exact_matches = self.find_exact_matches(query, log_text)
        error_lines = exact_matches if exact_matches else self.find_similar_errors(query, log_text)

        solutions = self.get_relevant_solutions(error_lines)

        all_errors = [l for l in log_text.split("\n") if "ERROR" in l]

        components = set()
        for line in all_errors:
            match = re.search(r"Component=([A-Za-z]+)", line)
            if match:
                components.add(match.group(1))

        rca = self._generate_simple_rca(query, log_data, error_lines, solutions)

        # -------- Phase-4 LLM Reasoning --------
        context = "\n".join(error_lines[:10])

        prompt = f"""
You are an expert log analysis assistant.

User Query:
{query}

Log Errors:
{context}

Explain:
- What happened
- Possible root cause
- Recommended fix
"""

        try:
            ai_rca = self.llm.generate(prompt)
        except Exception as e:
            ai_rca = f"LLM error: {str(e)}"
        # --------------------------------------

        return {
            "rca": ai_rca if ai_rca else rca,
            "basic_rca": rca,
            "exact_matches": exact_matches,
            "similar_errors": error_lines if not exact_matches else [],
            "solutions": solutions,
            "log_stats": {
                "total_errors": len(all_errors),
                "file_count": log_data.get("file_count", 0),
                "unique_components": len(components),
                "query_matches": len(error_lines)
            }
        }

    # -------------------------------------------------
    # RCA GENERATION (RULE-BASED)
    # -------------------------------------------------

    def _generate_simple_rca(
        self,
        query: str,
        log_data: Dict,
        error_lines: List[str],
        solutions: List[Dict]
    ) -> str:

        if not error_lines:
            return f"❌ No errors found for query: {query}"

        rca = f"""
# 🔍 RCA SUMMARY

## ❓ Query
{query}

## 📊 Findings
Total Errors: {len(error_lines)}
Log Files: {log_data.get("file_count", 0)}

## 🚨 Errors
"""

        for i, line in enumerate(error_lines[:3], 1):
            rca += f"{i}. {line[:120]}\n"

        rca += "\n## 🛠 Recommended Fix\n"

        if solutions:
            for sol in solutions:
                rca += f"\n**{sol['error']}**\n"
                for step in sol["solution"].split("\n"):
                    rca += f"- {step}\n"
        else:
            rca += "No KB fix found.\n"

        rca += f"\n---\nGenerated at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        return rca

    # -------------------------------------------------
    # LLM-POWERED RCA
    # -------------------------------------------------

    def generate_llm_rca(
        self,
        query: str,
        log_data: dict,
        kb_solutions: list
    ) -> str:

        context = ""

        if log_data and "structured" in log_data:
            errors = [
                str(log)
                for log in log_data["structured"]
                if log.log_level == "ERROR"
            ][:5]
            context += "\n".join(errors)

        if kb_solutions:
            context += "\n\nKnown Fixes:\n"
            for sol in kb_solutions:
                steps = sol.get("solution_steps", [])
                steps_text = " | ".join(steps) if isinstance(steps, list) else str(steps)
                context += f"- {sol.get('error_type')}: {steps_text}\n"

        prompt = f"""
You are a senior production support engineer.

User Query:
{query}

Context:
{context}

Provide:
1. Root Cause
2. Impact
3. Recommended Fix
4. Prevention
"""

        return self.llm.generate(prompt)
