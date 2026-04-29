# mainv4.py
# TinyFleet v4
# OOP Society-of-Mind Multi-Agent Trainer
# ---------------------------------------
# pip install transformers datasets torch pandas scikit-learn
#
# Run:
# python mainv4.py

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

# ------------------------------------------------------------
# CONFIG
# ------------------------------------------------------------

DEFAULT_MODEL = "distilbert-base-uncased"
SAVE_ROOT = "tinyfleet_agents"

AGENT_NAMES = [
    "TopAgent",
    "LeftPlanner",
    "RightPlanner",
    "Executer",
    "MemoryCritic"
]

# ------------------------------------------------------------
# DOMAIN CLASSES
# ------------------------------------------------------------

class FleetConfig:
    def __init__(self):
        self.base_model = DEFAULT_MODEL
        self.epochs = 2
        self.batch = 8
        self.learning_rate = 2e-5
        self.max_len = 128
        self.cycles = 3
        self.save_root = SAVE_ROOT


class AgentSpec:
    def __init__(self, name):
        self.name = name
        self.enabled = True
        self.csv_path = ""


class RouteEdge:
    def __init__(self, source, target, input_csv, output_csv):
        self.source = source
        self.target = target
        self.input_csv = input_csv
        self.output_csv = output_csv


# ------------------------------------------------------------
# TRAINING ENGINE
# ------------------------------------------------------------

class AgentTrainer:

    def __init__(self, config, logger):
        self.config = config
        self.log = logger

    def train(self, agent_name, csv_path):

        self.log(f"[{agent_name}] Loading dataset")

        df = pd.read_csv(csv_path)

        if "text" not in df.columns or "label" not in df.columns:
            raise Exception(f"{agent_name}: CSV requires text,label")

        labels = sorted(df["label"].unique())
        num_labels = len(labels)

        train_df, val_df = train_test_split(
            df,
            test_size=0.2,
            random_state=42
        )

        train_ds = Dataset.from_pandas(train_df)
        val_ds = Dataset.from_pandas(val_df)

        tokenizer = AutoTokenizer.from_pretrained(
            self.config.base_model,
            use_fast=False
        )

        def tok(batch):
            return tokenizer(
                batch["text"],
                truncation=True,
                padding="max_length",
                max_length=self.config.max_len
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
            self.config.base_model,
            num_labels=num_labels
        )

        outdir = os.path.join(
            self.config.save_root,
            agent_name
        )

        args = TrainingArguments(
            output_dir=outdir,
            num_train_epochs=self.config.epochs,
            per_device_train_batch_size=self.config.batch,
            per_device_eval_batch_size=self.config.batch,
            learning_rate=self.config.learning_rate,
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

        self.log(f"[{agent_name}] Training started")
        trainer.train()

        model.save_pretrained(outdir)
        tokenizer.save_pretrained(outdir)

        self.log(f"[{agent_name}] Saved -> {outdir}")


# ------------------------------------------------------------
# ROUTING ENGINE
# ------------------------------------------------------------

class SocietyRouter:

    def __init__(self, config, logger):
        self.config = config
        self.log = logger

    def load_routes(self, routing_csv):

        if not routing_csv or not os.path.exists(routing_csv):
            return []

        df = pd.read_csv(routing_csv)

        need = ["source", "target", "input_csv", "output_csv"]
        for c in need:
            if c not in df.columns:
                raise Exception(
                    "Routing CSV needs source,target,input_csv,output_csv"
                )

        edges = []

        for _, row in df.iterrows():
            edges.append(
                RouteEdge(
                    row["source"],
                    row["target"],
                    row["input_csv"],
                    row["output_csv"]
                )
            )

        return edges

    def run_cycles(self, edges):

        if not edges:
            self.log("No routing edges loaded.")
            return

        for cycle in range(1, self.config.cycles + 1):

            self.log(f"===== Society Cycle {cycle} =====")

            for edge in edges:

                self.log(
                    f"{edge.source} -> {edge.target}"
                )

                if os.path.exists(edge.input_csv):
                    shutil.copy(
                        edge.input_csv,
                        edge.output_csv
                    )
                else:
                    pd.DataFrame({
                        "text": [
                            f"{edge.source} output cycle {cycle}"
                        ],
                        "label": [0]
                    }).to_csv(
                        edge.output_csv,
                        index=False
                    )


# ------------------------------------------------------------
# FLEET CONTROLLER
# ------------------------------------------------------------

class TinyFleetController:

    def __init__(self, config, logger):
        self.config = config
        self.log = logger

        self.trainer = AgentTrainer(
            config,
            logger
        )

        self.router = SocietyRouter(
            config,
            logger
        )

    def train_agents(self, agents):

        os.makedirs(
            self.config.save_root,
            exist_ok=True
        )

        for agent in agents:

            if not agent.enabled:
                self.log(f"[{agent.name}] Skipped")
                continue

            if not agent.csv_path:
                self.log(f"[{agent.name}] No CSV assigned")
                continue

            if not os.path.exists(agent.csv_path):
                self.log(f"[{agent.name}] CSV missing")
                continue

            self.trainer.train(
                agent.name,
                agent.csv_path
            )

    def route_society(self, routing_csv):

        edges = self.router.load_routes(
            routing_csv
        )

        self.router.run_cycles(edges)

    def run(self, agents, routing_csv):

        self.train_agents(agents)
        self.route_society(routing_csv)


# ------------------------------------------------------------
# GUI
# ------------------------------------------------------------

class TinyFleetGUI:

    def __init__(self, root):

        self.root = root
        self.root.title("TinyFleet v4")
        self.root.geometry("1020x900")

        self.config = FleetConfig()

        self.base_model = tk.StringVar(
            value=self.config.base_model
        )
        self.epochs = tk.IntVar(
            value=self.config.epochs
        )
        self.batch = tk.IntVar(
            value=self.config.batch
        )
        self.lr = tk.DoubleVar(
            value=self.config.learning_rate
        )
        self.max_len = tk.IntVar(
            value=self.config.max_len
        )
        self.cycles = tk.IntVar(
            value=self.config.cycles
        )

        self.routing_csv = tk.StringVar()

        self.agents = []
        self.agent_vars = {}

        for name in AGENT_NAMES:
            spec = AgentSpec(name)
            self.agents.append(spec)

        self.build_ui()

    # --------------------------------------------------------

    def build_ui(self):

        tk.Label(
            self.root,
            text="TinyFleet v4",
            font=("Arial", 18, "bold")
        ).pack(pady=10)

        frm = tk.Frame(self.root)
        frm.pack(fill="x", padx=20)

        self.add_field(frm, 0, "Base Model", self.base_model)
        self.add_field(frm, 1, "Epochs", self.epochs)
        self.add_field(frm, 2, "Batch", self.batch)
        self.add_field(frm, 3, "Learning Rate", self.lr)
        self.add_field(frm, 4, "Max Length", self.max_len)
        self.add_field(frm, 5, "Cycles", self.cycles)

        # Agents
        box = tk.LabelFrame(
            self.root,
            text="Agents"
        )
        box.pack(fill="x", padx=20, pady=10)

        r = 0

        for agent in self.agents:

            enabled = tk.IntVar(value=1)
            csv_var = tk.StringVar()

            self.agent_vars[agent.name] = (
                enabled,
                csv_var
            )

            tk.Checkbutton(
                box,
                text=agent.name,
                variable=enabled
            ).grid(row=r, column=0, sticky="w")

            tk.Entry(
                box,
                textvariable=csv_var,
                width=70
            ).grid(row=r, column=1)

            tk.Button(
                box,
                text="CSV",
                command=lambda a=agent.name:
                    self.pick_agent_csv(a)
            ).grid(row=r, column=2)

            r += 1

        # Routing
        route = tk.LabelFrame(
            self.root,
            text="Routing CSV"
        )
        route.pack(fill="x", padx=20, pady=8)

        tk.Entry(
            route,
            textvariable=self.routing_csv,
            width=82
        ).pack(side="left", padx=5, pady=5)

        tk.Button(
            route,
            text="Browse",
            command=self.pick_route
        ).pack(side="left")

        # Buttons
        btn = tk.Frame(self.root)
        btn.pack(pady=10)

        tk.Button(
            btn,
            text="Run Fleet",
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
            length=520
        )
        self.progress.pack(pady=8)

        tk.Label(
            self.root,
            text="Logs"
        ).pack()

        self.logbox = tk.Text(
            self.root,
            width=122,
            height=34
        )
        self.logbox.pack(
            padx=10,
            pady=8
        )

    # --------------------------------------------------------

    def add_field(self, parent, row, label, var):

        tk.Label(
            parent,
            text=label
        ).grid(row=row, column=0, sticky="w")

        tk.Entry(
            parent,
            textvariable=var,
            width=45
        ).grid(row=row, column=1, sticky="w")

    # --------------------------------------------------------

    def log(self, txt):

        self.logbox.insert(
            tk.END,
            txt + "\n"
        )

        self.logbox.see(tk.END)
        self.root.update()

    def clear_logs(self):
        self.logbox.delete("1.0", tk.END)

    def pick_route(self):

        p = filedialog.askopenfilename(
            filetypes=[("CSV Files", "*.csv")]
        )

        if p:
            self.routing_csv.set(p)

    def pick_agent_csv(self, name):

        p = filedialog.askopenfilename(
            filetypes=[("CSV Files", "*.csv")]
        )

        if p:
            _, csv_var = self.agent_vars[name]
            csv_var.set(p)

    # --------------------------------------------------------

    def sync_gui_to_config(self):

        self.config.base_model = self.base_model.get()
        self.config.epochs = self.epochs.get()
        self.config.batch = self.batch.get()
        self.config.learning_rate = self.lr.get()
        self.config.max_len = self.max_len.get()
        self.config.cycles = self.cycles.get()

        for agent in self.agents:

            enabled, csv_var = self.agent_vars[
                agent.name
            ]

            agent.enabled = enabled.get() == 1
            agent.csv_path = csv_var.get().strip()

    # --------------------------------------------------------

    def thread_run(self):

        t = threading.Thread(
            target=self.run_fleet
        )
        t.start()

    def run_fleet(self):

        try:
            self.progress.start()

            self.sync_gui_to_config()

            controller = TinyFleetController(
                self.config,
                self.log
            )

            controller.run(
                self.agents,
                self.routing_csv.get().strip()
            )

            self.log("All complete.")

            messagebox.showinfo(
                "Done",
                "Fleet training completed."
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
    app = TinyFleetGUI(root)
    root.mainloop()