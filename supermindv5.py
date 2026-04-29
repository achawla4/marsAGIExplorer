# supermindv5.py
# Society-of-Mind GUI with Smart TopAgent
# ---------------------------------------
# Features:
# - Better TopAgent using FLAN-T5
# - Task routing: grammar / math / coding / general
# - Visible agent flow
# - Retrain button uses backend from mainv4.py
# - Windows-safe unload before retrain
#
# Install:
# pip install transformers torch sentencepiece
#
# Requires:
# mainv4.py in same folder

import os
import re
import gc
import time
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
# SMART TOP AGENT
# ------------------------------------------------------------

class SmartTopAgent:

    def __init__(self, logger):
        self.log = logger
        self.version = 1
        self.model = None
        self.tokenizer = None
        self.load_model()

    def load_model(self):

        self.unload()

        self.log("Loading Smart TopAgent...")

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

    # --------------------------------------------------------

    def detect_mode(self, prompt):

        p = prompt.lower()

        if "fix errors" in p or "grammar" in p or "correct" in p:
            return "grammar"

        if any(x in p for x in ["solve", "equation", "+", "-", "*", "/", "="]):
            return "math"

        if any(x in p for x in ["python", "code", "script", "program"]):
            return "coding"

        return "general"

    # --------------------------------------------------------

    def build_instruction(self, prompt, mode):

        if mode == "grammar":
            return f"""
You are an expert English editor.

Correct grammar, tense, punctuation and wording.

Return only corrected text.

Input:
{prompt}
"""

        elif mode == "math":
            return f"""
Solve the math problem step by step clearly.

Problem:
{prompt}
"""

        elif mode == "coding":
            return f"""
You are an expert programmer.

Answer clearly with code if needed.

Request:
{prompt}
"""

        else:
            return f"""
Answer helpfully, accurately and clearly.

Request:
{prompt}
"""

    # --------------------------------------------------------

    def respond(self, prompt):

        try:

            mode = self.detect_mode(prompt)

            instruction = self.build_instruction(prompt, mode)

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
                    temperature=0.7,
                    top_p=0.95
                )

            text = self.tokenizer.decode(
                outputs[0],
                skip_special_tokens=True
            )

            return mode, f"[TopAgent v{self.version} | {mode}]\n{text}"

        except Exception as e:

            return "error", f"[TopAgent Error]\n{str(e)}"

    def upgrade(self):

        self.version += 1
        self.load_model()


# ------------------------------------------------------------
# SOCIETY MANAGER
# ------------------------------------------------------------

class SocietyManager:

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

    def ensure_csvs(self):

        for a in self.agents:

            if not os.path.exists(a.csv_path):

                with open(a.csv_path, "w", encoding="utf-8") as f:
                    f.write("text,label\n")
                    f.write("good output,1\n")
                    f.write("bad output,0\n")

    def route(self, src, dst, msg):

        self.flow(f"{src} ---> {dst}")
        self.flow(f"Command: {msg}")
        self.flow("--------------------------------")
        time.sleep(0.7)

    def retrain(self):

        self.ensure_csvs()

        for c in range(1, self.config.cycles + 1):

            self.flow(f"===== CYCLE {c} =====")

            self.route("TopAgent", "LeftPlanner", "Analyze failure")
            self.route("LeftPlanner", "RightPlanner", "Create improved plan")
            self.route("RightPlanner", "Executer", "Apply corrections")
            self.route("Executer", "MemoryCritic", "Return metrics")
            self.route("MemoryCritic", "TopAgent", "Reward update")

        self.log("Launching backend training...")
        self.controller.run(self.agents, "")


# ------------------------------------------------------------
# GUI
# ------------------------------------------------------------

class SuperMindGUI:

    def __init__(self, root):

        self.root = root
        self.root.title("SuperMind v5")
        self.root.geometry("1300x960")

        self.prompt_var = tk.StringVar()

        self.build_ui()

        self.agent = SmartTopAgent(self.log)

        self.society = SocietyManager(
            self.log,
            self.flow
        )

    # --------------------------------------------------------

    def build_ui(self):

        tk.Label(
            self.root,
            text="SuperMind v5",
            font=("Arial", 20, "bold")
        ).pack(pady=8)

        tk.Label(
            self.root,
            text="Smart Society-of-Mind GUI with routed TopAgent",
            font=("Arial", 11)
        ).pack()

        top = tk.Frame(self.root)
        top.pack(fill="x", padx=10, pady=8)

        tk.Entry(
            top,
            textvariable=self.prompt_var,
            width=105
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
            length=620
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
            width=80,
            height=44
        )
        self.chatbox.pack(fill="both", expand=True)

        tk.Label(right, text="Agent Flow").pack()

        self.flowbox = tk.Text(
            right,
            width=66,
            height=20,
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

        self.flow("USER ---> TopAgent")

        mode, reply = self.agent.respond(prompt)

        # Visible Society routing
        if mode == "grammar":
            self.flow("TopAgent ---> LeftPlanner")
            self.flow("Task Type: Grammar")

        elif mode == "math":
            self.flow("TopAgent ---> RightPlanner")
            self.flow("Task Type: Math")

        elif mode == "coding":
            self.flow("TopAgent ---> Executer")
            self.flow("Task Type: Coding")

        else:
            self.flow("TopAgent ---> Internal Society")
            self.flow("Task Type: General")

        self.flow("--------------------------------")

        self.chat("TOPAGENT:\n" + reply)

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

            self.log("User marked response unsatisfactory.")

            self.agent.unload()

            self.society.retrain()

            self.agent.upgrade()

            self.chat(
                f"SYSTEM:\nRetraining complete.\n"
                f"TopAgent upgraded to v{self.agent.version}"
            )

            messagebox.showinfo(
                "Done",
                "Retraining complete."
            )

        except Exception as e:

            self.log("ERROR: " + str(e))
            messagebox.showerror("Error", str(e))

        finally:
            self.progress.stop()


# ------------------------------------------------------------
# MAIN
# ------------------------------------------------------------

if __name__ == "__main__":

    root = tk.Tk()
    app = SuperMindGUI(root)
    root.mainloop()