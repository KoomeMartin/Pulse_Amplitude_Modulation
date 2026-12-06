"""Entry point: Lab 4 PAM / FSK explorer with PAM, FSK and Power Spectrum tabs."""
import tkinter as tk
from tkinter import ttk

from fsk_tab import FSKTab
from pam_tab import PAMTab
from powerspec_tab import PowerSpecTab


class Lab4App:
    def __init__(self, root):
        root.title("Lab 4 - PAM / FSK Explorer")
        root.geometry("1180x860")
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill="both", expand=True)
        self.ps = PowerSpecTab(self.notebook)
        self.pam = PAMTab(self.notebook, analyzer=self.ps, notebook=self.notebook)
        self.fsk = FSKTab(self.notebook, analyzer=self.ps, notebook=self.notebook)
        self.notebook.add(self.pam, text="PAM")
        self.notebook.add(self.fsk, text="FSK")
        self.notebook.add(self.ps, text="Power Spectrum")


def main():
    root = tk.Tk()
    Lab4App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
