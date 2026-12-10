import os
import re
import time
import shutil
import requests
from pathlib import Path

# ============ SETTINGS ============

# Folder containing the GLB files to upload.
SOURCE_FOLDER = r"D:\Blender Project Seperated Files\glb_files_2"

# Original Blender projects folder.
# Used to identify the corresponding .blend file for each GLB.
# BLEND_SOURCE_FOLDER = r"D:\Blender Project Seperated Files"
BLEND_SOURCE_FOLDER = r"D:\Blender Project Seperated Files\Blender"

API_TOKEN = "<SketchFab_Token>"

LICENSE = "by"  # Change to your preferred Sketchfab license.

MAX_SIZE_MB = 100

DELAY_SECONDS = 5

# Maximum processing wait: 30 attempts x 10 seconds.
PROCESSING_ATTEMPTS = 30

# ==================================


API = "https://api.sketchfab.com/v3/models"
MY_MODELS = "https://api.sketchfab.com/v3/me/models"

HEADERS = {"Authorization": f"Token {API_TOKEN}"}

# Automatically created folders.
UPLOADED_FOLDER = "Uploaded"
LARGE_FOLDER = "Large"
ERROR_FOLDER = "Errors"


# ============ FILE NAMING ============


def model_name(path):
    """Convert filename into a Sketchfab-friendly model name."""

    words = re.split(r"[-_\s]+", path.stem)

    return " ".join(w[:1].upper() + w[1:] for w in words if w)[:48].strip()


def unique_destination(folder, filename):
    """Prevent overwriting an existing file."""

    target = folder / filename

    if not target.exists():
        return target

    stem = target.stem
    suffix = target.suffix
    counter = 2

    while True:
        target = folder / f"{stem}_{counter}{suffix}"

        if not target.exists():
            return target

        counter += 1


# ============ LOGGING ============


def write_log(log_file, *details):
    """Write one tab-separated log entry."""

    details = [" ".join(str(item).split()) for item in details]

    with log_file.open("a", encoding="utf-8") as log:
        log.write("\t".join(details) + "\n")


def logged_files(log_file):
    """Read previously recorded original GLB relative paths."""

    if not log_file.is_file():
        return set()

    result = set()

    for line in log_file.read_text(encoding="utf-8").splitlines():
        if line.strip():
            result.add(line.split("\t")[0])

    return result


# ============ BLEND FILE MAPPING ============


def build_blend_mapping(blend_source):
    """
    Match GLB filenames to their original BLEND files.

    Uses the same naming convention as the previous
    blend_to_glb.py converter:

    Character/Human.blend -> Character__Human.glb
    """

    mapping = {}

    if not blend_source.is_dir():
        print(f"WARNING: Blender source folder not found: {blend_source}")
        return mapping

    for blend in blend_source.rglob("*"):

        if not blend.is_file():
            continue

        if blend.suffix.lower() != ".blend":
            continue

        relative = blend.relative_to(blend_source).with_suffix("")

        glb_name = "__".join(relative.parts) + ".glb"

        key = glb_name.casefold()

        if key in mapping:
            print(
                f"WARNING: Duplicate Blender mapping for {glb_name}. "
                "The first match will be used."
            )
            continue

        mapping[key] = blend

    return mapping


# ============ SKETCHFAB API ============


def models_on_sketchfab():
    """Return {model_name: model_url} for existing account models."""

    found = {}
    page = MY_MODELS
    limited = 0

    while page:

        reply = requests.get(page, headers=HEADERS, timeout=60)

        if reply.status_code == 401:
            raise SystemExit("The API token was not accepted. Stopping.")

        if reply.status_code == 429 and limited < 5:
            limited += 1
            time.sleep(60)
            continue

        reply.raise_for_status()

        data = reply.json()

        for model in data["results"]:

            link = f"https://sketchfab.com/models/{model['uid']}"

            found[model["name"].strip().casefold()] = link

        page = data.get("next")

        time.sleep(1)

    return found


def upload(path):
    """Upload one GLB file with rate-limit retries."""

    data = {
        "name": model_name(path),
        "isPublished": "true",
        "license": LICENSE,
        "isInspectable": "true",
    }

    for attempt in range(1, 6):

        with path.open("rb") as model:

            response = requests.post(
                API,
                headers=HEADERS,
                data=data,
                files={"modelFile": (path.name, model)},
                timeout=(30, 900),
            )

        if response.status_code != 429 or attempt == 5:
            return response

        retry_after = response.headers.get("Retry-After", "")

        wait = int(retry_after) if retry_after.isdigit() else 60 * attempt

        print(f"rate limited, waiting {wait}s ... ", end="", flush=True)

        time.sleep(wait)


def processing_status(uid):
    """
    Wait for Sketchfab processing to finish.

    Returns:
        SUCCEEDED
        FAILED
        TIMEOUT
    """

    for _ in range(PROCESSING_ATTEMPTS):

        time.sleep(10)

        try:

            reply = requests.get(f"{API}/{uid}", headers=HEADERS, timeout=30)

            reply.raise_for_status()

            state = reply.json()["status"]["processing"].upper()

        except Exception:
            continue

        if state in ("SUCCEEDED", "FAILED"):
            return state

    return "TIMEOUT"


# ============ FILE ORGANIZATION ============


def move_file(source, destination_folder):
    """
    Move GLB into the appropriate category folder.
    Avoid overwriting existing files.
    """

    destination_folder.mkdir(parents=True, exist_ok=True)

    target = unique_destination(destination_folder, source.name)

    shutil.move(str(source), str(target))

    return target


# ============ MAIN ============


def main():

    source = Path(SOURCE_FOLDER).resolve()

    blend_source = Path(BLEND_SOURCE_FOLDER).resolve()

    if not source.is_dir():
        raise SystemExit(f"GLB source folder not found: {source}")

    if API_TOKEN == "paste-your-token-here":
        raise SystemExit("Put your Sketchfab API token in API_TOKEN first.")

    # Create category folders.
    uploaded_folder = source / UPLOADED_FOLDER
    large_folder = source / LARGE_FOLDER
    error_folder = source / ERROR_FOLDER

    for folder in (uploaded_folder, large_folder, error_folder):
        folder.mkdir(parents=True, exist_ok=True)

    # Log files.
    uploaded_log = source / "uploaded.txt"
    error_log = source / "errors.txt"
    size_log = source / "too_large.txt"

    # Build original BLEND file mapping.
    print("Building BLEND file mapping...")

    blend_mapping = build_blend_mapping(blend_source)

    print(f"Found {len(blend_mapping)} original BLEND files.\n")

    # Read previously uploaded records.
    done = logged_files(uploaded_log)

    # Read previously categorized large/error records.
    large_done = logged_files(size_log)
    error_done = logged_files(error_log)

    # Find GLB files, excluding category folders.
    excluded_folders = {
        UPLOADED_FOLDER.casefold(),
        LARGE_FOLDER.casefold(),
        ERROR_FOLDER.casefold(),
    }

    models = sorted(
        p
        for p in source.rglob("*")
        if p.is_file()
        and p.suffix.lower() == ".glb"
        and not any(
            part.casefold() in excluded_folders for part in p.relative_to(source).parts
        )
    )

    # Use relative paths as unique file identifiers.
    waiting = [
        p
        for p in models
        if p.relative_to(source).as_posix() not in done
        and p.relative_to(source).as_posix() not in large_done
        and p.relative_to(source).as_posix() not in error_done
    ]

    # Check existing Sketchfab models to avoid duplicates.
    online = {}

    if waiting:

        try:
            online = models_on_sketchfab()

        except Exception as error:

            print(f"WARNING: Could not retrieve Sketchfab models: {error}")

            print("Previously uploaded log entries will still be respected.\n")

    # Counters.
    uploaded = 0
    skipped_online = 0
    failed = 0
    too_large = 0

    pause = False

    print(f"Found {len(models)} GLB files.")
    print(f"Already logged: {len(done)} uploaded.")
    print(
        f"Already categorized: {len(large_done)} large, " f"{len(error_done)} errors."
    )
    print(f"Remaining to process: {len(waiting)}\n")

    # ============ UPLOAD LOOP ============

    for number, path in enumerate(waiting, 1):

        file_name = path.relative_to(source).as_posix()

        original_glb_path = str(path)

        # Match the original BLEND file.
        blend_path = blend_mapping.get(path.name.casefold())

        original_blend_path = str(blend_path) if blend_path else "NOT FOUND"

        print(f"[{number}/{len(waiting)}] {file_name} ... ", end="", flush=True)

        try:

            # Check file size before uploading.
            size_mb = path.stat().st_size / (1024 * 1024)

            if size_mb > MAX_SIZE_MB:

                destination = move_file(path, large_folder)

                write_log(
                    size_log,
                    file_name,
                    original_glb_path,
                    original_blend_path,
                    f"{size_mb:.2f} MB",
                    str(destination),
                )

                too_large += 1

                print("TOO LARGE -> moved to Large")
                continue

            # Check if model already exists online.
            existing_link = online.get(model_name(path).casefold())

            if existing_link:

                destination = move_file(path, uploaded_folder)

                write_log(
                    uploaded_log,
                    file_name,
                    original_glb_path,
                    original_blend_path,
                    existing_link,
                    str(destination),
                    "ALREADY ON SKETCHFAB",
                )

                skipped_online += 1

                print("ALREADY ON SKETCHFAB -> moved to Uploaded")
                continue

            # Respect upload delay.
            if pause:
                time.sleep(DELAY_SECONDS)

            pause = True

            response = upload(path)

            if response.status_code == 401:
                raise SystemExit("\nThe API token was not accepted. Stopping.")

            if response.status_code == 429:
                raise SystemExit(
                    "\nSketchfab is still limiting requests. " "Run again later."
                )

            # File exceeds Sketchfab's upload limit.
            if response.status_code == 413:

                destination = move_file(path, large_folder)

                write_log(
                    size_log,
                    file_name,
                    original_glb_path,
                    original_blend_path,
                    f"{size_mb:.2f} MB (rejected by Sketchfab)",
                    str(destination),
                )

                too_large += 1

                print("REJECTED AS TOO LARGE -> moved to Large")
                continue

            if response.status_code not in (200, 201):

                raise RuntimeError(
                    f"HTTP {response.status_code}: " f"{response.text[:500]}"
                )

            # Upload accepted.
            uid = response.json()["uid"]

            url = f"https://sketchfab.com/models/{uid}"

            print("uploaded, checking processing... ", end="", flush=True)

            state = processing_status(uid)

            # Processing failed or timed out.
            if state != "SUCCEEDED":

                raise RuntimeError(f"Processing {state}: {url}")

            # Successfully processed.
            destination = move_file(path, uploaded_folder)

            write_log(
                uploaded_log,
                file_name,
                original_glb_path,
                original_blend_path,
                url,
                str(destination),
                "UPLOADED SUCCESSFULLY",
            )

            uploaded += 1

            print("SUCCESS -> moved to Uploaded")

        except SystemExit:
            raise

        except requests.RequestException as error:

            # Move failed GLB into Errors.
            destination = move_file(path, error_folder)

            write_log(
                error_log,
                file_name,
                original_glb_path,
                original_blend_path,
                f"Connection/API error: {error}",
                str(destination),
            )

            failed += 1

            print("FAILED -> moved to Errors")

        except Exception as error:

            # Move failed GLB into Errors.
            destination = move_file(path, error_folder)

            write_log(
                error_log,
                file_name,
                original_glb_path,
                original_blend_path,
                str(error),
                str(destination),
            )

            failed += 1

            print("FAILED -> moved to Errors")

    # ============ SUMMARY ============

    print("\n" + "=" * 55)
    print("SKETCHFAB UPLOAD SUMMARY")
    print("=" * 55)

    print(f"Total discovered       : {len(models)}")
    print(f"Uploaded successfully  : {uploaded}")
    print(f"Already online         : {skipped_online}")
    print(f"Too large              : {too_large}")
    print(f"Failed                 : {failed}")

    print("\nFiles organized into:")
    print(f"Uploaded: {uploaded_folder}")
    print(f"Large   : {large_folder}")
    print(f"Errors  : {error_folder}")

    print("\nLogs:")
    print(f"Uploaded: {uploaded_log}")
    print(f"Too large: {size_log}")
    print(f"Errors: {error_log}")

    print("\nProcessing completed!")


if __name__ == "__main__":
    main()
