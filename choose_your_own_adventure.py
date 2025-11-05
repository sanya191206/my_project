"""Choose-Your-Own-Adventure game engine (stub).

This module provides placeholder functions for a text-based adventure game.
In Ship 3 you will implement the `load_story` and `start_game` functions so
the game can load a small story file and present the first scene.  Additional
features such as menus, replay loops and advanced state management come in
later ships.
"""

import json


def load_story(file_path: str) -> dict:
    """Load a story definition from a JSON file and return it."""
    with open(file_path, "r") as file:
        story = json.load(file)
    return story


def start_game(story: dict) -> None:
    """Print the first scene and ask the player for a single choice."""
    current_scene = "start"
    scene = story[current_scene]

    # Display opening scene
    print(scene["text"])
    print("\nChoices:")
    for choice in scene["choices"]:
        print(f"- {choice}")

    # Ask for one choice
    user_choice = input("\nWhat will you do? ").lower()

    # Handle a single valid or invalid choice
    if user_choice in scene["choices"]:
        next_scene = scene["choices"][user_choice]
        print("\n" + story[next_scene]["text"])
    else:
        print("\nInvalid choice — your journey ends here.")

    # Future features (menus, replay, state) not implemented yet
    raise NotImplementedError("Further gameplay features coming in later ships.")


def main() -> None:
    """Entry point for the adventure game."""
    print("Welcome to the Hunter x Hunter: Whale Island Adventure!")
    story = load_story("data/story.json")
    start_game(story)


if __name__ == "__main__":
    main()
