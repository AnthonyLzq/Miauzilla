import warnings

import glfw
import numpy as np
import pyrr
import pytest
from OpenGL.GL import (
    GL_VERTEX_ARRAY_BINDING,
    GL_VIEWPORT,
    GLfloat,
    glGetIntegerv,
    glGetUniformfv,
)

from src import config, rendering
from src import game as game_module
from src.geometry import CUBE_VERTICES


CAMERA_KEY_PRESSES = {"behind": 0, "right": 1, "left": 2}
SIDE_FACING_CAMERA = {"right": [1, 0, 0], "left": [-1, 0, 0]}


@pytest.fixture
def use_camera(press):
    def select(name):
        press(glfw.KEY_ENTER)
        for _ in range(CAMERA_KEY_PRESSES[name]):
            press(glfw.KEY_Q)

    return select


def light_direction(game):
    values = (GLfloat * 3)()
    glGetUniformfv(game.shader.program, game.light_direction_uniform_location, values)
    return list(values)


def camera_eye(game):
    return np.linalg.inv(np.array(game.view))[3][:3]


def tail_gap(game, side):
    """Empty space between the tail and the screen edge, as a fraction of the width."""
    tail_index = game.obstacle_count + 4
    tail_end = np.array([*game.cube_position[tail_index], 1.0]) + [0.0, 0.0, 0.5, 0.0]
    projection = pyrr.matrix44.create_perspective_projection_matrix(
        45, config.WINDOW_WIDTH / config.WINDOW_HEIGHT, 0.1, 1000
    )
    clip = tail_end @ np.array(game.view) @ projection
    screen_x = clip[0] / clip[3]
    return (screen_x + 1) / 2 if side == "right" else (1 - screen_x) / 2


def test_startup_does_not_trigger_glfw_warnings(make_game):
    with warnings.catch_warnings():
        warnings.simplefilter("error", glfw.GLFWError)
        make_game()


def test_shaders_are_compiled_with_a_bound_vertex_array(make_game, monkeypatch):
    # macOS refuses to validate a program when no vertex array is bound.
    bound_arrays = []
    compile_program = rendering.compileProgram

    def record_bound_array(*shaders):
        bound_arrays.append(int(glGetIntegerv(GL_VERTEX_ARRAY_BINDING)))
        return compile_program(*shaders)

    monkeypatch.setattr(rendering, "compileProgram", record_bound_array)
    make_game()

    assert bound_arrays and all(bound_arrays)


def test_camera_key_cycles_behind_right_left(game, press):
    press(glfw.KEY_ENTER)
    eyes = []
    for _ in range(4):
        eyes.append(camera_eye(game))
        press(glfw.KEY_Q)

    expected = [
        config.DEFAULT_CAMERA_EYE,
        config.RIGHT_DIAGONAL_CAMERA_EYE,
        config.LEFT_DIAGONAL_CAMERA_EYE,
        config.DEFAULT_CAMERA_EYE,
    ]
    assert np.allclose(eyes, expected, atol=1e-4)


@pytest.mark.parametrize("name", ["behind", "right", "left"])
def test_camera_stays_still_while_the_cat_moves(game, play, use_camera, monkeypatch, name):
    use_camera(name)
    drawn_views = []
    upload_matrix = game_module.glUniformMatrix4fv

    def record_view(location, count, transpose, matrix):
        if location == game.view_uniform_location:
            drawn_views.append(np.array(matrix).tobytes())
        upload_matrix(location, count, transpose, matrix)

    monkeypatch.setattr(game_module, "glUniformMatrix4fv", record_view)

    play(seconds=0.5, fps=60, held_keys=(glfw.KEY_W, glfw.KEY_A))

    assert len(drawn_views) > 1 and len(set(drawn_views)) == 1


@pytest.mark.parametrize("name", ["right", "left"])
def test_diagonal_cameras_leave_little_space_behind_the_tail(game, use_camera, name):
    use_camera(name)
    assert 0 < tail_gap(game, name) < 0.2

    game._move_cat(0.0, 100.0)
    assert tail_gap(game, name) > 0


@pytest.mark.parametrize("name", ["behind", "right", "left"])
def test_every_light_key_press_changes_the_light(game, use_camera, press, name):
    use_camera(name)
    lights = [light_direction(game)]
    for _ in range(3):
        press(glfw.KEY_E)
        lights.append(light_direction(game))

    assert all(before != after for before, after in zip(lights, lights[1:]))
    assert lights[0] == lights[-1]


@pytest.mark.parametrize("name", ["right", "left"])
def test_default_light_reaches_the_side_facing_the_camera(game, use_camera, name):
    use_camera(name)

    assert np.dot(light_direction(game), SIDE_FACING_CAMERA[name]) > 0.5


def test_behind_camera_is_lit_from_behind_by_default(game, use_camera):
    use_camera("behind")

    assert light_direction(game) == [0.0, 0.0, 1.0]


def test_menu_background_is_lit_from_the_camera_side(game):
    assert np.dot(light_direction(game), SIDE_FACING_CAMERA["right"]) > 0.5


def test_cube_normals_point_out_of_their_faces():
    faces = np.array(CUBE_VERTICES).reshape(6, 4, 8)
    for face in faces:
        outward = face[:, :3].mean(axis=0) * 2
        assert np.allclose(face[:, 5:], outward)


@pytest.mark.parametrize("size", [(0, 0), (0, 360), (640, 0)])
@pytest.mark.parametrize("state", ["menu", "playing", "paused"])
def test_minimized_window_does_not_crash(game, play, press, monkeypatch, state, size):
    if state != "menu":
        press(glfw.KEY_ENTER)
    if state == "paused":
        press(glfw.KEY_P)
    monkeypatch.setattr(glfw, "get_framebuffer_size", lambda _: size)

    play(seconds=0.1, fps=60)


def test_viewport_follows_the_framebuffer_size(game):
    window = game.window.win
    assert glfw.set_window_size_callback(window, None) is None
    assert glfw.set_framebuffer_size_callback(window, None) is not None

    game.window.framebuffer_resize(window, 640, 360)
    for empty_size in [(0, 0), (0, 360), (640, 0)]:
        game.window.framebuffer_resize(window, *empty_size)

    assert list(glGetIntegerv(GL_VIEWPORT)) == [0, 0, 640, 360]
