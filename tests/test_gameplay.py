import glfw
import pyrr
import pytest

from src import config


FAR_LANE_X = 100.0


def place_obstacles(game, z, x=FAR_LANE_X):
    for index in range(game.obstacle_count):
        game.cube_position[index] = pyrr.Vector3([x, config.OBSTACLE_SPAWN_Y, z])


@pytest.mark.parametrize("fps", [30, 60, 120, 240])
def test_obstacle_speed_does_not_depend_on_the_frame_rate(game, play, fps):
    place_obstacles(game, z=-50.0)
    game.start_game()

    play(seconds=1, fps=fps)

    assert game.cube_position[0][2] == pytest.approx(-50.0 + config.OBSTACLE_SPEED, abs=0.01)


@pytest.mark.parametrize("fps", [10, 30, 60, 240])
@pytest.mark.parametrize("held_keys", [(), (glfw.KEY_W,)])
def test_obstacle_in_front_of_the_cat_is_hit_once_at_any_frame_rate(game, play, fps, held_keys):
    place_obstacles(game, z=-50.0)
    game.cube_position[0] = pyrr.Vector3([0.0, config.OBSTACLE_SPAWN_Y, -15.0])
    game.start_game()

    play(seconds=2, fps=fps, held_keys=held_keys)

    assert game.score == 1


@pytest.mark.parametrize("start_z", [-9.1, -9.15, -10.1, -10.15])
def test_low_frame_rate_does_not_skip_a_collision(game, play, start_z):
    place_obstacles(game, z=-90.0)
    game.cube_position[0] = pyrr.Vector3([0.0, config.OBSTACLE_SPAWN_Y, start_z])
    game.start_game()

    play(seconds=2, fps=10, held_keys=(glfw.KEY_W,))

    assert game.score == 1


@pytest.mark.parametrize("fps", [30, 60, 120])
def test_short_tap_moves_the_cat_for_one_whole_frame(game, play, fps):
    place_obstacles(game, z=-90.0)
    game.start_game()
    start_x = game.cube_position[game.obstacle_count][0]

    play(seconds=0.5, fps=fps, tapped_keys=(glfw.KEY_D,))

    moved = game.cube_position[game.obstacle_count][0] - start_x
    assert moved == pytest.approx(config.CAT_MOVE_SPEED / fps, abs=1e-4)


def test_obstacles_do_not_jump_after_a_long_stall(game, play):
    place_obstacles(game, z=-50.0)
    game.start_game()

    play(seconds=5, fps=0.2)

    moved = game.cube_position[0][2] + 50.0
    assert 0 < moved <= config.OBSTACLE_SPEED * config.MAX_FRAME_TIME + 0.01


@pytest.mark.parametrize("state", ["menu", "paused"])
def test_obstacles_wait_while_the_game_is_not_running(game, play, press, state):
    place_obstacles(game, z=-50.0)
    if state == "paused":
        press(glfw.KEY_ENTER)
        press(glfw.KEY_P)

    play(seconds=1, fps=60)

    assert game.cube_position[0][2] == pytest.approx(-50.0)
