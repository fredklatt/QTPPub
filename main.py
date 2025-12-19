
import os
import threading
import tkinter as tk
from tkinter import messagebox, filedialog
from tkinter import ttk
from browserHelper import run_pdf_helper, Credential, AuthError
from pdfMerger import run_pdf_merger, run_merge_only
from pdfMover import move_pdfs_to_folder

ENV_CONFIG = {
    "DEV": {
        "SAC_BASE_URL": "https://officeofstaterevenue01.ap10.sapanalytics.cloud",
        "PDF_HELPER_URL": "https://officeofstaterevenue01.ap10.sapanalytics.cloud/sap/fpa/ui/app.html?sap-ui-theme=sap_belize#/story2&/s2/2E981B8285C2FD7DE3C15FDD00FA91BE/?mode=view",
    },
    "QAS": {
        "SAC_BASE_URL": "https://officeofstaterevenue02.ap10.sapanalytics.cloud",
        "PDF_HELPER_URL": "https://officeofstaterevenue02.ap10.sapanalytics.cloud/sap/fpa/ui/app.html?sap-ui-theme=sap_belize#/story2&/s2/2E981B8285C2FD7DE3C15FDD00FA91BE/?mode=view",
    },
    "PROD": {
        "SAC_BASE_URL": "https://office-of-state-revenue.ap10.sapanalytics.cloud",
        "PDF_HELPER_URL": "https://office-of-state-revenue.ap10.sapanalytics.cloud/sap/fpa/ui/app.html?sap-ui-theme=sap_belize#/story2&/s2/2E981B8285C2FD7DE3C15FDD00FA91BE/?mode=view",
    },
}
DEFAULT_ENV = "PROD"
DEFAULT_GROUP = ""
DEFAULT_MONTH = ""

download_folder = os.path.join(os.getcwd(), "pdf_download")


def get_env_urls(env_name: str):
    env = ENV_CONFIG.get(env_name, ENV_CONFIG[DEFAULT_ENV])
    return env["SAC_BASE_URL"], env["PDF_HELPER_URL"]

# -------------------- Export dialog --------------------

def open_export_helper():
    dialog = tk.Toplevel(root)
    dialog.title("PDF Export Helper")
    dialog.geometry("560x440")

    style = ttk.Style(dialog)
    for theme in ("vista", "xpnative", "clam"):
        try:
            style.theme_use(theme)
            break
        except tk.TclError:
            continue
    dialog.option_add("*Font", ("Segoe UI", 10))

    PADX, PADY = 10, 8

    env_var = tk.StringVar(value=DEFAULT_ENV)
    env_frame = ttk.Frame(dialog)
    env_frame.pack(pady=(10, 0), fill="x")
    ttk.Label(env_frame, text="Environment:").grid(row=0, column=0, sticky="e", padx=PADX, pady=PADY)
    env_dropdown = ttk.Combobox(env_frame, textvariable=env_var, width=12,
                                values=("DEV", "QAS", "PROD"), state="readonly")
    env_dropdown.grid(row=0, column=1, sticky="w")

    cred_frame = ttk.Frame(dialog)
    cred_frame.pack(pady=(6, 0), fill="x")
    ttk.Label(cred_frame, text="Username:").grid(row=0, column=0, sticky="e", padx=PADX, pady=PADY)
    username_var = tk.StringVar()
    username_entry = ttk.Entry(cred_frame, textvariable=username_var, width=36)
    username_entry.grid(row=0, column=1, sticky="w", padx=PADX, pady=PADY)
    username_entry.focus_set()

    ttk.Label(cred_frame, text="Password:").grid(row=1, column=0, sticky="e", padx=PADX, pady=PADY)
    password_var = tk.StringVar()
    password_entry = ttk.Entry(cred_frame, textvariable=password_var, show="*", width=36)
    password_entry.grid(row=1, column=1, sticky="w", padx=PADX, pady=PADY)

    form = ttk.Frame(dialog)
    form.pack(pady=10, fill="x")
    ttk.Label(form, text="Group:").grid(row=0, column=0, sticky="e", padx=PADX, pady=PADY)
    group_options = [
        "Economics and Fiscal",
        "Industry and Investment and Commercial",
        "Under Treasurer",
        "Strategic Policy",
        "QRO",
        "Financial Provisioning",
        "Whole of Department",
        "Social, Intergovernmental and Corporate",
    ]
    group_map = {
        "Economics and Fiscal": ["0EPCALT"],
        "Industry and Investment and Commercial": ["0LLCALT"],
        "Under Treasurer": ["0UTCALT"],
        "Strategic Policy": ["0SPCALT"],
        "QRO": ["0QROALT"],
        "Financial Provisioning": ["0FPSALT"],
        "Whole of Department": ["0WODALT"],
        "Social, Intergovernmental and Corporate": ["0PPCALT"],
    }
    gl_var = tk.StringVar(dialog)
    gl_var.set("Economics and Fiscal")
    gl_dropdown = ttk.Combobox(form, textvariable=gl_var, width=36, values=group_options, state="readonly")
    gl_dropdown.grid(row=0, column=1, padx=PADX, pady=PADY)

    ttk.Label(form, text="Month:").grid(row=1, column=0, sticky="e", padx=PADX, pady=PADY)
    month_entry = ttk.Entry(form, width=36)
    month_entry.grid(row=1, column=1, padx=PADX, pady=PADY)

    def start_export_thread(event=None):
        username = username_var.get().strip()
        password = password_var.get().strip()
        if not username or not password:
            messagebox.showerror("Missing credentials", "Please enter both username and password.")
            return
        cred = Credential(username=username, password=password)
        month_value = month_entry.get().strip() or DEFAULT_MONTH
        selected_group = gl_var.get()
        group_value = group_map[selected_group]
        env_selected = env_var.get()
        sac_base_url, pdf_helper_url = get_env_urls(env_selected)
        dialog.destroy()
        status_label.config(text=f"Exporting PDF... ({env_selected}) Please wait.")
        btn_export.config(state="disabled")
        btn_merge.config(state="disabled")
        btn_move.config(state="disabled")
        threading.Thread(
            target=run_export_task,
            args=(sac_base_url, pdf_helper_url, group_value, month_value, cred),
            daemon=True,
        ).start()

    def run_export_task(sac_base_url, pdf_helper_url, group_value, month_value, cred):
        try:
            run_pdf_helper(
                base_url=sac_base_url,
                base_story_url=pdf_helper_url,
                groups=group_value,
                month=month_value,
                credential=cred,
                headless=False,
            )
            root.after(0, finish_export_task)
        except AuthError as e:
            def on_error(err=e):
                status_label.config(text="Authentication failed.")
                btn_export.config(state="normal")
                btn_merge.config(state="normal")
                btn_move.config(state="normal")
                messagebox.showerror(
                    "Login failed",
                    f"{err}\n\nCheck your user ID format (e.g., domain\\user or user@domain) and password, then try again."
                )
            root.after(0, on_error)
        except Exception as e:
            def on_error(err=e):
                status_label.config(text="Export failed.")
                btn_export.config(state="normal")
                btn_merge.config(state="normal")
                btn_move.config(state="normal")
                messagebox.showerror("Export error", str(err))
            root.after(0, on_error)

    def finish_export_task():
        status_label.config(text="Export Complete!")
        btn_export.config(state="normal")
        btn_merge.config(state="normal")
        btn_move.config(state="normal")

    btn_row = ttk.Frame(dialog)
    btn_row.pack(pady=12)
    export_btn = ttk.Button(btn_row, text="Export PDF", command=start_export_thread)
    export_btn.grid(row=0, column=0, padx=PADX)
    dialog.bind("<Return>", start_export_thread)

# -------------------- Merge-only dialog --------------------

def open_merge_helper():
    # Select the folder that contains the raw MBR PDFs (downloaded from SAC)
    selected_source = filedialog.askdirectory(parent=root, title="Select the folder containing MBR PDFs to merge")
    if not selected_source:
        messagebox.showwarning("Cancelled", "No source folder selected.")
        return

    # Select a staging output folder for merged PDFs (flat)
    selected_staging = filedialog.askdirectory(parent=root, title="Select a STAGING folder for merged PDFs")
    if not selected_staging:
        messagebox.showwarning("Cancelled", "No staging folder selected.")
        return

    status_label.config(text="Merging PDFs... Please wait.")
    btn_export.config(state="disabled")
    btn_merge.config(state="disabled")
    btn_move.config(state="disabled")

    def _task():
        try:
            outputs = run_merge_only(selected_source, selected_staging, keep_originals=True)
            def _done():
                status_label.config(text=f"Merge Complete! {len(outputs)} file(s) written to staging.")
                btn_export.config(state="normal")
                btn_merge.config(state="normal")
                btn_move.config(state="normal")
                messagebox.showinfo("Merge completed", f"Merged {len(outputs)} file(s) to:\n{selected_staging}")
            root.after(0, _done)
        except Exception as e:
            def _err():
                status_label.config(text="Merge failed.")
                btn_export.config(state="normal")
                btn_merge.config(state="normal")
                btn_move.config(state="normal")
                messagebox.showerror("Merge error", str(e))
            root.after(0, _err)

    threading.Thread(target=_task, daemon=True).start()

# -------------------- Move-only dialog --------------------

def open_move_helper():
    # Move merged PDFs from staging to SharePoint (or any target folder)
    source = filedialog.askdirectory(parent=root, title="Select STAGING folder containing merged PDFs")
    if not source:
        messagebox.showwarning("Cancelled", "No staging folder selected.")
        return
    target = filedialog.askdirectory(parent=root, title="Select SharePoint (target) folder")
    if not target:
        messagebox.showwarning("Cancelled", "No target folder selected.")
        return

    status_label.config(text="Moving PDFs to SharePoint... Please wait.")
    btn_export.config(state="disabled")
    btn_merge.config(state="disabled")
    btn_move.config(state="disabled")

    def _task():
        try:
            moved = move_pdfs_to_folder(target, source)
            def _done():
                status_label.config(text=f"Move Complete! {len(moved)} file(s) moved.")
                btn_export.config(state="normal")
                btn_merge.config(state="normal")
                btn_move.config(state="normal")
                messagebox.showinfo("Move completed", f"Moved {len(moved)} file(s) to:\n{target}")
            root.after(0, _done)
        except Exception as e:
            def _err():
                status_label.config(text="Move failed.")
                btn_export.config(state="normal")
                btn_merge.config(state="normal")
                btn_move.config(state="normal")
                messagebox.showerror("Move error", str(e))
            root.after(0, _err)

    threading.Thread(target=_task, daemon=True).start()

# -------------------- Main Window --------------------

def center_window(window, width, height):
    window.update_idletasks()
    screen_w = window.winfo_screenwidth()
    screen_h = window.winfo_screenheight()
    x = int((screen_w / 2) - (width / 2))
    y = int((screen_h / 2) - (height / 2))
    window.geometry(f"{width}x{height}+{x}+{y}")

if __name__ == "__main__":
    root = tk.Tk()
    root.title("MBR PDF Helper")
    root.geometry("600x360")

    style = ttk.Style(root)
    for theme in ("vista", "xpnative", "clam"):
        try:
            style.theme_use(theme)
            break
        except tk.TclError:
            continue
    root.option_add("*Font", ("Segoe UI", 10))

    status_label = ttk.Label(root, text="Click a button to begin.", font=("Segoe UI", 11))
    status_label.pack(pady=12)

    pdf_path_label = ttk.Label(root, text=f"PDF Download Folder: {download_folder}")
    pdf_path_label.pack(pady=5)

    button_row = ttk.Frame(root)
    button_row.pack(pady=10)

    btn_export = ttk.Button(button_row, text="Export PDF", command=open_export_helper)
    btn_merge  = ttk.Button(button_row, text="Merge PDFs",  command=open_merge_helper)
    btn_move   = ttk.Button(button_row, text="Move PDFs",   command=open_move_helper)

    btn_export.grid(row=0, column=0, padx=6)
    btn_merge.grid(row=0, column=1, padx=6)
    btn_move.grid(row=0, column=2, padx=6)

    root.mainloop()
