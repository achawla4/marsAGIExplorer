# supermainv3.py
# User-facing Society-of-Mind GUI
# Real TopAgent inference + visible agent flow
#
# Requires:
#   mainv4.py
#
# Install:
# pip install transformers torch

import os
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox

import torch
from transformers import (
    AutoTokenizer,
    AutoModelForSequenceClassification
)

from mainv4 import (
    FleetConfig,
    AgentSpec,
    TinyFleetController,
    AGENT_NAMES
)

# ------------------------------------------------------------
# SETTINGS
# ------------------------------------------------------------

TOP_MODEL_DIR = "tinyfleet_agents/TopAgent"
DEFAULT_MODEL = "distilbert-base-uncased"

LABEL_MAP = {
    0: "Negative / Reject",
    1: "Positive / Accept",
    2: "Neutral"
}

# ------------------------------------------------------------
# REAL TOP AGENT
# ------------------------------------------------------------

class TopAgentSession:

    def __init__(self, logger):

        self.log = logger
        self.version = 1

        self.model = None
        self.tokenizer = None

        self.load_model()

    def load_model(self):

        try:

            if os.path.exists(TOP_MODEL_DIR):

                self.log("Loading trained TopAgent...")

                self.tokenizer = AutoTokenizer.from_pretrained(
                    TOP_MODEL_DIR
                )

                self.model = AutoModelForSequenceClassification.from_pretrained(
                    TOP_MODEL_DIR
                )

            else:

                self.log("No trained TopAgent found.")
                self.log("Loading base model...")

                self.tokenizer = AutoTokenizer.from_pretrained(
                    DEFAULT_MODEL
                )

                self.model = AutoModelForSequenceClassification.from_pretrained(
                    DEFAULT_MODEL,
                    num_labels=2
                )

            self.model.eval()

        except Exception as e:
            self.log("TopAgent load failed: " + str(e))
            self.model = None
            self.tokenizer = None

    def respond(self, prompt):

        # fallback if model missing
        if self.model is None or self.tokenizer is None:
            return f"[TopAgent v{self.version}] {prompt[::-1]}"

        try:

            inputs = self.tokenizer(
                prompt,
                return_tensors="pt",
                truncation=True,
                padding=True
            )

            with torch.no_grad():
                outputs = self.model(**inputs)
                pred = outputs.logits.argmax(dim=1).item()

            label = LABEL_MAP.get(pred, f"Class {pred}")

            reply = (
                f"[TopAgent v{self.version}]\n"
                f"Assessment: {label}\n\n"
                f"Reasoned reply:\n"
                f"I interpret your request as:\n{prompt}"
            )

            return reply

        except Exception as e:

            return f"[TopAgent Error] {str(e)}"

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
                    f.write("good response,1\n")
                    f.write("bad response,0\n")

    def retrain(self):

        self.ensure_csvs()

        for c in range(1, self.config.cycles + 1):

            self.flow(f"===== CYCLE {c} =====")

            self.route("TopAgent", "LeftPlanner", "Analyze failure")
            self.route("LeftPlanner", "RightPlanner", "Generate goals")
            self.route("RightPlanner", "Executer", "Produce actions")
            self.route("Executer", "MemoryCritic", "Return results")
            self.route("MemoryCritic", "TopAgent", "Send rewards")

        self.log("Launching backend training...")
        self.controller.run(self.agents, "")

    def route(self, src, dst, msg):

        self.flow(f"{src} ---> {dst}")
        self.flow(f"Command: {msg}")
        self.flow("--------------------------------")
        time.sleep(0.7)


# ------------------------------------------------------------
# GUI
# ------------------------------------------------------------

class SuperMainGUI:

    def __init__(self, root):

        self.root = root
        self.root.title("SuperMain v3")
        self.root.geometry("1240x940")

        self.user_prompt = tk.StringVar()

        self.build_ui()

        self.agent = TopAgentSession(self.log)
        self.society = SocietyManager(
            self.log,
            self.flow
        )

    # --------------------------------------------------------

    def build_ui(self):

        tk.Label(
            self.root,
            text="SuperMain v3",
            font=("Arial", 18, "bold")
        ).pack(pady=8)

        tk.Label(
            self.root,
            text="User-facing Society of Mind with live TopAgent inference.",
            font=("Arial", 11)
        ).pack()

        # Input
        top = tk.Frame(self.root)
        top.pack(fill="x", padx=12, pady=8)

        tk.Entry(
            top,
            textvariable=self.user_prompt,
            width=95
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

        # Progress
        self.progress = ttk.Progressbar(
            self.root,
            mode="indeterminate",
            length=560
        )
        self.progress.pack(pady=6)

        # Panels
        body = tk.Frame(self.root)
        body.pack(fill="both", expand=True, padx=10, pady=8)

        left = tk.Frame(body)
        left.pack(side="left", fill="both", expand=True)

        right = tk.Frame(body)
        right.pack(side="left", fill="both", expand=True)

        # Chat
        tk.Label(left, text="Conversation").pack()

        self.chatbox = tk.Text(
            left,
            width=72,
            height=38
        )
        self.chatbox.pack(fill="both", expand=True)

        # Flow
        tk.Label(right, text="Live Agent Flow").pack()

        self.flowbox = tk.Text(
            right,
            width=66,
            height=18,
            bg="black",
            fg="lime",
            font=("Consolas", 10)
        )
        self.flowbox.pack(fill="x", pady=4)

        # Logs
        tk.Label(right, text="System Logs").pack()

        self.logbox = tk.Text(
            right,
            width=66,
            height=18
        )
        self.logbox.pack(fill="both", expand=True)

        # Map
        tk.Label(right, text="Society Topology").pack()

        self.mapbox = tk.Text(
            right,
            width=66,
            height=8,
            bg="#efefef"
        )
        self.mapbox.pack(fill="x", pady=4)

        self.mapbox.insert(
            tk.END,
            "TopAgent\n"
            "   ↓\n"
            "LeftPlanner\n"
            "   ↓\n"
            "RightPlanner\n"
            "   ↓\n"
            "Executer\n"
            "   ↓\n"
            "MemoryCritic\n"
            "   ↺ TopAgent"
        )

    # --------------------------------------------------------

    def write_chat(self, txt):

        self.chatbox.insert(
            tk.END,
            txt + "\n\n"
        )
        self.chatbox.see(tk.END)
        self.root.update()

    def flow(self, txt):

        self.flowbox.insert(
            tk.END,
            txt + "\n"
        )
        self.flowbox.see(tk.END)
        self.root.update()

    def log(self, txt):

        self.logbox.insert(
            tk.END,
            txt + "\n"
        )
        self.logbox.see(tk.END)
        self.root.update()

    # --------------------------------------------------------

    def send_prompt(self):

        prompt = self.user_prompt.get().strip()

        if not prompt:
            return

        self.write_chat("USER: " + prompt)

        self.flow("USER ---> TopAgent")
        self.flow("Command: User request")
        self.flow("--------------------------------")

        reply = self.agent.respond(prompt)

        self.write_chat("TOPAGENT:\n" + reply)

        self.flow("TopAgent ---> USER")
        self.flow("Command: Response")
        self.flow("--------------------------------")

        self.user_prompt.set("")

    # --------------------------------------------------------

    def thread_retrain(self):

        t = threading.Thread(
            target=self.retrain_process
        )
        t.start()

    def retrain_process(self):

        try:
            self.progress.start()

            self.log("User marked output unsatisfactory.")

            self.society.retrain()

            self.agent.upgrade()

            self.write_chat(
                f"SYSTEM:\nRetraining complete.\n"
                f"TopAgent upgraded to v{self.agent.version}."
            )

            self.flow("MemoryCritic ---> TopAgent")
            self.flow("Command: Updated weights")
            self.flow("--------------------------------")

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
    app = SuperMainGUI(root)
    root.mainloop()