# mainv3.py
# TinyFleet v3
# Multi-Agent Society-of-Mind Fine-Tuning GUI
# -------------------------------------------
# pip install transformers datasets torch pandas scikit-learn
#
# Each agent trains from its own CSV:
# text,label
#
# Optional routing CSVs:
# source,target,input_csv,output_csv
#
# Example:
# TopAgent,LeftPlanner,top_to_left.csv,left_out.csv
# LeftPlanner,RightPlanner,left_out.csv,right_out.csv
# RightPlanner,Executer,right_out.csv,exec_out.csv
#
# Run:
# python mainv3.py

import os
import threading
import shutil
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import pandas as pd
from sklearn.model_selection import train_test_split

from datasets import Dataset
from transformers import (
    AutoTokenizer,
    AutoModelForSequenceClassification,
    TrainingArguments,
    Trainer
)

# --------------------------------------------------
# SETTINGS
# --------------------------------------------------

DEFAULT_MODEL = "distilbert-base-uncased"
SAVE_ROOT = "tinyfleet_agents"

AGENT_NAMES = [
    "TopAgent",
    "LeftPlanner",
    "RightPlanner",
    "Executer",
    "MemoryCritic"
]

# --------------------------------------------------
# GUI
# --------------------------------------------------

class TinyFleetV3:

    def __init__(self, root):
        self.root = root
        self.root.title("TinyFleet v3 - Society of Mind")
        self.root.geometry("980x860")

        self.model_name = tk.StringVar(value=DEFAULT_MODEL)
        self.epochs = tk.IntVar(value=2)
        self.batch = tk.IntVar(value=8)
        self.lr = tk.DoubleVar(value=2e-5)
        self.max_len = tk.IntVar(value=128)
        self.cycles = tk.IntVar(value=3)

        self.agent_csv = {}
        self.agent_enabled = {}

        self.routing_csv = tk.StringVar()

        self.build_ui()

    # --------------------------------------------------

    def build_ui(self):

        tk.Label(
            self.root,
            text="TinyFleet v3",
            font=("Arial", 18, "bold")
        ).pack(pady=10)

        top = tk.Frame(self.root)
        top.pack(fill="x", padx=20)

        r = 0

        tk.Label(top, text="Base Model").grid(row=r, column=0, sticky="w")
        tk.Entry(top, textvariable=self.model_name, width=50).grid(row=r, column=1, sticky="w")
        r += 1

        tk.Label(top, text="Epochs").grid(row=r, column=0, sticky="w")
        tk.Entry(top, textvariable=self.epochs, width=10).grid(row=r, column=1, sticky="w")
        r += 1

        tk.Label(top, text="Batch").grid(row=r, column=0, sticky="w")
        tk.Entry(top, textvariable=self.batch, width=10).grid(row=r, column=1, sticky="w")
        r += 1

        tk.Label(top, text="Learning Rate").grid(row=r, column=0, sticky="w")
        tk.Entry(top, textvariable=self.lr, width=14).grid(row=r, column=1, sticky="w")
        r += 1

        tk.Label(top, text="Max Length").grid(row=r, column=0, sticky="w")
        tk.Entry(top, textvariable=self.max_len, width=10).grid(row=r, column=1, sticky="w")
        r += 1

        tk.Label(top, text="Reasoning Cycles").grid(row=r, column=0, sticky="w")
        tk.Entry(top, textvariable=self.cycles, width=10).grid(row=r, column=1, sticky="w")
        r += 1

        # ---------------- Agents ----------------

        box = tk.LabelFrame(self.root, text="Agents")
        box.pack(fill="x", padx=20, pady=10)

        rr = 0
        for agent in AGENT_NAMES:
            self.agent_csv[agent] = tk.StringVar()
            self.agent_enabled[agent] = tk.IntVar(value=1)

            tk.Checkbutton(
                box,
                text=agent,
                variable=self.agent_enabled[agent]
            ).grid(row=rr, column=0, sticky="w")

            tk.Entry(
                box,
                textvariable=self.agent_csv[agent],
                width=65
            ).grid(row=rr, column=1)

            tk.Button(
                box,
                text="CSV",
                command=lambda a=agent: self.pick_agent_csv(a)
            ).grid(row=rr, column=2, padx=5)

            rr += 1

        # ---------------- Routing ----------------

        route = tk.LabelFrame(self.root, text="Routing Architecture CSV")
        route.pack(fill="x", padx=20, pady=8)

        tk.Entry(route, textvariable=self.routing_csv, width=80).pack(side="left", padx=5, pady=5)
        tk.Button(route, text="Browse", command=self.pick_routing).pack(side="left")

        # ---------------- Buttons ----------------

        btn = tk.Frame(self.root)
        btn.pack(pady=10)

        tk.Button(
            btn,
            text="Train All Agents",
            bg="green",
            fg="white",
            font=("Arial", 11, "bold"),
            command=self.thread_run
        ).pack(side="left", padx=10)

        tk.Button(
            btn,
            text="Clear Logs",
            command=self.clear_logs
        ).pack(side="left")

        self.progress = ttk.Progressbar(
            self.root,
            mode="indeterminate",
            length=500
        )
        self.progress.pack(pady=8)

        tk.Label(self.root, text="Logs").pack()

        self.logbox = tk.Text(self.root, width=118, height=32)
        self.logbox.pack(padx=10, pady=8)

    # --------------------------------------------------

    def log(self, txt):
        self.logbox.insert(tk.END, txt + "\n")
        self.logbox.see(tk.END)
        self.root.update()

    def clear_logs(self):
        self.logbox.delete("1.0", tk.END)

    def pick_agent_csv(self, agent):
        p = filedialog.askopenfilename(filetypes=[("CSV Files", "*.csv")])
        if p:
            self.agent_csv[agent].set(p)

    def pick_routing(self):
        p = filedialog.askopenfilename(filetypes=[("CSV Files", "*.csv")])
        if p:
            self.routing_csv.set(p)

    def thread_run(self):
        t = threading.Thread(target=self.run_all)
        t.start()

    # --------------------------------------------------
    # TRAIN ONE AGENT
    # --------------------------------------------------

    def train_agent(self, agent, csvfile):

        self.log(f"[{agent}] Loading CSV")

        df = pd.read_csv(csvfile)

        if "text" not in df.columns or "label" not in df.columns:
            raise Exception(f"{agent}: CSV requires text,label")

        labels = sorted(df["label"].unique())
        num_labels = len(labels)

        train_df, val_df = train_test_split(df, test_size=0.2, random_state=42)

        train_ds = Dataset.from_pandas(train_df)
        val_ds = Dataset.from_pandas(val_df)

        model_name = self.model_name.get()

        tokenizer = AutoTokenizer.from_pretrained(
            model_name,
            use_fast=False
        )

        def tok(batch):
            return tokenizer(
                batch["text"],
                truncation=True,
                padding="max_length",
                max_length=self.max_len.get()
            )

        train_ds = train_ds.map(tok, batched=True)
        val_ds = val_ds.map(tok, batched=True)

        train_ds.set_format(
            type="torch",
            columns=["input_ids", "attention_mask", "label"]
        )

        val_ds.set_format(
            type="torch",
            columns=["input_ids", "attention_mask", "label"]
        )

        model = AutoModelForSequenceClassification.from_pretrained(
            model_name,
            num_labels=num_labels
        )

        outdir = os.path.join(SAVE_ROOT, agent)

        args = TrainingArguments(
            output_dir=outdir,
            num_train_epochs=self.epochs.get(),
            per_device_train_batch_size=self.batch.get(),
            per_device_eval_batch_size=self.batch.get(),
            learning_rate=self.lr.get(),
            eval_strategy="epoch",
            save_strategy="epoch",
            logging_steps=10,
            report_to="none"
        )

        trainer = Trainer(
            model=model,
            args=args,
            train_dataset=train_ds,
            eval_dataset=val_ds
        )

        self.log(f"[{agent}] Training...")
        trainer.train()

        model.save_pretrained(outdir)
        tokenizer.save_pretrained(outdir)

        self.log(f"[{agent}] Saved -> {outdir}")

    # --------------------------------------------------
    # ROUTING / SOCIETY OF MIND
    # --------------------------------------------------

    def process_routes(self):

        route_file = self.routing_csv.get().strip()

        if not route_file or not os.path.exists(route_file):
            self.log("No routing CSV supplied. Skipping routing.")
            return

        self.log("Loading routing architecture...")

        rdf = pd.read_csv(route_file)

        needed = ["source", "target", "input_csv", "output_csv"]
        for c in needed:
            if c not in rdf.columns:
                raise Exception("Routing CSV needs source,target,input_csv,output_csv")

        for cycle in range(1, self.cycles.get() + 1):

            self.log(f"===== Society Cycle {cycle} =====")

            for _, row in rdf.iterrows():

                src = row["source"]
                tgt = row["target"]
                inp = row["input_csv"]
                out = row["output_csv"]

                self.log(f"{src} -> {tgt}")

                if os.path.exists(inp):
                    shutil.copy(inp, out)
                else:
                    pd.DataFrame({
                        "text": [f"{src} output cycle {cycle}"],
                        "label": [0]
                    }).to_csv(out, index=False)

    # --------------------------------------------------
    # MASTER
    # --------------------------------------------------

    def run_all(self):

        try:
            self.progress.start()

            os.makedirs(SAVE_ROOT, exist_ok=True)

            # Train enabled agents
            for agent in AGENT_NAMES:

                if self.agent_enabled[agent].get() != 1:
                    self.log(f"[{agent}] Skipped")
                    continue

                path = self.agent_csv[agent].get().strip()

                if not path:
                    self.log(f"[{agent}] No CSV assigned")
                    continue

                if not os.path.exists(path):
                    self.log(f"[{agent}] CSV missing")
                    continue

                self.train_agent(agent, path)

            # Society routing
            self.process_routes()

            self.log("All complete.")

            messagebox.showinfo(
                "Done",
                "All enabled agents trained and routed."
            )

        except Exception as e:
            self.log("ERROR: " + str(e))
            messagebox.showerror("Error", str(e))

        finally:
            self.progress.stop()

# --------------------------------------------------

if __name__ == "__main__":
    root = tk.Tk()
    app = TinyFleetV3(root)
    root.mainloop()