import os
import re
import shutil


def safe_folder_name(name: str) -> str:
    name = re.sub(r'[<>:"/\\|?*]', "-", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name or "Unknown"


def unique_path(path: str) -> str:
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    i = 1
    while True:
        candidate = f"{base} ({i}){ext}"
        if not os.path.exists(candidate):
            return candidate
        i += 1


def parse_desc_from_mbr(file_name: str, token: str) -> str:
    decode_map = {"XZ": ",", "ZZ": " ", "XX": "&"}
    parts = file_name.replace(".pdf", "").split("_")
    idx = parts.index(token)
    raw = "".join(parts[idx + 1:])
    for k, v in decode_map.items():
        raw = raw.replace(k, v)
    return raw.lower().title().strip()


def move_file_to_structure(source_folder: str, division_desc: str, subdivision_desc: str | None, file_path: str) -> str:
    div_folder = os.path.join(source_folder, safe_folder_name(division_desc))
    dst_folder = div_folder if not subdivision_desc else os.path.join(div_folder, safe_folder_name(subdivision_desc))
    os.makedirs(dst_folder, exist_ok=True)

    filename = os.path.basename(file_path)
    # dst = unique_path(os.path.join(dst_folder, filename))
    dst = os.path.join(dst_folder, filename)
    shutil.move(file_path, dst)
    return dst


def move_pdfs_to_folder(target_folder, source_folder):
    """
    Moves PDF files from source_folder into categorized subfolders inside target_folder.
    Subfolder name is extracted from the file name:
        Monthly Business Report_<CATEGORY>_<Month Year>.pdf
    """

    if not os.path.exists(source_folder):
        raise FileNotFoundError(f"Source folder not found: {source_folder}")

    if not os.path.exists(target_folder):
        raise FileNotFoundError(f"Target folder does not exist: {target_folder}")

    moved_files = []

    for filename in os.listdir(source_folder):
        src = os.path.join(source_folder, filename)

        # Only move files
        if not os.path.isfile(src):
            continue

        # Only handle PDF files
        if not filename.lower().endswith(".pdf"):
            continue

        # Expected format: Monthly Business Report_<Category>_<Month Year>.pdf
        if "Monthly Business Report_" in filename:
            try:
                # Extract category between first and second underscores
                base = filename.replace(".pdf", "")
                parts = base.split("_")

                # parts = ["Monthly Business Report", <CATEGORY>, <Month>, <Year>]
                category = parts[1]

            except Exception:
                # If filename does not follow the format, move without folder
                category = "Uncategorized"

        else:
            category = "Uncategorized"

        # Create folder inside target folder if missing
        category_folder = os.path.join(target_folder, category)
        os.makedirs(category_folder, exist_ok=True)

        # Destination path
        dst = os.path.join(category_folder, filename)

        # Move file
        shutil.move(src, dst)
        moved_files.append(filename)

    return moved_files
