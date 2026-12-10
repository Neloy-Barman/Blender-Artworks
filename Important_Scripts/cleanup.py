"""
Remove the local .blend and .glb files of models that are safely on Sketchfab.
Files go to the Recycle Bin.

First:  pip install requests send2trash
Run:    python cleanup_uploaded.py     (with DRY_RUN = True it only shows a list)

It reads uploaded.txt and errors.txt from the GLB folder.
"""

import time
from collections import Counter
from pathlib import Path

import requests
from send2trash import send2trash

# ============ SETTINGS ============
# BLEND_FOLDER = r"D:\Blender Project Seperated Files"
BLEND_FOLDER = r"D:\Blender Project Seperated Files\Blender"
# BLEND_FOLDER = r"D:\Blender Project Seperated Files\test_2"
GLB_FOLDER = r"D:\Blender Project Seperated Files\glb_files_2"
API_TOKEN = "<SketchFab_Token>"
DRY_RUN = True  # True = only show the list. False = really delete.
# DRY_RUN = False  # True = only show the list. False = really delete.
# ==================================

# ============================================================
# SETTINGS
# ============================================================

API = "https://api.sketchfab.com/v3/models"

# API_TOKEN = "paste-your-token-here"

# BLEND_FOLDER = r"D:\Blender Project Seperated Files"
# GLB_FOLDER = r"D:\Blender Projects Converted\glb_files_2"

# True  = only show which files would be deleted
# False = actually send files to the Recycle Bin
DRY_RUN = False

# Do not delete a GLB unless its original .blend is found.
REQUIRE_BLEND_MATCH = True

# ============================================================
# HELPERS
# ============================================================


def normalize_path(value):
    """Normalize a path for reliable comparisons."""
    return str(value).replace("\\", "/").strip().casefold()


def read_log(log_file):
    """
    Read tab-separated uploader logs.

    Supports:
    - Older format: relative_path<TAB>Sketchfab_URL
    - Expanded format:
      relative_path<TAB>original_glb_path<TAB>
      blend_path<TAB>Sketchfab_URL<TAB>moved_glb_path

    Returns a list of records.
    """
    records = []

    if not log_file.is_file():
        return records

    for line in log_file.read_text(encoding="utf-8").splitlines():

        if not line.strip():
            continue

        fields = line.split("\t")

        records.append(
            {
                "key": fields[0].strip(),
                "fields": [field.strip() for field in fields],
                "url": next(
                    (
                        field.strip().rstrip(".,;")
                        for field in fields
                        if "sketchfab.com" in field.lower()
                    ),
                    None,
                ),
            }
        )

    return records


def get_record_paths(record, folder):
    """
    Extract recorded GLB or BLEND paths from a log record.
    """
    paths = []

    for field in record["fields"]:
        if not field:
            continue

        if field.lower().endswith((".glb", ".blend")):
            path = Path(field)

            if not path.is_absolute():
                path = folder / path

            paths.append(path.resolve())

    return paths


def find_recorded_file(record, folder, extension):
    """
    Find an existing file using paths recorded in the uploader log.
    """
    for path in get_record_paths(record, folder):
        if path.suffix.lower() == extension.lower() and path.is_file():
            return path

    return None


def build_blend_mapping(blend_folder):
    """
    Reconstruct the converter's naming convention.

    Example:
        Characters/Animals/Cat.blend
        becomes:
        Characters__Animals__Cat.glb
    """
    mapping = {}

    for blend in blend_folder.rglob("*"):
        if not blend.is_file() or blend.suffix.lower() != ".blend":
            continue

        relative = blend.relative_to(blend_folder).with_suffix("")
        glb_name = "__".join(relative.parts) + ".glb"

        key = glb_name.casefold()

        # Do not silently choose between ambiguous filenames.
        if key in mapping:
            mapping[key] = None
        else:
            mapping[key] = blend

    return mapping


def sketchfab_state(link):
    """
    Check the Sketchfab processing status.

    Only SUCCEEDED allows deletion.
    """
    uid = link.rstrip("/").split("/")[-1]

    for _ in range(3):
        time.sleep(1)

        try:
            reply = requests.get(
                f"{API}/{uid}",
                headers={"Authorization": f"Token {API_TOKEN}"},
                timeout=30,
            )

            if reply.status_code == 401:
                raise SystemExit("The API token was not accepted. Stopping.")

            if reply.status_code == 429:
                print("Sketchfab rate limit reached. Waiting 60 seconds...")
                time.sleep(60)
                continue

            reply.raise_for_status()

            return reply.json()["status"]["processing"].upper()

        except SystemExit:
            raise

        except Exception as error:
            return f"COULD NOT CHECK: {error}"

    return "COULD NOT CHECK: TOO MANY REQUESTS"


def record_matches_glb(record, glb, glb_folder):
    """
    Determine whether a log record belongs to this GLB.

    Checks the recorded original/moved paths and the relative path.
    """
    glb_relative = normalize_path(glb.relative_to(glb_folder))

    key = normalize_path(record["key"])

    if key == glb_relative:
        return True

    if key == normalize_path(glb.name):
        return True

    for path in get_recorded_file_paths(record, glb_folder):
        if path.suffix.lower() != ".glb":
            continue

        if path == glb.resolve():
            return True

    return False


def get_recorded_file_paths(record, folder):
    """Return all GLB paths mentioned in a record."""
    return [
        path
        for path in get_record_paths(record, folder)
        if path.suffix.lower() == ".glb"
    ]


def is_in_error_log(glb, glb_folder, error_records):
    """Check whether this GLB is listed in errors.txt."""
    relative = normalize_path(glb.relative_to(glb_folder))

    for record in error_records:
        key = normalize_path(record["key"])

        if key == relative or key == normalize_path(glb.name):
            return True

        for path in get_recorded_file_paths(record, glb_folder):
            if path == glb.resolve():
                return True

    return False


# ============================================================
# MAIN CLEANUP
# ============================================================


def main():

    blend_folder = Path(BLEND_FOLDER).resolve()
    glb_folder = Path(GLB_FOLDER).resolve()

    for folder in (blend_folder, glb_folder):
        if not folder.is_dir():
            raise SystemExit(f"Folder not found: {folder}")

    if API_TOKEN == "paste-your-token-here":
        raise SystemExit("Put your Sketchfab API token in API_TOKEN first.")

    uploaded_records = read_log(glb_folder / "uploaded.txt")
    error_records = read_log(glb_folder / "errors.txt")

    if not uploaded_records:
        raise SystemExit("uploaded.txt is missing or empty. Nothing will be deleted.")

    # Only records with a Sketchfab URL can be considered.
    uploaded_records = [record for record in uploaded_records if record["url"]]

    if not uploaded_records:
        raise SystemExit("No valid Sketchfab URLs were found in uploaded.txt.")

    # Avoid deleting files if multiple records share one Sketchfab URL.
    link_count = Counter(record["url"] for record in uploaded_records)

    blend_mapping = build_blend_mapping(blend_folder)

    # Include the main GLB directory and Uploaded subfolder.
    # Large and Errors files are not eligible unless explicitly logged
    # as successful, but errors.txt still protects error records.
    glb_files = sorted(
        path
        for path in glb_folder.rglob("*")
        if path.is_file() and path.suffix.lower() == ".glb"
    )

    removed = 0
    kept = 0

    print("\nStarting Sketchfab cleanup check...")
    print(f"GLB files found: {len(glb_files)}")
    print(f"Uploaded records: {len(uploaded_records)}")
    print(f"Dry run: {DRY_RUN}")
    print("-" * 65)

    for glb in glb_files:

        name = glb.relative_to(glb_folder).as_posix()

        reason = None
        record = None

        # ----------------------------------------------------
        # 1. Check errors.txt
        # ----------------------------------------------------

        if is_in_error_log(glb, glb_folder, error_records):
            reason = "Listed in errors.txt"

        # ----------------------------------------------------
        # 2. Find the corresponding uploaded record
        # ----------------------------------------------------

        if not reason:
            matches = [
                item
                for item in uploaded_records
                if record_matches_glb(item, glb, glb_folder)
            ]

            if len(matches) == 0:
                reason = "No matching entry in uploaded.txt"

            elif len(matches) > 1:
                reason = "Multiple matching upload records"

            else:
                record = matches[0]

        # ----------------------------------------------------
        # 3. Check Sketchfab URL
        # ----------------------------------------------------

        if not reason:

            link = record["url"]

            if link_count[link] > 1:
                reason = "Sketchfab URL is shared by multiple records"

        # ----------------------------------------------------
        # 4. Find original BLEND file
        # ----------------------------------------------------

        blend = None

        if not reason:

            # Prefer the exact .blend path recorded by the uploader.
            blend = find_recorded_file(
                record,
                blend_folder,
                ".blend",
            )

            # Fallback: reconstruct the name using the converter's
            # full nested-folder naming convention.
            if blend is None:

                blend = blend_mapping.get(glb.name.casefold())

            if blend is None and REQUIRE_BLEND_MATCH:
                reason = "Matching .blend file not found or ambiguous"

        # ----------------------------------------------------
        # 5. Check whether BLEND was modified after conversion
        # ----------------------------------------------------

        if not reason and blend:

            if blend.stat().st_mtime > glb.stat().st_mtime:
                reason = ".blend was modified after GLB conversion"

        # ----------------------------------------------------
        # 6. Verify Sketchfab processing status
        # ----------------------------------------------------

        if not reason:

            state = sketchfab_state(record["url"])

            if state != "SUCCEEDED":
                reason = f"Sketchfab processing status: {state}"

        # ----------------------------------------------------
        # 7. Keep files if any check failed
        # ----------------------------------------------------

        if reason:

            print(f"KEEP    {name}")
            print(f"        Reason: {reason}")

            kept += 1
            continue

        # ----------------------------------------------------
        # 8. Both files are eligible for deletion
        # ----------------------------------------------------

        print(f"{'WOULD DELETE' if DRY_RUN else 'DELETE'}  {name}")

        print(f"        Sketchfab: {record['url']}")

        files_to_delete = [glb]

        if blend:
            files_to_delete.append(blend)

        try:

            for file in files_to_delete:

                print(f"        {file}")

                if not DRY_RUN:
                    send2trash(str(file))

            removed += 1

        except OSError as error:

            print(f"        Could not delete: {error}")

    # ========================================================
    # SUMMARY
    # ========================================================

    print("\n" + "=" * 65)

    if DRY_RUN:

        print(f"Would delete: {removed} model pairs")
        print(f"Keep:         {kept} GLB files")

        print("\nNothing was deleted.")
        print("After reviewing the output, set DRY_RUN = False.")

    else:

        print(f"Deleted: {removed} model pairs")
        print(f"Kept:    {kept} GLB files")

        print("\nDeleted files were sent to the Windows Recycle Bin.")
        print("Empty the Recycle Bin to permanently free the space.")


if __name__ == "__main__":
    main()
