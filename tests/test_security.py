import json
import os
from choose_your_own_adventure import load_story, save_story
import security


def make_sample(tmp_path):
    data = {
        "version": 1,
        "start": "start",
        "scenes": {
            "start": {"text": "Start node", "choices": {"go": "a"}},
            "a": {"text": "Node A", "choices": {}}
        }
    }
    p = tmp_path / "story.json"
    p.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return str(p)


def test_checksum_and_tamper_detection(tmp_path):
    path = make_sample(tmp_path)
    # compute checksum and write it
    ch = security.checksum_for_file(path)
    security.checksum_write(path, ch)
    # verify is OK
    assert security.verify_checksum_file(path) is True
    # tamper the file
    with open(path, "r+", encoding="utf-8") as f:
        txt = f.read()
    txt = txt.replace("Node A", "Node A tampered")
    with open(path, "w", encoding="utf-8") as f:
        f.write(txt)
    # verify should now be False
    assert security.verify_checksum_file(path) is False


def test_save_refuses_on_dangling(tmp_path):
    path = make_sample(tmp_path)
    story = load_story(path)
    # add a choice pointing to missing scene
    story["scenes"]["start"]["choices"]["to_missing"] = "missing_scene"
    # saving should raise ValueError for dangling references
    try:
        save_story(story, path)
        assert False, "Expected save_story to raise ValueError on dangling references"
    except ValueError:
        pass
