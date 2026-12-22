from dataclasses import dataclass

Cell = tuple[int, int]


@dataclass(frozen=True)
class Scenario:
    width: int
    height: int
    start: Cell
    goal: Cell
    obstacles: frozenset[Cell] = frozenset()

    def __post_init__(self):
        if any(type(n) is not int or not 1 <= n <= 100 for n in (self.width, self.height)):
            raise ValueError("Width and height must be integers from 1 to 100.")
        for cell in (self.start, self.goal, *self.obstacles):
            if (not isinstance(cell, tuple) or len(cell) != 2
                    or any(type(n) is not int for n in cell) or not self.contains(cell)):
                raise ValueError(f"Expected integer coordinates inside the grid, got {cell}.")
        if self.start in self.obstacles or self.goal in self.obstacles:
            raise ValueError("Start and goal must be on open floor.")

    def contains(self, cell: Cell) -> bool:
        x, y = cell
        return 0 <= x < self.width and 0 <= y < self.height
