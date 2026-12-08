import os
import time
import requests

class NovelWriterAgent:
    def __init__(self):
        self.api_key = os.environ.get("GEMINI_API_KEY_KDP_NOBEL")
        self.base_url = "https://generativelanguage.googleapis.com/v1/models/gemini-3.8-flash:generateContent"
        self.fallback_url = "https://generativelanguage.googleapis.com/v1/models/gemini-3.6-flash:generateContent"
        self.system_instruction = (
            "You are a bestselling author of KDP Werewolf Romance. "
            "Write engaging, high-tension English chapters. "
            "Strictly avoid: emotional repetition, Elena acting as a passive viewer, dropping bloodline setups, and making Nicholas too soft/saintly. "
            "Maintain a balance of Nicholas's dangerous, ruthless Alpha nature and his political competence."
        )

    def _generate(self, prompt):
        headers = {"Content-Type": "application/json"}
        payload = {"contents": [{"parts": [{"text": f"[Role]\n{self.system_instruction}\n\n[Task]\n{prompt}"}]}]}
        urls = [f"{self.base_url}?key={self.api_key}", f"{self.fallback_url}?key={self.api_key}"]
        for attempt in range(4):
            try:
                res = requests.post(urls[min(attempt // 2, 1)], headers=headers, json=payload, timeout=300)
                if res.status_code == 200:
                    return res.json()["candidates"][0]["content"]["parts"][0]["text"]
                print(f"Novel Writer Error: HTTP {res.status_code} {res.text[:200]}")
            except Exception as e:
                print(f"Novel Writer Error: {e}")
            if attempt < 3:
                time.sleep(20)
        return None

    def write_chapter(self, chapter_num, plot_blueprint, previous_logs):
        prompt = f"""
        [Previous Review Feedback & Must-Follow Rules]
        {previous_logs}

        [Chapter {chapter_num} Plot Blueprint]
        {plot_blueprint}

        [Instructions]
        Write Chapter {chapter_num} in English based on the blueprint.
        - Ensure Elena takes physical action (investigates, discovers, interacts).
        - Keep ancient bloodline abilities active if applicable.
        - Output ONLY the chapter text in English.
        """
        return self._generate(prompt)

    def revise_chapter(self, chapter_num, chapter_text, editor_review):
        prompt = f"""
        [Chapter {chapter_num} - Current Draft]
        {chapter_text}

        [Chief Editor's Feedback - ALL points MUST be fixed]
        {editor_review}

        [Instructions]
        Rewrite Chapter {chapter_num} in full, fixing EVERY issue the Chief Editor raised.
        - Keep the scenes and lines that work; change only what the feedback requires, plus whatever must adjust around those changes.
        - Do NOT shorten the chapter into a summary. The rewrite must remain a full chapter of comparable length.
        - Ensure Elena takes physical action and bloodline setups stay active.
        - Output ONLY the revised chapter text in English.
        """
        return self._generate(prompt)
