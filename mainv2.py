# TinyFleet v2
# Modern lightweight fine-tuning GUI for text classification
# ------------------------------------------------------------
# Install:
# pip install transformers datasets torch pandas scikit-learn matplotlib
#
# Run:
# python main.py
#
# CSV format:
# text,label
# I love this,1
# This is bad,0
# ------------------------------------------------------------

import os
import threading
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
# SETTINGS
# ------------------------------------------------------------

DEFAULT_MODEL = "distilbert-base-uncased"
SAVE_DIR = "tinyfleet_model"

# ------------------------------------------------------------
# APP
# ------------------------------------------------------------

class TinyFleetGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("TinyFleet v2")
        self.root.geometry("760x700")

        self.csv_path = tk.StringVar()
        self.model_name = tk.StringVar(value=DEFAULT_MODEL)
        self.epochs = tk.IntVar(value=2)
        self.batch = tk.IntVar(value=8)
        self.lr = tk.DoubleVar(value=2e-5)
        self.max_len = tk.IntVar(value=128)

        self.build_ui()

    # --------------------------------------------------------

    def build_ui(self):
        pad = 8

        tk.Label(
            self.root,
            text="TinyFleet v2",
            font=("Arial", 18, "bold")
        ).pack(pady=10)

        frm = tk.Frame(self.root)
        frm.pack(fill="x", padx=20)

        tk.Label(frm, text="CSV File").grid(row=0, column=0, sticky="w", pady=pad)
        tk.Entry(frm, textvariable=self.csv_path, width=58).grid(row=0, column=1)
        tk.Button(frm, text="Browse", command=self.pick_csv).grid(row=0, column=2)

        tk.Label(frm, text="Base Model").grid(row=1, column=0, sticky="w", pady=pad)
        tk.Entry(frm, textvariable=self.model_name, width=58).grid(row=1, column=1)

        tk.Label(frm, text="Epochs").grid(row=2, column=0, sticky="w", pady=pad)
        tk.Entry(frm, textvariable=self.epochs).grid(row=2, column=1, sticky="w")

        tk.Label(frm, text="Batch Size").grid(row=3, column=0, sticky="w", pady=pad)
        tk.Entry(frm, textvariable=self.batch).grid(row=3, column=1, sticky="w")

        tk.Label(frm, text="Learning Rate").grid(row=4, column=0, sticky="w", pady=pad)
        tk.Entry(frm, textvariable=self.lr).grid(row=4, column=1, sticky="w")

        tk.Label(frm, text="Max Length").grid(row=5, column=0, sticky="w", pady=pad)
        tk.Entry(frm, textvariable=self.max_len).grid(row=5, column=1, sticky="w")

        tk.Button(
            self.root,
            text="Start Training",
            bg="green",
            fg="white",
            font=("Arial", 12, "bold"),
            command=self.thread_train
        ).pack(pady=12)

        self.progress = ttk.Progressbar(
            self.root,
            mode="indeterminate",
            length=420
        )
        self.progress.pack(pady=6)

        tk.Label(self.root, text="Logs").pack()

        self.logbox = tk.Text(self.root, width=90, height=28)
        self.logbox.pack(padx=15, pady=8)

    # --------------------------------------------------------

    def log(self, txt):
        self.logbox.insert(tk.END, txt + "\n")
        self.logbox.see(tk.END)
        self.root.update()

    def pick_csv(self):
        path = filedialog.askopenfilename(
            filetypes=[("CSV files", "*.csv")]
        )
        if path:
            self.csv_path.set(path)

    def thread_train(self):
        t = threading.Thread(target=self.train)
        t.start()

    # --------------------------------------------------------

    def train(self):
        try:
            self.progress.start()

            csvfile = self.csv_path.get().strip()

            if not os.path.exists(csvfile):
                raise Exception("CSV file not found.")

            self.log("Loading dataset...")

            df = pd.read_csv(csvfile)

            if "text" not in df.columns or "label" not in df.columns:
                raise Exception("CSV must contain columns: text,label")

            labels = sorted(df["label"].unique())
            num_labels = len(labels)

            train_df, val_df = train_test_split(
                df,
                test_size=0.2,
                random_state=42
            )

            train_ds = Dataset.from_pandas(train_df)
            val_ds = Dataset.from_pandas(val_df)

            model_name = self.model_name.get().strip()

            self.log("Loading tokenizer...")

            tokenizer = AutoTokenizer.from_pretrained(
                model_name,
                use_fast=False
            )

            self.log("Tokenizing...")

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

            self.log("Loading model...")

            model = AutoModelForSequenceClassification.from_pretrained(
                model_name,
                num_labels=num_labels
            )

            self.log("Preparing trainer...")

            args = TrainingArguments(
                output_dir="./results",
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

            self.log("Training started...")

            trainer.train()

            self.log("Saving model...")

            model.save_pretrained(SAVE_DIR)
            tokenizer.save_pretrained(SAVE_DIR)

            self.log("Done.")
            self.log(f"Saved to folder: {SAVE_DIR}")

            messagebox.showinfo(
                "Complete",
                f"Model saved in {SAVE_DIR}"
            )

        except Exception as e:
            self.log("ERROR: " + str(e))
            messagebox.showerror("Error", str(e))

        finally:
            self.progress.stop()


# ------------------------------------------------------------

if __name__ == "__main__":
    root = tk.Tk()
    app = TinyFleetGUI(root)
    root.mainloop()