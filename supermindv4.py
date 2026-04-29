# supermindv4.py
# Society-of-Mind GUI with BETTER TopAgent
# ----------------------------------------
# Uses a generative TopAgent (FLAN-T5 / fallback distilgpt2)
# Imports training / routing backend from mainv4.py
#
# Install:
# pip install transformers torch sentencepiece
#
# Place mainv4.py in same folder.

import os
import gc
import time
import threading
import tkinter as tk
from tkinter import ttk, messagebox

import torch
from transformers import (
    AutoTokenizer,
    AutoModelForSeq2SeqLM,
    AutoModelForCausalLM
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

# Better conversational / instruction model
PRIMARY_MODEL = "google/flan-t5-base"
FALLBACK_MODEL = "distilgpt2"

TOP_MODEL_DIR = "tinyfleet_agents/TopAgent"

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"


# ------------------------------------------------------------
# BETTER TOP AGENT
# ------------------------------------------------------------

class BetterTopAgent:

    def __init__(self, logger):
        self.log = logger
        self.version = 1
        self.model = None
        self.tokenizer = None
        self.mode = "seq2seq"
        self.load_model()

    def load_model(self):

        self.unload()

        try:
            # Prefer locally retrained model if present
            if os.path.exists(TOP_MODEL_DIR):
                self.log("Loading local TopAgent model...")

                try:
                    self.tokenizer = AutoTokenizer.from_pretrained(
                        TOP_MODEL_DIR
                    )

                    self.model = AutoModelForSeq2SeqLM.from_pretrained(
                        TOP_MODEL_DIR
                    ).to(DEVICE)

                    self.mode = "seq2seq"

                except Exception:
                    self.tokenizer = AutoTokenizer.from_pretrained(
                        TOP_MODEL_DIR
                    )

                    self.model = AutoModelForCausalLM.from_pretrained(
                        TOP_MODEL_DIR
                    ).to(DEVICE)

                    self.mode = "causal"

            else:
                # Use FLAN-T5
                self.log("Loading better TopAgent base model...")

                self.tokenizer = AutoTokenizer.from_pretrained(
                    PRIMARY_MODEL
                )

                self.model = AutoModelForSeq2SeqLM.from_pretrained(
                    PRIMARY_MODEL
                ).to(DEVICE)

                self.mode = "seq2seq"

            self.model.eval()

        except Exception as e:

            self.log("Primary model failed. Using fallback.")
            self.log(str(e))

            self.tokenizer = AutoTokenizer.from_pretrained(
                FALLBACK_MODEL
            )

            self.model = AutoModelForCausalLM.from_pretrained(
                FALLBACK_MODEL
            ).to(DEVICE)

            self.mode = "causal"
            self.model.eval()

    def unload(self):

        self.model = None
        self.tokenizer = None
        gc.collect()

        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    def respond(self, prompt):

        try:

            if self.mode == "seq2seq":

                instruction = (
                    "Answer clearly and helpfully:\n"
                    + prompt
                )

                inputs = self.tokenizer(
                    instruction,
                    return_tensors="pt",
                    truncation=True,
                    max_length=512
                ).to(DEVICE)

                with torch.no_grad():
                    outputs = self.model.generate(
                        **inputs,
                        max_new_tokens=160,
                        temperature=0.7,
                        do_sample=True
                    )

                text = self.tokenizer.decode(
                    outputs[0],
                    skip_special_tokens=True
                )

            else:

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
                        temperature=0.8,
                        do_sample=True,
                        pad_token_id=self.tokenizer.eos_token_id
                    )

                text = self.tokenizer.decode(
                    outputs[0],
                    skip_special_tokens=True
                )

            return f"[TopAgent v{self.version}]\n{text}"

        except Exception as e:
            return f"[TopAgent Error]\n{str(e)}"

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

            self.route("TopAgent", "LeftPlanner", "Analyze dissatisfaction")
            self.route("LeftPlanner", "RightPlanner", "Generate new plan")
            self.route("RightPlanner", "Executer", "Apply updates")
            self.route("Executer", "MemoryCritic", "Return metrics")
            self.route("MemoryCritic", "TopAgent", "Feedback rewards")

        self.log("Launching backend training...")
        self.controller.run(self.agents, "")


# ------------------------------------------------------------
# GUI
# ------------------------------------------------------------

class SuperMindGUI:

    def __init__(self, root):

        self.root = root
        self.root.title("SuperMind v4")
        self.root.geometry("1280x960")

        self.prompt_var = tk.StringVar()

        self.build_ui()

        self.agent = BetterTopAgent(self.log)
        self.society = SocietyManager(
            self.log,
            self.flow
        )

    # --------------------------------------------------------

    def build_ui(self):

        tk.Label(
            self.root,
            text="SuperMind v4",
            font=("Arial", 20, "bold")
        ).pack(pady=8)

        tk.Label(
            self.root,
            text="Society-of-Mind GUI with improved generative TopAgent",
            font=("Arial", 11)
        ).pack()

        top = tk.Frame(self.root)
        top.pack(fill="x", padx=10, pady=8)

        tk.Entry(
            top,
            textvariable=self.prompt_var,
            width=100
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
            length=600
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
            width=78,
            height=42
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
        self.flow("Command: Natural language request")
        self.flow("--------------------------------")

        reply = self.agent.respond(prompt)

        self.chat("TOPAGENT:\n" + reply)

        self.flow("TopAgent ---> USER")
        self.flow("Command: Generated response")
        self.flow("--------------------------------")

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

            self.log("User marked output unsatisfactory.")

            # Important: unload before overwrite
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