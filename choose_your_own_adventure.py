"""Choose-Your-Own-Adventure game engine: Hunter x Hunter Edition.

This module loads a story file and allows the player to explore scenes through
text-based choices. In this version, the player can loop through scenes, make
choices, and reach an ending without needing to rerun the program.
"""

import json


def load_story(file_path: str) -> dict:
    """Load a story definition from a JSON file."""
    with open(file_path, "r", encoding="utf-8") as file:
        story = json.load(file)
    return story


def start_game(story: dict) -> None:
    """Run the main game loop for the adventure."""
    current_scene = "start"

    while True:
        scene = story[current_scene]
        print("\n" + "-" * 60)
        print(scene["text"])
        print("-" * 60)

        # If there are no choices, this is an ending
        if not scene["choices"]:
            print("\nYour adventure has come to an end.")
            restart = input("Would you like to play again? (yes/no): ").strip().lower()
            if restart == "yes":
                current_scene = "start"
                continue
            else:
                print("\nThanks for playing Hunter x Hunter: Whale Island Adventure!")
                break

        # Show available choices
        print("\nWhat will you do?")
        for choice in scene["choices"]:
            print(f"- {choice}")

        # Handle user input safely
        user_choice = input("\nEnter your choice: ").strip()
        if user_choice in scene["choices"]:
            current_scene = scene["choices"][user_choice]
        else:
            print("\n❌ Invalid choice! Please try again.")


def main() -> None:
    """Entry point for the adventure game."""
    print("🌊 Welcome to the Hunter x Hunter: Whale Island Adventure! 🌊")
    print("Embark on a journey to become a Hunter — every choice matters.\n")

    story = load_story("data/story.json")
    start_game(story)


if __name__ == "__main__":
    main()
