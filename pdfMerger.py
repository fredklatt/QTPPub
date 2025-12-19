
import os
import shutil
from pypdf import PdfReader, PdfWriter
from collections import defaultdict
from pdfMover import parse_desc_from_mbr, move_file_to_structure

# -------- Existing helpers (kept as-is) --------

def extract_prefix(filename):
    parts = filename.replace(".pdf", "").split("_")
    if len(parts) < 3:
        raise ValueError(f"Invalid MBR filename format: {filename}")
    return f"{parts[1]}_{parts[2]}"


def group_by_division(files):
    grouped = defaultdict(list)
    for f in files:
        prefix = extract_prefix(f)
        grouped[prefix].append(f)
    return dict(grouped)


def extract_subdivision_code(filename: str) -> str:
    parts = filename.replace(".pdf", "").split("_")
    if len(parts) < 5:
        raise ValueError(f"Invalid SUBDIVISION filename format: {filename}")
    return parts[4]


def group_by_subdivision(files):
    grouped = defaultdict(list)
    for f in files:
        prefix = extract_subdivision_code(f)
        grouped[prefix].append(f)
    return dict(grouped)


def extract_sequence(file_name):
    parts = file_name.replace(".pdf", "").split("_")
    for p in parts:
        if len(p) == 2 and p.isdigit():
            return int(p)
    raise Exception(f"Sequence not found in file name: {file_name}")


def replace_all(input_str: str, replacements: dict) -> str:
    for key, value in replacements.items():
        input_str = input_str.replace(key, value)
    return input_str


def capitalise_first_letter(string: str) -> str:
    return string.lower().title()


def fiscal_month_year_from_yyyymm(yyyymm: str):
    year = int(yyyymm[:4])
    month = yyyymm[4:6]
    month_map_first_half = {
        "01": "July", "02": "August", "03": "September",
        "04": "October", "05": "November", "06": "December"
    }
    month_map_second_half = {
        "07": "January", "08": "February", "09": "March",
        "10": "April", "11": "May", "12": "June"
    }
    if month in month_map_first_half:
        return month_map_first_half[month], year - 1
    return month_map_second_half[month], year


def convert_mbr_subdivision_filename(file_name: str) -> str:
    decode_map = {"XZ": ",", "ZZ": " ", "XX": "&"}
    parts = file_name.replace(".pdf", "").split("_")
    yyyymm = parts[1]
    final_month, final_year = fiscal_month_year_from_yyyymm(yyyymm)
    idx = parts.index("SUBDIVISION")
    raw_desc = "".join(parts[idx + 1:])
    desc = capitalise_first_letter(replace_all(raw_desc, decode_map))
    return f"Monthly Business Report_{desc}_{final_month} {final_year}.pdf"


def convert_mbr_division_filename(file_name: str) -> str:
    decode_map = {"XZ": ",", "ZZ": " ", "XX": "&"}
    parts = file_name.replace(".pdf", "").split("_")
    yyyymm = parts[1]
    final_month, final_year = fiscal_month_year_from_yyyymm(yyyymm)
    idx = parts.index("DIVISION")
    raw_desc = "".join(parts[idx + 1:])
    desc = capitalise_first_letter(replace_all(raw_desc, decode_map))
    return f"Monthly Business Report_{desc}_{final_month} {final_year}.pdf"


def rename_only(download_folder: str, src_filename: str, new_filename: str):
    src = os.path.join(download_folder, src_filename)
    dst = os.path.join(download_folder, new_filename)
    if os.path.exists(dst):
        os.remove(dst)
    shutil.move(src, dst)
    return dst

# -------- Existing merge (envelope) behaviour --------

def merge_group(files, download_folder, output_name_func):
    files_with_seq = [(extract_sequence(f), f) for f in files]
    sorted_files = [f for _, f in sorted(files_with_seq, key=lambda x: x[0])]

    if len(sorted_files) == 1:
        only_file = sorted_files[0]
        new_name = output_name_func(only_file)
        return rename_only(download_folder, only_file, new_name)

    first_file = sorted_files[0]
    writer = PdfWriter()

    first_pdf_path = os.path.join(download_folder, first_file)
    first_pdf = PdfReader(first_pdf_path)
    total_pages = len(first_pdf.pages)

    for i in range(max(total_pages - 1, 0)):
        writer.add_page(first_pdf.pages[i])

    for f in sorted_files[1:]:
        pdf_path = os.path.join(download_folder, f)
        pdf = PdfReader(pdf_path)
        for page in pdf.pages:
            writer.add_page(page)

    if total_pages > 0:
        writer.add_page(first_pdf.pages[total_pages - 1])

    final_output_name = output_name_func(first_file)
    final_output_path = os.path.join(download_folder, final_output_name)

    if os.path.exists(final_output_path):
        os.remove(final_output_path)
    with open(final_output_path, "wb") as out:
        writer.write(out)

    return final_output_path


def delete_originals(download_folder: str, originals: list[str]):
    deleted = []
    for f in originals:
        path = os.path.join(download_folder, f)
        if os.path.exists(path) and os.path.isfile(path):
            os.remove(path)
            deleted.append(f)
    return deleted

# -------- NEW: merge-only pipeline (no move) --------

def run_merge_only(download_folder: str, output_folder: str, keep_originals: bool = True):
    """
    Merge MBR PDFs found in download_folder and write the merged outputs into
    output_folder. This function does NOT move files to SharePoint hierarchy.
    Optionally delete originals after merging when keep_originals=False.
    """
    os.makedirs(output_folder, exist_ok=True)

    pdf_files = [
        f for f in os.listdir(download_folder)
        if f.lower().startswith("mbr") and f.lower().endswith(".pdf")
    ]

    if not pdf_files:
        return []

    grouped_files = group_by_division(pdf_files)
    merged_outputs = []

    for _, files in grouped_files.items():
        subgroup_files = group_by_subdivision(files)

        # Merge each subdivision group to output_folder (flat path)
        for sub_code, sub_files in subgroup_files.items():
            if sub_code == "DIVISION":
                # For division-level PDFs, we only need to rename them for consistency
                for div_file in subgroup_files["DIVISION"]:
                    new_name = convert_mbr_division_filename(div_file)
                    src = os.path.join(download_folder, div_file)
                    dst = os.path.join(output_folder, new_name)
                    if os.path.exists(dst):
                        os.remove(dst)
                    shutil.copy2(src, dst)
                    merged_outputs.append(dst)
                continue

            # Merge subdivision chunks
            merged_in_download = merge_group(sub_files, download_folder, convert_mbr_subdivision_filename)
            # Move the merged file into output_folder (staging), keep flat structure
            final_name = os.path.basename(merged_in_download)
            dst = os.path.join(output_folder, final_name)
            if os.path.exists(dst):
                os.remove(dst)
            shutil.move(merged_in_download, dst)
            merged_outputs.append(dst)

        # Optionally delete originals from the download folder
        if not keep_originals:
            delete_originals(download_folder, files)

    return merged_outputs

# -------- Original combined merge+move (kept for compatibility) --------

def run_pdf_merger(download_folder, source_folder):
    pdf_files = [
        f for f in os.listdir(download_folder)
        if f.lower().startswith("mbr") and f.lower().endswith(".pdf")
    ]
    grouped_files = group_by_division(pdf_files)
    moved_paths = []
    deleted_files = []

    for _, files in grouped_files.items():
        subgroup_files = group_by_subdivision(files)
        division_desc = "Unknown Division"

        # 1) DIVISION: rename then move
        if "DIVISION" in subgroup_files:
            for div_file in subgroup_files["DIVISION"]:
                division_desc = parse_desc_from_mbr(div_file, "DIVISION")
                new_name = convert_mbr_division_filename(div_file)
                # Rename in-place
                src = os.path.join(download_folder, div_file)
                renamed_path = os.path.join(download_folder, new_name)
                if os.path.exists(renamed_path):
                    os.remove(renamed_path)
                shutil.move(src, renamed_path)
                dst = move_file_to_structure(source_folder, division_desc, None, renamed_path)
                moved_paths.append(dst)

        # 2) SUBGROUPS: merge then move
        for sub_code, sub_files in subgroup_files.items():
            if sub_code == "DIVISION":
                continue
            merged_path = merge_group(sub_files, download_folder, convert_mbr_subdivision_filename)
            sub_name_source = next((f for f in sub_files if "SUBDIVISION" in f), sub_files[0])
            subdivision_desc = parse_desc_from_mbr(sub_name_source, "SUBDIVISION")
            dst = move_file_to_structure(source_folder, division_desc, subdivision_desc, merged_path)
            moved_paths.append(dst)

        # Delete original MBR files for this prefix group
        deleted_files.extend(delete_originals(download_folder, files))

    return True
