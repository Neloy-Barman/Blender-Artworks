import os
import re
import shutil
import subprocess
from pathlib import Path

# ============ SETTINGS ============

# SOURCE_FOLDER = r"D:\Blender Project Seperated Files"
# OUTPUT_FOLDER = r"D:\Blender Project Seperated Files\glb_files_2"

SOURCE_FOLDER = r"D:\Blender Project Seperated Files\Blender"
OUTPUT_FOLDER = r"D:\Blender Project Seperated Files\glb_files_2"

BLENDER_EXE = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"

SKIP_EXISTING = True

APPLY_MODIFIERS = True
VISIBLE_ONLY = False

# Folders to completely exclude from searching and conversion.
# Folder names exclude matching folders at ANY depth.
# Full paths exclude only the specified folders.

EXCLUDED_FOLDERS = [
    "Add-Ons",
    "Assets",
    "Blender_Assets",
    # r"D:\Blender Project Seperated Files\Character\Private",
]

# ==================================


def find_blender():
    if BLENDER_EXE:
        return BLENDER_EXE if Path(BLENDER_EXE).is_file() else None

    root = (
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Blender Foundation"
    )

    installs = sorted(
        root.glob("Blender*/blender.exe"),
        key=lambda p: [int(n) for n in re.findall(r"\d+", p.parent.name)],
    )

    return str(installs[-1]) if installs else shutil.which("blender")


def convert(blender, blend, target):
    """Convert one Blender project to GLB."""

    code = (
        "import bpy\n"
        "if not bpy.data.filepath:\n"
        "    raise RuntimeError('The .blend file did not load')\n"
        f"bpy.ops.export_scene.gltf("
        f"filepath={str(target)!r}, "
        f"export_format='GLB', "
        f"use_visible={VISIBLE_ONLY}, "
        f"export_apply={APPLY_MODIFIERS})\n"
    )

    target.unlink(missing_ok=True)

    result = subprocess.run(
        [
            blender,
            "-b",
            str(blend),
            "--python-exit-code",
            "1",
            "--python-expr",
            code,
        ],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )

    if result.returncode == 0 and target.is_file():
        return None

    target.unlink(missing_ok=True)

    return (result.stdout + result.stderr)[-1500:]


def main():

    source = Path(SOURCE_FOLDER).resolve()
    output = Path(OUTPUT_FOLDER).resolve()

    if not source.is_dir():
        raise SystemExit(f"Source folder not found: {source}")

    if source == output:
        raise SystemExit("Source and output folders cannot be the same.")

    blender = find_blender()

    if not blender:
        raise SystemExit("Blender not found. Check your BLENDER_EXE path.")

    output.mkdir(parents=True, exist_ok=True)

    # Prepare excluded folder names and full paths.
    excluded_names = {
        item.lower() for item in EXCLUDED_FOLDERS if not Path(item).is_absolute()
    }

    excluded_paths = {
        Path(item).resolve() for item in EXCLUDED_FOLDERS if Path(item).is_absolute()
    }

    def should_exclude(folder):

        folder = folder.resolve()

        # Exclude the output folder and everything inside it.
        if folder == output or output in folder.parents:
            return True

        # Exclude explicitly specified full paths.
        if folder in excluded_paths:
            return True

        # Exclude matching folder names at any nesting level.
        if folder.name.lower() in excluded_names:
            return True

        return False

    # Recursively search while pruning excluded directories.
    files = []

    for root, dirs, filenames in os.walk(source):

        current = Path(root)

        dirs[:] = [folder for folder in dirs if not should_exclude(current / folder)]

        for filename in filenames:
            if Path(filename).suffix.lower() == ".blend":
                files.append(current / filename)

    files.sort()

    if not files:
        raise SystemExit(f"No .blend files found in {source}")

    print(f"Blender: {blender}")
    print(f"Source: {source}")
    print(f"Destination: {output}")
    print(f"Excluded folders: {len(EXCLUDED_FOLDERS)}")
    print(f"Found {len(files)} Blender files.\n")

    done = 0
    skipped = 0
    failed = []

    successful_logs = []

    for number, blend in enumerate(files, 1):

        # Preserve source-relative folder names to avoid filename collisions.
        relative = blend.relative_to(source).with_suffix("")
        name = "__".join(relative.parts) + ".glb"

        target = output / name

        print(
            f"[{number}/{len(files)}] {blend.name} -> {name} ... ",
            end="",
            flush=True,
        )

        if (
            SKIP_EXISTING
            and target.is_file()
            and target.stat().st_mtime >= blend.stat().st_mtime
        ):
            skipped += 1
            status = "SKIPPED"
            print(status)

        else:
            error = convert(blender, blend, target)

            if error:
                failed.append((blend, error))
                print("FAILED")
                continue

            done += 1
            status = "CONVERTED"
            print(status)

        # Record successful conversions and skipped files.
        successful_logs.append(
            f"Status: {status}\n"
            f"BLEND Filename: {blend.name}\n"
            f"BLEND Path: {blend}\n"
            f"GLB Filename: {target.name}\n"
            f"GLB Path: {target}\n" + "-" * 70
        )

    # Conversion summary.
    print("\n" + "=" * 50)
    print("CONVERSION SUMMARY")
    print("=" * 50)

    print(f"Total found : {len(files)}")
    print(f"Converted   : {done}")
    print(f"Skipped     : {skipped}")
    print(f"Failed      : {len(failed)}")

    # Save successful conversion log.
    success_log = output / "converted.txt"

    success_log.write_text(
        "\n\n".join(successful_logs),
        encoding="utf-8",
    )

    print(f"\nSuccessful conversion log saved to: {success_log}")

    # Save failure details.
    log = output / "failed.txt"

    if failed:
        log.write_text(
            "\n\n".join(f"=== {path} ===\n{error}" for path, error in failed),
            encoding="utf-8",
        )

        print(f"Failure details saved to: {log}")

    else:
        log.unlink(missing_ok=True)
        print("\nAll conversions completed successfully!")


if __name__ == "__main__":
    main()
