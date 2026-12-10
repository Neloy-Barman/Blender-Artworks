from pathlib import Path
from send2trash import send2trash

# ============================================================
# SETTINGS
# ============================================================

BLEND_FOLDER = r"D:\Blender Project Seperated Files"
GLB_FOLDER = r"D:\Blender Project Seperated Files\glb_files_2"

# True  = preview only
# False = actually delete files
DRY_RUN = False


# ============================================================
# HELPERS
# ============================================================


def read_error_log(log_file):
    """
    Read errors.txt.

    Supports tab-separated records where the first field is
    the GLB filename or relative path.
    """
    entries = []

    if not log_file.is_file():
        raise SystemExit(f"Error log not found: {log_file}")

    for line in log_file.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue

        fields = [field.strip() for field in line.split("\t")]

        entries.append(fields)

    return entries


def normalize(value):
    return str(value).replace("\\", "/").strip().casefold()


def get_logged_paths(fields, folder):
    """Extract absolute or folder-relative GLB/BLEND paths."""
    paths = []

    for field in fields:
        if not field.lower().endswith((".glb", ".blend")):
            continue

        path = Path(field)

        if not path.is_absolute():
            path = folder / path

        paths.append(path.resolve())

    return paths


def build_blend_mapping(blend_folder):
    """
    Match the converter's naming convention:

    Characters/Animals/Cat.blend
    becomes:
    Characters__Animals__Cat.glb
    """
    mapping = {}

    for blend in blend_folder.rglob("*"):
        if not blend.is_file() or blend.suffix.lower() != ".blend":
            continue

        relative = blend.relative_to(blend_folder).with_suffix("")
        expected_name = "__".join(relative.parts) + ".glb"

        key = expected_name.casefold()

        if key in mapping:
            mapping[key] = None
        else:
            mapping[key] = blend

    return mapping


def find_glb(fields, glb_folder):
    """Find a GLB using the paths recorded in errors.txt."""
    for path in get_logged_paths(fields, glb_folder):
        if path.suffix.lower() == ".glb" and path.is_file():
            return path

    # Fallback: match the logged filename anywhere under GLB_FOLDER.
    glb_names = [
        Path(field).name.casefold()
        for field in fields
        if field.lower().endswith(".glb")
    ]

    for name in glb_names:
        matches = [
            path for path in glb_folder.rglob("*.glb") if path.name.casefold() == name
        ]

        if len(matches) == 1:
            return matches[0]

    return None


def find_blend(fields, glb, blend_folder, blend_mapping):
    """Prefer the exact logged BLEND path, then use converter naming."""
    for path in get_logged_paths(fields, blend_folder):
        if path.suffix.lower() == ".blend" and path.is_file():
            return path

    if glb:
        return blend_mapping.get(glb.name.casefold())

    # If only a GLB filename was logged, reconstruct its expected path.
    for field in fields:
        if field.lower().endswith(".glb"):
            return blend_mapping.get(Path(field).name.casefold())

    return None


# ============================================================
# MAIN
# ============================================================


def main():

    blend_folder = Path(BLEND_FOLDER).resolve()
    glb_folder = Path(GLB_FOLDER).resolve()

    if not blend_folder.is_dir():
        raise SystemExit(f"BLEND folder not found: {blend_folder}")

    if not glb_folder.is_dir():
        raise SystemExit(f"GLB folder not found: {glb_folder}")

    error_log = glb_folder / "errors.txt"
    error_entries = read_error_log(error_log)

    if not error_entries:
        raise SystemExit("errors.txt is empty. Nothing to delete.")

    blend_mapping = build_blend_mapping(blend_folder)

    deleted = 0
    kept = 0

    print("\nERROR FILE CLEANUP")
    print("=" * 60)
    print(f"Error records: {len(error_entries)}")
    print(f"Dry run: {DRY_RUN}")
    print("=" * 60)

    for fields in error_entries:

        glb = find_glb(fields, glb_folder)

        blend = find_blend(
            fields,
            glb,
            blend_folder,
            blend_mapping,
        )

        # Do not delete anything if the corresponding files
        # cannot be identified reliably.
        if glb is None or blend is None:

            print("\nKEEP - Could not safely identify both files.")

            if glb is None:
                print(f"  GLB:   Not found or ambiguous")

            if blend is None:
                print(f"  BLEND: Not found or ambiguous")

            print(f"  Log:   {fields[0]}")

            kept += 1
            continue

        print(f"\n{'WOULD DELETE' if DRY_RUN else 'DELETE'}")

        print(f"  GLB:   {glb}")
        print(f"  BLEND: {blend}")

        try:

            if not DRY_RUN:
                send2trash(str(glb))
                send2trash(str(blend))

            deleted += 1

        except OSError as error:

            print(f"  Could not delete: {error}")
            kept += 1

    print("\n" + "=" * 60)

    if DRY_RUN:
        print(f"Would delete: {deleted} GLB + BLEND pairs")
        print(f"Kept:         {kept} records")
        print("\nNothing has been deleted.")
        print("Review the output, then set DRY_RUN = False.")

    else:
        print(f"Deleted: {deleted} GLB + BLEND pairs")
        print(f"Kept:    {kept} records")
        print("\nFiles were sent to the Windows Recycle Bin.")


if __name__ == "__main__":
    main()
