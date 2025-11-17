import json
import os
from choose_your_own_adventure import (
    load_story, save_story, add_scene, edit_scene_text, delete_scene,
    add_choice, remove_choice, search_scenes
)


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
    p.write_text(json.dumps(data, indent=2))
    return str(p)


def test_add_edit_delete(tmp_path):
    path = make_sample(tmp_path)
    story = load_story(path)
    # add scene
    add_scene(story, "b", "Node B")
    assert "b" in story["scenes"]
    # add choice
    add_choice(story, "start", "to_b", "b")
    assert story["scenes"]["start"]["choices"]["to_b"] == "b"
    # edit
    edit_scene_text(story, "b", "Node B edited")
    assert story["scenes"]["b"]["text"] == "Node B edited"
    # remove choice
    remove_choice(story, "start", "to_b")
    assert "to_b" not in story["scenes"]["start"]["choices"]
    # attempt delete referenced scene without force
    add_choice(story, "start", "to_a", "a")
    try:
        delete_scene(story, "a")
        assert False, "Expected delete_scene to raise for referenced scene"
    except ValueError:
        pass
    # force delete
    delete_scene(story, "a", force=True)
    assert "a" not in story["scenes"]


def test_save_and_backup(tmp_path):
    path = make_sample(tmp_path)
    story = load_story(path)
    add_scene(story, "x", "New")
    save_story(story, path)
    assert os.path.exists(path + ".bak")
    reloaded = load_story(path)
    assert "x" in reloaded["scenes"]


def test_search(tmp_path):
    path = make_sample(tmp_path)
    story = load_story(path)
    results = search_scenes(story, "start")
    assert any(r[0] == "start" for r in results)
