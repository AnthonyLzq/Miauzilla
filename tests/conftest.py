import os

os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import glfw
import pygame
import pytest

from src.game import Game


@pytest.fixture
def make_game(monkeypatch):
    create_window = glfw.create_window

    def create_hidden_window(*args):
        glfw.window_hint(glfw.VISIBLE, glfw.FALSE)
        return create_window(*args)

    monkeypatch.setattr(glfw, "create_window", create_hidden_window)
    yield Game
    pygame.quit()
    glfw.terminate()


@pytest.fixture
def game(make_game):
    return make_game()


@pytest.fixture
def press(game):
    def press_key(key):
        game.window.key_event(game.window.win, key, 0, glfw.PRESS, 0)

    return press_key


@pytest.fixture
def play(game, monkeypatch):
    """Run the real game loop for some simulated time at a fixed frame rate."""

    def run(seconds, fps, held_keys=(), tapped_keys=()):
        clock = {"time": 0.0, "frames": 0}
        pending_taps = set(tapped_keys)

        def finish_frame(window):
            clock["frames"] += 1
            clock["time"] = clock["frames"] / fps
            if clock["frames"] > round(seconds * fps):
                glfw.set_window_should_close(window, True)

        def get_key(window, key):
            # Sticky keys report a tap as pressed only the first time they are read.
            if clock["frames"] > 0 and key in pending_taps:
                pending_taps.remove(key)
                return glfw.PRESS
            return glfw.PRESS if key in held_keys else glfw.RELEASE

        monkeypatch.setattr(glfw, "get_time", lambda: clock["time"])
        monkeypatch.setattr(glfw, "swap_buffers", finish_frame)
        monkeypatch.setattr(glfw, "get_key", get_key)
        game.last_frame_time = 0.0
        game.run()

    return run
