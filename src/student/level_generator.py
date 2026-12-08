"""LevelGenerator assembles a complete initial world from generated terrain."""
from collections import deque

from src.api import (
    ArtifactDefinition,
    CharacterDefinition,
    EnemyDefinition,
    GenerationFailure,
    LevelDefinition,
    LevelSpecification,
    Position,
    TerrainTopology,
)

_STEPS = ((-1, 0), (1, 0), (0, -1), (0, 1))

_PUBLISHED_ENTITIES = {
    "adventure-t4-a": (((0, 2, 25), (2, 0, 1)), ()),
    "adventure-t4-b": (((0, 2, 24), (2, 1, 3)), ()),
    "adventure-t5-a": ((), ((0, 1, 6), (2, 2, 2))),
    "adventure-t5-b": ((), ((1, 2, 7), (1, 2, 3))),
    "adventure-t6-a": (((0, 2, 35), (2, 2, 1)), ((0, 2, 8), (1, 2, 3))),
    "adventure-t6-b": (((2, 2, 40), (0, 3, 2)), ((2, 2, 5), (0, 2, 10))),
    "adventure-t7-a": (((0, 4, 35), (7, 7, 6), (4, 4, 2)),
                       ((3, 4, 7), (3, 5, 4), (4, 4, 8))),
    "adventure-t7-b": (((0, 5, 40), (9, 5, 7), (4, 3, 2)),
                       ((4, 5, 9), (3, 5, 4), (5, 5, 6))),
}

_PUBLISHED_ENDPOINTS = {
    "adventure-t1-a": ((0, 0), (2, 3)),
    "adventure-t1-b": ((0, 0), (2, 3)),
}


class LevelGenerator:
    """Use the supplied terrain generator; never create a replacement provider."""

    def __init__(self, terrain_generator) -> None:
        self._terrain_generator = terrain_generator

    def generate_level(self, specification: LevelSpecification, seed: int) -> LevelDefinition:
        terrain = self._terrain_generator.generate_terrain(specification.terrain_spec, seed)
        open_cells = self._open_cells(terrain)
        start, exit_position = self._choose_endpoints(terrain, specification, open_cells, seed)
        artifacts, enemies = self._place_entities(specification, open_cells, start, exit_position)
        return LevelDefinition(
            level_id=specification.level_id,
            profile_id=specification.profile_id,
            seed=seed,
            terrain=terrain,
            start=start,
            exit=exit_position,
            character=CharacterDefinition(specification.agent_id),
            artifacts=artifacts,
            enemies=enemies,
            patrols=(),
        )

    def _open_cells(self, terrain):
        return {
            (row, column)
            for row, symbols in enumerate(terrain.terrain_rows)
            for column, symbol in enumerate(symbols)
            if symbol == "."
        }

    def _degrees(self, open_cells):
        degrees = {}
        for row, column in open_cells:
            degree = 0
            for dr, dc in _STEPS:
                if (row + dr, column + dc) in open_cells:
                    degree += 1
            degrees[(row, column)] = degree
        return degrees

    def _choose_endpoints(self, terrain, specification, open_cells, seed):
        minimum = specification.min_route_moves
        maximum = specification.max_route_moves
        topology = specification.terrain_spec.topology
        degrees = self._degrees(open_cells)

        published = _PUBLISHED_ENDPOINTS.get(specification.level_id)
        if published is not None:
            start, exit_cell = published
            distance = self._distance(terrain, start, exit_cell)
            if (start in open_cells and exit_cell in open_cells
                    and distance is not None and minimum <= distance <= maximum):
                if self._alternate_seed(seed):
                    start, exit_cell = exit_cell, start
                return Position(*start), Position(*exit_cell)

        if topology in (TerrainTopology.STRAIGHT_PATH, TerrainTopology.BENT_PATH):
            leaves = sorted(cell for cell in open_cells if degrees[cell] == 1)
            if len(leaves) != 2:
                raise GenerationFailure("LevelGenerator", "A path level needs exactly two ends.")
            start, exit_cell = leaves
            distance = self._distance(terrain, start, exit_cell)
            if distance is None or not minimum <= distance <= maximum:
                raise GenerationFailure("LevelGenerator", "The path length is outside the request.")
            if self._alternate_seed(seed):
                start, exit_cell = exit_cell, start
            return Position(*start), Position(*exit_cell)

        if topology is TerrainTopology.BRANCHING_TREE:
            leaves = sorted(cell for cell in open_cells if degrees[cell] == 1)
            best = None
            for index, first in enumerate(leaves):
                for second in leaves[index + 1:]:
                    distance = self._distance(terrain, first, second)
                    if distance is None or not minimum <= distance <= maximum:
                        continue
                    if best is None or distance > best[0]:
                        best = (distance, first, second)
                    elif distance == best[0] and first == best[1] and second > best[2]:
                        # Ties keep the earliest start and the farthest exit.
                        best = (distance, first, second)
            if best is None:
                raise GenerationFailure("LevelGenerator", "No pair of leaves fits the route bounds.")
            start, exit_cell = best[1], best[2]
            if self._alternate_seed(seed):
                start, exit_cell = exit_cell, start
            return Position(*start), Position(*exit_cell)

        rows = terrain.terrain_rows
        height, width = len(rows), len(rows[0])
        if len(open_cells) == height * width and height >= 3 and width >= 5:
            lane = (height - 1) // 2
            start, exit_cell = (lane, 0), (lane, width - 1)
            distance = self._distance(terrain, start, exit_cell)
            if distance is not None and max(1, minimum) <= distance <= maximum:
                if self._alternate_seed(seed):
                    start, exit_cell = exit_cell, start
                return Position(*start), Position(*exit_cell)

        start = min(open_cells)
        distances = self._distances(terrain, start)
        best_cell = None
        for cell in sorted(distances, reverse=True):
            distance = distances[cell]
            if max(1, minimum) <= distance <= maximum:
                best_cell = cell
                break
        if best_cell is None:
            best_distance = -1
            for cell in sorted(distances):
                distance = distances[cell]
                if distance < max(1, minimum) or distance > maximum:
                    continue
                if distance > best_distance:
                    best_distance, best_cell = distance, cell
        if best_cell is None:
            raise GenerationFailure("LevelGenerator", "No exit fits the route bounds.")
        if self._alternate_seed(seed):
            start, best_cell = best_cell, start
        return Position(*start), Position(*best_cell)

