import os
import platform
import subprocess
import shutil

APP_NAME = "MBR_PDF_Helper"
ENTRY_FILE = "main.py"
DOWNLOAD_FOLDER = "pdf_download"


def build_app():
    system = platform.system()
    print(f"Detected OS: {system}")

    # Clean old build/dist folders
    if os.path.exists("build"):
        shutil.rmtree("build")
    if os.path.exists("dist"):
        shutil.rmtree("dist")

    # Make sure pdf_download exists
    if not os.path.exists(DOWNLOAD_FOLDER):
        os.makedirs(DOWNLOAD_FOLDER)

    # Prepare add-data format (different between macOS/Linux vs Windows)
    if system == "Windows":
        add_data = f"{DOWNLOAD_FOLDER};{DOWNLOAD_FOLDER}"
    else:
        add_data = f"{DOWNLOAD_FOLDER}:{DOWNLOAD_FOLDER}"

    # Basic PyInstaller command
    cmd = [
        "pyinstaller",
        "--noconfirm",
        "--clean",
        "--windowed",
        "--onefile",
        f"--name={APP_NAME}",
        f"--add-data={add_data}",
        ENTRY_FILE
    ]

    print("\nRunning PyInstaller...\n")
    print(" ".join(cmd))

    subprocess.run(cmd)

    print("\n====================================")
    print(" Build complete!")
    print(" Output is located in the 'dist' folder.")
    print("====================================\n")

    if system == "Darwin":  # macOS
        print(f"Your app is here: dist/{APP_NAME}.app")
    elif system == "Windows":
        print(f"Your app is here: dist\\{APP_NAME}.exe")
    else:
        print("Your build is ready (non-Windows/macOS platform).")


if __name__ == "__main__":
    build_app()
