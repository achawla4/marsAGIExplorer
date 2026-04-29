# supermindv7.py
# ------------------------------------------------------------
# Society-of-Mind Runtime v7
#
# All agents are SAME MODEL TYPE as TopAgent
# (shared FLAN-T5 style seq2seq cognition cores, different roles)
#
# Enhancements:
# - Every agent is an LLM role-specialist
# - Message passing visible in GUI
# - Separate panes:
#     1. Conversation
#     2. Live message bus
#     3. Agent thoughts
#     4. Logs
# - Retraining pipeline still imports mainv4.py backend
#
# Install:
# pip install transformers torch sentencepiece
#
# Requires:
# mainv4.py in same folder
# ------------------------------------------------------------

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
# SHARED AGENT CORE
# ------------------------------------------------------------

class MindAgent:

    def __init__(self, name, role, logger):

        self.name = name
        self.role = role
        self.log = logger

        self.tokenizer = None
        self.model = None

        self.load()

    def load(self):

        self.unload()

        self.log(f"Loading {self.name}...")

        self.tokenizer = AutoTokenizer.from_pretrained(
            BASE_MODEL
        )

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

    def think(self, msg):

        prompt = f"""
You are {self.name}.

Role:
{self.role}

Input message:
{msg}

Respond briefly and intelligently according to your role.
"""

        inputs = self.tokenizer(
            prompt,
            return_tensors="pt",
            truncation=True,
            max_length=512
        ).to(DEVICE)

        with torch.no_grad():

            outputs = self.model.generate(
                **inputs,
                max_new_tokens=120,
                do_sample=True,
                temperature=0.55,
                top_p=0.9
            )

        out = self.tokenizer.decode(
            outputs[0],
            skip_special_tokens=True
        )

        return out.strip()


# ------------------------------------------------------------
# SOCIETY SYSTEM
# ------------------------------------------------------------

class SocietyMind:

    def __init__(self, logger, bus, thoughts):

        self.log = logger
        self.bus = bus
        self.thoughts = thoughts

        self.version = 1

        self.top = MindAgent(
            "TopAgent",
            "Chief coordinator. Produce final user answer.",
            logger
        )

        self.left = MindAgent(
            "LeftPlanner",
            "Analyze user intent and classify task.",
            logger
        )

        self.right = MindAgent(
            "RightPlanner",
            "Build step-by-step strategy.",
            logger
        )

        self.execu = MindAgent(
            "Executer",
            "Perform direct transformation or answer.",
            logger
        )

        self.mem = MindAgent(
            "MemoryCritic",
            "Review quality and improve output.",
            logger
        )

    # --------------------------------------------------------

    def send(self, src, dst, msg):

        self.bus(f"{src} ---> {dst}")
        self.bus(f"MSG: {msg}")
        self.bus("--------------------------------")
        time.sleep(0.25)

    def thought(self, who, txt):

        self.thoughts(f"[{who}] {txt}\n")

    # --------------------------------------------------------

    def process(self, user_prompt):

        self.send("USER", "TopAgent", user_prompt)

        # Step 1
        self.send("TopAgent", "LeftPlanner", user_prompt)

        a1 = self.left.think(user_prompt)
        self.thought("LeftPlanner", a1)

        # Step 2
        self.send("LeftPlanner", "RightPlanner", a1)

        a2 = self.right.think(a1)
        self.thought("RightPlanner", a2)

        # Step 3
        self.send("RightPlanner", "Executer", a2)

        a3 = self.execu.think(a2)
        self.thought("Executer", a3)

        # Step 4
        self.send("Executer", "MemoryCritic", a3)

        a4 = self.mem.think(a3)
        self.thought("MemoryCritic", a4)

        # Step 5
        final_prompt = f"""
User request:
{user_prompt}

Intent:
{a1}

Plan:
{a2}

Draft:
{a3}

Critic notes:
{a4}

Produce final answer.
"""

        self.send("MemoryCritic", "TopAgent", a4)

        final = self.top.think(final_prompt)

        self.send("TopAgent", "USER", final)

        return final

    # --------------------------------------------------------

    def upgrade(self):

        self.version += 1

        for a in [
            self.top,
            self.left,
            self.right,
            self.execu,
            self.mem
        ]:
            a.load()


# ------------------------------------------------------------
# BACKEND RETRAINER
# ------------------------------------------------------------

class BackendTrainer:

    def __init__(self, logger, bus):

        self.log = logger
        self.bus = bus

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

    def run(self):

        self.bus("Retraining society...")
        self.bus("--------------------------------")

        self.controller.run(self.agents, "")


# ------------------------------------------------------------
# GUI
# ------------------------------------------------------------

class GUI:

    def __init__(self, root):

        self.root = root
        self.root.title("SuperMind v7")
        self.root.geometry("1480x980")

        self.prompt_var = tk.StringVar()

        self.build_ui()

        self.mind = SocietyMind(
            self.log,
            self.bus,
            self.thought
        )

        self.backend = BackendTrainer(
            self.log,
            self.bus
        )

    # --------------------------------------------------------

    def build_ui(self):

        tk.Label(
            self.root,
            text="SuperMind v7",
            font=("Arial", 22, "bold")
        ).pack(pady=6)

        tk.Label(
            self.root,
            text="All agents are TopAgent-class minds with visible message passing",
            font=("Arial", 11)
        ).pack()

        top = tk.Frame(self.root)
        top.pack(fill="x", padx=10, pady=8)

        tk.Entry(
            top,
            textvariable=self.prompt_var,
            width=118
        ).pack(side="left", padx=4)

        tk.Button(
            top,
            text="Send",
            bg="blue",
            fg="white",
            command=self.thread_send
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
            length=700
        )
        self.progress.pack(pady=6)

        # Layout
        body = tk.Frame(self.root)
        body.pack(fill="both", expand=True)

        left = tk.Frame(body)
        left.pack(side="left", fill="both", expand=True)

        mid = tk.Frame(body)
        mid.pack(side="left", fill="both", expand=True)

        right = tk.Frame(body)
        right.pack(side="left", fill="both", expand=True)

        # Chat
        tk.Label(left, text="Conversation").pack()

        self.chatbox = tk.Text(
            left,
            width=58,
            height=48
        )
        self.chatbox.pack(fill="both", expand=True)

        # Bus
        tk.Label(mid, text="Live Message Bus").pack()

        self.busbox = tk.Text(
            mid,
            width=55,
            height=24,
            bg="black",
            fg="lime",
            font=("Consolas", 10)
        )
        self.busbox.pack(fill="x")

        tk.Label(mid, text="System Logs").pack()

        self.logbox = tk.Text(
            mid,
            width=55,
            height=24
        )
        self.logbox.pack(fill="both", expand=True)

        # Thoughts
        tk.Label(right, text="Agent Thoughts").pack()

        self.thoughtbox = tk.Text(
            right,
            width=58,
            height=48,
            bg="#f6f6f6"
        )
        self.thoughtbox.pack(fill="both", expand=True)

    # --------------------------------------------------------

    def chat(self, txt):
        self.chatbox.insert(tk.END, txt + "\n\n")
        self.chatbox.see(tk.END)
        self.root.update()

    def bus(self, txt):
        self.busbox.insert(tk.END, txt + "\n")
        self.busbox.see(tk.END)
        self.root.update()

    def log(self, txt):
        self.logbox.insert(tk.END, txt + "\n")
        self.logbox.see(tk.END)
        self.root.update()

    def thought(self, txt):
        self.thoughtbox.insert(tk.END, txt + "\n")
        self.thoughtbox.see(tk.END)
        self.root.update()

    # --------------------------------------------------------

    def thread_send(self):

        t = threading.Thread(
            target=self.send_prompt
        )
        t.start()

    def send_prompt(self):

        prompt = self.prompt_var.get().strip()

        if not prompt:
            return

        self.chat("USER:\n" + prompt)

        final = self.mind.process(prompt)

        self.chat(
            f"TOPAGENT v{self.mind.version}:\n{final}"
        )

        self.prompt_var.set("")

    # --------------------------------------------------------

    def thread_retrain(self):

        t = threading.Thread(
            target=self.retrain
        )
        t.start()

    def retrain(self):

        try:
            self.progress.start()

            self.backend.run()

            self.mind.upgrade()

            self.chat(
                f"SYSTEM:\nRetraining complete.\n"
                f"Society upgraded to v{self.mind.version}"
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
    app = GUI(root)
    root.mainloop()