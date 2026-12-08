"""Enemy stores the initial data of one static blocker."""
from src.api import EnemyDefinition, Position


class Enemy:
    """Expose read-only identity, position, and nonnegative encounter penalty."""

    def __init__(self, enemy_id: str, position: Position, encounter_penalty: int) -> None:
        validated = EnemyDefinition(enemy_id, position, encounter_penalty)
        self._enemy_id = validated.enemy_id
        self._position = Position(validated.position.row, validated.position.column)
        self._encounter_penalty = validated.encounter_penalty

    @property
    def enemy_id(self) -> str:
        return self._enemy_id

    @property
    def position(self) -> Position:
        return self._position

    @property
    def encounter_penalty(self) -> int:
        return self._encounter_penalty