"""
Choose-Your-Own-Adventure — Ship 6 (Security + Validation)

Enhancements from Ship 5:
- Input validation on scene IDs, labels, and text
- File integrity checks via security.py (SHA-256)
- Save protection: refuse overwrite if integrity mismatch unless user chooses a recovery path
- Safe saving with .bak and .tmp and atomic replace
- Admin prompts include recovery options when integrity fails
- CLI help (basic) and confirmed deletes
"""

import json
import os
import shutil
import re
from typing import List, Tuple
from pathlib import Path

# local security helpers
import security

# ----------------------------
# Validation helpers
# ----------------------------

SCENE_ID_RE = re.compile(r"^[a-zA-Z0-9_-]+$")  # allowed characters for scene ids
CHOICE_LABEL_MAX = 80


def validate_scene_id(sid: str) -> str:
    sid = sid.strip()
    if not sid:
        raise ValueError("Scene id cannot be empty.")
    if not SCENE_ID_RE.match(sid):
        raise ValueError("Scene id must match ^[a-zA-Z0-9_-]+$ (letters, numbers, underscore, hyphen).")
    return sid


def validate_text_field(text: str) -> str:
    t = text.strip()
    if not t:
        raise ValueError("Text cannot be empty.")
    return t


def validate_choice_label(label: str) -> str:
    lbl = label.strip()
    if not lbl:
        raise ValueError("Choice label cannot be empty.")
    if len(lbl) > CHOICE_LABEL_MAX:
        raise ValueError(f"Choice label too long (max {CHOICE_LABEL_MAX} chars).")
    return lbl


# ----------------------------
# File I/O + Safe Save (enforced)
# ----------------------------

def load_story(path: str) -> dict:
    """Load story and return dict. Attaches _integrity_ok flag to the returned dictionary."""
    p = Path(path)
    raw = json.loads(p.read_text(encoding="utf-8"))
    # basic structural validation
    if "version" not in raw or "start" not in raw or "scenes" not in raw:
        raise ValueError("Story file missing required keys: 'version','start','scenes'.")
    # integrity check (uses security.verify_checksum_file)
    integrity_ok = security.verify_checksum_file(path)
    raw["_integrity_ok"] = integrity_ok
    return raw


def save_story(story: dict, path: str, force_overwrite=False) -> None:
    """
    Safe save with integrity enforcement.
    If an existing checksum file exists and verification fails, refuse to overwrite unless force_overwrite=True.
    After successful write, update checksum file.
    """
    # Ensure we don't persist internal flags
    story_to_write = {k: v for k, v in story.items() if not k.startswith("_")}

    # Validate that there are no dangling references before saving
    dangling = find_dangling_references(story_to_write)
    if dangling:
        raise ValueError(f"Cannot save: dangling references found: {dangling}")

    # If checksum exists and mismatch, block unless forced
    checksum_exists = Path(path + ".sha256").exists()
    if checksum_exists and not security.verify_checksum_file(path) and not force_overwrite:
        raise RuntimeError("Integrity check failed: stored checksum does not match file content. Use recovery in Admin.")

    # Safe write steps
    backup = path + ".bak"
    tmp = path + ".tmp"
    if os.path.exists(path):
        shutil.copy(path, backup)

    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(story_to_write, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())

    os.replace(tmp, path)

    # compute checksum and write checksum file
    checksum_hex = security.sha256_of_bytes(security.canonical_json_bytes(story_to_write))
    security.checksum_write(path, checksum_hex)


# ----------------------------
# Graph validation helpers
# ----------------------------

def find_dangling_references(story: dict) -> List[Tuple[str, str]]:
    """
    Return list of (from_scene, choice_label) pairs that point to non-existent scenes.
    """
    scenes = story["scenes"]
    dangling = []
    for sid, scene in scenes.items():
        for label, dest in scene.get("choices", {}).items():
            if dest not in scenes:
                dangling.append((sid, label))
    return dangling


def scene_exists(story: dict, sid: str) -> bool:
    return sid in story["scenes"]


def referenced_by(story: dict, sid: str) -> List[Tuple[str, str]]:
    refs = []
    for s, scene in story["scenes"].items():
        for label, dest in scene.get("choices", {}).items():
            if dest == sid:
                refs.append((s, label))
    return refs


# ----------------------------
# CRUD (with validation and safety)
# ----------------------------

def add_scene(story: dict, sid: str, text: str) -> None:
    sid = validate_scene_id(sid)
    text = validate_text_field(text)
    if scene_exists(story, sid):
        raise ValueError(f"Scene '{sid}' already exists.")
    story["scenes"][sid] = {"text": text, "choices": {}}


def edit_scene_text(story: dict, sid: str, new_text: str) -> None:
    sid = sid.strip()
    new_text = validate_text_field(new_text)
    if not scene_exists(story, sid):
        raise ValueError(f"Scene '{sid}' not found.")
    story["scenes"][sid]["text"] = new_text


def delete_scene(story: dict, sid: str, force: bool = False) -> None:
    sid = sid.strip()
    if sid == story["start"]:
        raise ValueError("Cannot delete the start scene.")
    if not scene_exists(story, sid):
        raise ValueError(f"Scene '{sid}' not found.")
    refs = referenced_by(story, sid)
    if refs and not force:
        raise ValueError(f"Scene '{sid}' is referenced by other scenes: {refs}")
    # remove incoming choices if forced
    if force:
        for s in list(story["scenes"].keys()):
            to_remove = [label for label, dest in story["scenes"][s].get("choices", {}).items() if dest == sid]
            for label in to_remove:
                del story["scenes"][s]["choices"][label]
    del story["scenes"][sid]


def add_choice(story: dict, sid: str, label: str, dest: str) -> None:
    sid = sid.strip()
    label = validate_choice_label(label)
    dest = dest.strip()
    if not scene_exists(story, sid):
        raise ValueError(f"Scene '{sid}' not found.")
    if label in story["scenes"][sid]["choices"]:
        raise ValueError("Choice label already exists for this scene.")
    # We allow adding a choice pointing to a non-existent scene, but find_dangling_references will catch it at save time
    story["scenes"][sid]["choices"][label] = dest


def remove_choice(story: dict, sid: str, label: str) -> None:
    sid = sid.strip()
    label = label.strip()
    if not scene_exists(story, sid):
        raise ValueError(f"Scene '{sid}' not found.")
    if label not in story["scenes"][sid]["choices"]:
        raise ValueError("Choice label not found.")
    del story["scenes"][sid]["choices"][label]


def search_scenes(story: dict, query: str) -> List[Tuple[str, str]]:
    q = query.strip().lower()
    results = []
    for sid, scene in story["scenes"].items():
        if q in sid.lower() or q in scene.get("text", "").lower():
            snippet = scene.get("text", "")[:120].replace("\n", " ")
            results.append((sid, snippet))
    return results


# ----------------------------
# Play mode (unchanged semantics, input-sanitized)
# ----------------------------

def start_game(story: dict) -> None:
    current = story["start"]
    print("\nEntering Play Mode. Type 'quit' at any prompt to return to main menu.\n")
    while True:
        scene = story["scenes"].get(current)
        if scene is None:
            print(f"ERROR: scene '{current}' not found. Exiting play.")
            return
        print("\n" + "="*60)
        print(scene["text"])
        print("="*60)
        if not scene.get("choices"):
            print("\n--- THE END ---")
            again = input("Play again? (y/n): ").strip().lower()
            if again.startswith("y"):
                current = story["start"]
                continue
            else:
                return
        print("\nChoices:")
        for label in scene["choices"]:
            print(f"- {label}")
        choice = input("\nEnter choice: ").strip()
        if choice.lower() == "quit":
            print("Leaving play mode.")
            return
        # try exact, then case-insensitive or partial
        if choice in scene["choices"]:
            current = scene["choices"][choice]
            continue
        matched = None
        for label in scene["choices"]:
            if choice.lower() == label.lower() or choice.lower() in label.lower():
                matched = label
                break
        if matched:
            current = scene["choices"][matched]
        else:
            print("Invalid choice. Please type exactly as one of the choices shown.")


# ----------------------------
# Admin CLI with integrity recovery prompts
# ----------------------------

def input_nonempty(prompt: str) -> str:
    while True:
        v = input(prompt).strip()
        if v:
            return v
        print("Please enter a non-empty value.")


def handle_integrity_failure(story_path: str) -> None:
    """
    If integrity fails, present recovery options:
    1) Overwrite anyway (force save)
    2) Restore from backup (story.json.bak)
    3) Cancel (do nothing)
    """
    print("\n*** INTEGRITY WARNING ***")
    print("The checksum for the story file does not match its contents.")
    print("This may indicate a corrupted or tampered file.")
    print("Choose a recovery action:")
    print("1) Overwrite existing file with new data (force save) -- this will update checksum")
    print("2) Restore from latest backup (story.json.bak) if available")
    print("3) Cancel and return to Admin menu")
    choice = input("Choose 1/2/3: ").strip()
    return choice


def admin_menu(story: dict, story_path: str) -> None:
    print("\nEntering Admin Mode. Changes are in-memory until you 'Save changes'.")
    while True:
        print("\n--- ADMIN MENU ---")
        print("h) Help")
        print("1) Add scene")
        print("2) Edit scene text")
        print("3) Delete scene")
        print("4) Add choice")
        print("5) Remove choice")
        print("6) Search scenes")
        print("7) Save changes")
        print("8) Return to main menu")
        opt = input("Option: ").strip()
        if opt.lower() == "h":
            print("\nAdmin help:")
            print("- Add/Edit/Delete scenes and choices safely.")
            print("- Save will validate graph and create a backup + checksum.")
            print("- If an integrity mismatch is detected Save will offer recovery options.")
            continue
        try:
            if opt == "1":
                sid = input_nonempty("New scene id (letters/numbers/_/- only): ")
                sid = validate_scene_id(sid)
                text = input_nonempty("Scene text: ")
                add_scene(story, sid, text)
                print(f"Scene '{sid}' added.")
            elif opt == "2":
                sid = input_nonempty("Scene id to edit: ")
                if not scene_exists(story, sid):
                    print("Scene not found.")
                    continue
                new_text = input_nonempty("New text: ")
                edit_scene_text(story, sid, new_text)
                print("Scene updated.")
            elif opt == "3":
                sid = input_nonempty("Scene id to delete: ")
                if not scene_exists(story, sid):
                    print("Scene not found.")
                    continue
                refs = referenced_by(story, sid)
                if refs:
                    print("Warning: referenced by:", refs)
                confirm = input(f"Confirm delete '{sid}'? (yes/no): ").strip().lower()
                if confirm.startswith("y"):
                    try:
                        delete_scene(story, sid, force=True)
                        print("Deleted.")
                    except Exception as e:
                        print("Error deleting:", e)
                else:
                    print("Cancelled.")
            elif opt == "4":
                sid = input_nonempty("Scene id to add choice to: ")
                label = input_nonempty("Choice label (what player types): ")
                dest = input_nonempty("Destination scene id: ")
                label = validate_choice_label(label)
                add_choice(story, sid, label, dest)
                if not scene_exists(story, dest):
                    print(f"Warning: destination '{dest}' does not exist.")
                print("Choice added.")
            elif opt == "5":
                sid = input_nonempty("Scene id: ")
                label = input_nonempty("Choice label to remove: ")
                remove_choice(story, sid, label)
                print("Choice removed.")
            elif opt == "6":
                q = input_nonempty("Search query (id or text): ")
                results = search_scenes(story, q)
                if not results:
                    print("No results.")
                else:
                    for sid, snippet in results:
                        print(f"- {sid}: {snippet}")
            elif opt == "7":
                # attempt to save: if integrity mismatch blocks, offer recovery
                try:
                    story["version"] = int(story.get("version", 1)) + 1
                    save_story(story, story_path, force_overwrite=False)
                    print(f"Saved. Backup at {story_path}.bak")
                except RuntimeError as e:
                    print("Integrity check failed:", e)
                    action = handle_integrity_failure(story_path)
                    if action == "1":
                        print("Forcing overwrite (this will update checksum).")
                        try:
                            save_story(story, story_path, force_overwrite=True)
                            print("Forced save complete.")
                        except Exception as ex:
                            print("Forced save failed:", ex)
                    elif action == "2":
                        bak = story_path + ".bak"
                        if os.path.exists(bak):
                            shutil.copy(bak, story_path)
                            print(f"Restored backup from {bak}. Please reload the story if you want to edit it.")
                            # update checksum file to match restored file
                            try:
                                ch = security.checksum_for_file(story_path)
                                security.checksum_write(story_path, ch)
                                print("Checksum updated to restored file.")
                            except Exception as ex:
                                print("Failed to update checksum:", ex)
                        else:
                            print("No backup found.")
                    else:
                        print("Save cancelled.")
                except Exception as ex:
                    print("Error saving:", ex)
            elif opt == "8":
                return
            else:
                print("Pick a valid option (h,1-8).")
        except Exception as e:
            print("Error:", e)


# ----------------------------
# Main menu
# ----------------------------

def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    story_path = os.path.join(script_dir, "data", "story.json")
    try:
        story = load_story(story_path)
        if not story.get("_integrity_ok", True):
            print("WARNING: story checksum mismatch detected. Admin Save will be blocked until recovery.")
    except Exception as e:
        print("Failed to load story:", e)
        return

    while True:
        print("\n=== Hunter × Hunter — Yorknew CYOA (Ship 6) ===")
        print("1) Play story")
        print("2) Admin mode (edit story)")
        print("3) Help")
        print("4) Exit")
        opt = input("Choose: ").strip()
        if opt == "1":
            start_game(story)
        elif opt == "2":
            admin_menu(story, story_path)
            # reload after admin in case saved/changed
            try:
                story = load_story(story_path)
            except Exception as e:
                print("Error reloading story:", e)
        elif opt == "3":
            print("\nHelp:")
            print("- Play story: run the interactive story.")
            print("- Admin mode: edit scenes and choices (must Save to persist).")
            print("- The program keeps a checksum file (story.json.sha256) to detect tampering.")
            print("- Safe saving: .bak and .tmp are used. If integrity mismatch occurs, Admin Save will provide recovery options.")
        elif opt == "4":
            print("Goodbye.")
            return
        else:
            print("Invalid option. Choose 1, 2, 3, or 4.")


if __name__ == "__main__":
    main()
