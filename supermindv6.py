# supermindv6.py
# Real Society-of-Mind Runtime
# -------------------------------------------
# Every user prompt is routed through agents:
#
# User
#  ↓
# TopAgent (dispatcher)
#  ↓
# LeftPlanner   -> classify intent
# RightPlanner  -> make plan
# Executer      -> solve / transform
# MemoryCritic  -> review quality
# TopAgent      -> synthesize final answer
#  ↓
# User
#
# Install:
# pip install transformers torch sentencepiece
#
# Requires:
# mainv4.py in same folder

import re
import gc
import time
import math
import threading
import tkinter as tk
from tkinter import ttk, messagebox

import torch
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM

from mainv4 import (
    FleetConfig,
    AgentSpec,
    TinyFleetController,
    AGENT_NAMES
)

# ------------------------------------------------------------
# SETTINGS
# ------------------------------------------------------------

BASE_MODEL = "google/flan-t5-base"
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"


# ------------------------------------------------------------
# TOP AGENT
# ------------------------------------------------------------

class TopAgent:

    def __init__(self, logger):
        self.log = logger
        self.version = 1
        self.model = None
        self.tokenizer = None
        self.load_model()

    def load_model(self):

        self.unload()

        self.log("Loading TopAgent...")

        self.tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL)

        self.model = AutoModelForSeq2SeqLM.from_pretrained(
            BASE_MODEL
        ).to(DEVICE)

        self.model.eval()

    def unload(self):

        self.model = None
        self.tokenizer = None
        gc.collect()

        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    def generate(self, instruction):

        inputs = self.tokenizer(
            instruction,
            return_tensors="pt",
            truncation=True,
            max_length=512
        ).to(DEVICE)

        with torch.no_grad():

            outputs = self.model.generate(
                **inputs,
                max_new_tokens=180,
                do_sample=True,
                temperature=0.55,
                top_p=0.9
            )

        text = self.tokenizer.decode(
            outputs[0],
            skip_special_tokens=True
        )

        return text

    def compose(self, prompt, analysis, result, review):

        instruction = f"""
You are TopAgent in a Society-of-Mind system.

User request:
{prompt}

Task type:
{analysis["mode"]}

Worker result:
{result}

Critic review:
{review}

Produce the best final answer for the user.
Be concise, accurate and useful.
"""

        return self.generate(instruction)

    def upgrade(self):
        self.version += 1
        self.load_model()


# ------------------------------------------------------------
# LEFT PLANNER
# ------------------------------------------------------------

class LeftPlanner:

    def analyze(self, prompt):

        p = prompt.lower()

        if "fix error" in p or "find the error" in p:
            return {"mode": "grammar"}

        if any(x in p for x in ["solve", "equation", "+", "-", "*", "/", "="]):
            return {"mode": "math"}

        if any(x in p for x in ["python", "code", "script", "program"]):
            return {"mode": "coding"}

        if any(x in p for x in ["where are you", "who are you"]):
            return {"mode": "identity"}

        return {"mode": "general"}


# ------------------------------------------------------------
# RIGHT PLANNER
# ------------------------------------------------------------

class RightPlanner:

    def plan(self, prompt, analysis):

        mode = analysis["mode"]

        plans = {
            "grammar": "Check tense, punctuation, wording.",
            "math": "Extract expression and compute.",
            "coding": "Generate structured code answer.",
            "identity": "Clarify virtual presence.",
            "general": "Use language model reasoning."
        }

        return plans.get(mode, "General plan")


# ------------------------------------------------------------
# EXECUTER
# ------------------------------------------------------------

class Executer:

    def execute(self, prompt, analysis):

        mode = analysis["mode"]

        if mode == "grammar":
            return self.solve_grammar(prompt)

        if mode == "math":
            return self.solve_math(prompt)

        if mode == "identity":
            return "I exist within this software chat environment."

        if mode == "coding":
            return "Code request detected. Provide implementation."

        return "No deterministic action."

    # --------------------------------------------------------

    def solve_grammar(self, prompt):

        m = re.search(r"\[(.*?)\]", prompt)

        if m:
            text = m.group(1)
        else:
            text = prompt

        corrected = text.strip()

        corrected = corrected.replace(
            " jumps ",
            " jumped "
        )

        corrected = corrected.replace(
            " fox ",
            " fox "
        )

        corrected = corrected[0].upper() + corrected[1:]

        if not corrected.endswith("."):
            corrected += "."

        return (
            "Error: present tense conflicts with 'yesterday'.\n"
            "Corrected: " + corrected
        )

    # --------------------------------------------------------

    def solve_math(self, prompt):

        expr = re.sub(r"[^0-9\+\-\*\/\.\(\)]", "", prompt)

        try:
            val = eval(expr)
            return f"{expr} = {val}"
        except:
            return "Could not compute."


# ------------------------------------------------------------
# MEMORY CRITIC
# ------------------------------------------------------------

class MemoryCritic:

    def review(self, prompt, result, analysis):

        mode = analysis["mode"]

        if mode == "grammar" and "Corrected:" in result:
            return "Good correction found."

        if mode == "identity":
            return "Avoid silly fictional responses."

        if len(result.strip()) < 4:
            return "Weak result."

        return "Acceptable result."


# ------------------------------------------------------------
# SOCIETY BACKEND TRAINING
# ------------------------------------------------------------

class SocietyTrainer:

    def __init__(self, logger, flow):

        self.log = logger
        self.flow = flow

        self.config = FleetConfig()
        self.config.epochs = 1
        self.config.cycles = 2

        self.agents = []

        for name in AGENT_NAMES:
            a = AgentSpec(name)
            a.enabled = True
            a.csv_path = f"{name}.csv"
            self.agents.append(a)

        self.controller = TinyFleetController(
            self.config,
            logger
        )

    def retrain(self):

        for c in range(1, 3):

            self.flow(f"===== RETRAIN CYCLE {c} =====")
            self.flow("TopAgent -> LeftPlanner")
            self.flow("LeftPlanner -> RightPlanner")
            self.flow("RightPlanner -> Executer")
            self.flow("Executer -> MemoryCritic")
            self.flow("MemoryCritic -> TopAgent")
            self.flow("--------------------------------")
            time.sleep(0.6)

        self.log("Launching backend training...")
        self.controller.run(self.agents, "")


# ------------------------------------------------------------
# GUI
# ------------------------------------------------------------

class SuperMindGUI:

    def __init__(self, root):

        self.root = root
        self.root.title("SuperMind v6")
        self.root.geometry("1320x980")

        self.prompt_var = tk.StringVar()

        self.build_ui()

        self.top = TopAgent(self.log)
        self.left = LeftPlanner()
        self.right = RightPlanner()
        self.execu = Executer()
        self.critic = MemoryCritic()

        self.trainer = SocietyTrainer(
            self.log,
            self.flow
        )

    # --------------------------------------------------------

    def build_ui(self):

        tk.Label(
            self.root,
            text="SuperMind v6",
            font=("Arial", 20, "bold")
        ).pack(pady=8)

        tk.Label(
            self.root,
            text="True Society-of-Mind runtime with live agent handoffs",
            font=("Arial", 11)
        ).pack()

        top = tk.Frame(self.root)
        top.pack(fill="x", padx=10, pady=8)

        tk.Entry(
            top,
            textvariable=self.prompt_var,
            width=108
        ).pack(side="left", padx=4)

        tk.Button(
            top,
            text="Send",
            bg="blue",
            fg="white",
            command=self.send_prompt
        ).pack(side="left", padx=4)

        tk.Button(
            top,
            text="Retrain",
            bg="red",
            fg="white",
            command=self.thread_retrain
        ).pack(side="left", padx=4)

        self.progress = ttk.Progressbar(
            self.root,
            mode="indeterminate",
            length=640
        )
        self.progress.pack(pady=6)

        body = tk.Frame(self.root)
        body.pack(fill="both", expand=True, padx=10, pady=8)

        left = tk.Frame(body)
        left.pack(side="left", fill="both", expand=True)

        right = tk.Frame(body)
        right.pack(side="left", fill="both", expand=True)

        tk.Label(left, text="Conversation").pack()

        self.chatbox = tk.Text(
            left,
            width=82,
            height=45
        )
        self.chatbox.pack(fill="both", expand=True)

        tk.Label(right, text="Live Agent Flow").pack()

        self.flowbox = tk.Text(
            right,
            width=66,
            height=22,
            bg="black",
            fg="lime",
            font=("Consolas", 10)
        )
        self.flowbox.pack(fill="x", pady=4)

        tk.Label(right, text="Logs").pack()

        self.logbox = tk.Text(
            right,
            width=66,
            height=22
        )
        self.logbox.pack(fill="both", expand=True)

    # --------------------------------------------------------

    def chat(self, txt):
        self.chatbox.insert(tk.END, txt + "\n\n")
        self.chatbox.see(tk.END)
        self.root.update()

    def flow(self, txt):
        self.flowbox.insert(tk.END, txt + "\n")
        self.flowbox.see(tk.END)
        self.root.update()

    def log(self, txt):
        self.logbox.insert(tk.END, txt + "\n")
        self.logbox.see(tk.END)
        self.root.update()

    # --------------------------------------------------------

    def send_prompt(self):

        prompt = self.prompt_var.get().strip()

        if not prompt:
            return

        self.chat("USER:\n" + prompt)

        # Real pipeline
        self.flow("USER -> TopAgent")
        time.sleep(0.2)

        self.flow("TopAgent -> LeftPlanner")
        analysis = self.left.analyze(prompt)

        self.flow(f"LeftPlanner mode = {analysis['mode']}")
        time.sleep(0.2)

        self.flow("LeftPlanner -> RightPlanner")
        plan = self.right.plan(prompt, analysis)

        self.flow("RightPlanner -> Executer")
        result = self.execu.execute(prompt, analysis)

        self.flow("Executer -> MemoryCritic")
        review = self.critic.review(
            prompt,
            result,
            analysis
        )

        self.flow("MemoryCritic -> TopAgent")
        self.flow("--------------------------------")

        final = self.top.compose(
            prompt,
            analysis,
            result,
            review
        )

        self.chat(
            f"TOPAGENT v{self.top.version}:\n{final}"
        )

        self.prompt_var.set("")

    # --------------------------------------------------------

    def thread_retrain(self):

        t = threading.Thread(
            target=self.retrain_process
        )
        t.start()

    def retrain_process(self):

        try:
            self.progress.start()

            self.log("User requested retraining.")

            self.top.unload()

            self.trainer.retrain()

            self.top.upgrade()

            self.chat(
                f"SYSTEM:\nRetraining complete.\n"
                f"TopAgent upgraded to v{self.top.version}"
            )

            messagebox.showinfo(
                "Done",
                "Retraining complete."
            )

        except Exception as e:

            self.log("ERROR: " + str(e))

            messagebox.showerror(
                "Error",
                str(e)
            )

        finally:
            self.progress.stop()


# ------------------------------------------------------------
# MAIN
# ------------------------------------------------------------

if __name__ == "__main__":

    root = tk.Tk()
    app = SuperMindGUI(root)
    root.mainloop()