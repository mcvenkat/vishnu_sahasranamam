import random
import string

def generate_word_search(names, size=10):
    """
    Generates a 10x10 wordsearch puzzle with given names inserted.
    Words may be horizontal, vertical, diagonal, or backwards.
    """
    grid = [['' for _ in range(size)] for _ in range(size)]

    # Directions: (dx, dy)
    directions = [
        (0, 1),   # → right
        (1, 0),   # ↓ down
        (1, 1),   # ↘ diagonal
        (-1, 1),  # ↗ diagonal
        (0, -1),  # ← left
        (-1, 0),  # ↑ up
        (-1, -1), # ↖
        (1, -1)   # ↙
    ]

    for word in names:
        word = word.upper().replace(" ", "")
        placed = False

        # Attempt 100 times to place word
        for _ in range(100):
            dir_x, dir_y = random.choice(directions)
            start_x = random.randint(0, size-1)
            start_y = random.randint(0, size-1)

            end_x = start_x + dir_x * (len(word)-1)
            end_y = start_y + dir_y * (len(word)-1)

            # Check bounds
            if not (0 <= end_x < size and 0 <= end_y < size):
                continue

            # Check if path is free
            collision = False
            for i in range(len(word)):
                nx = start_x + dir_x*i
                ny = start_y + dir_y*i
                if grid[nx][ny] not in ('', word[i]):
                    collision = True
                    break

            if collision:
                continue

            # Place the word
            for i in range(len(word)):
                nx = start_x + dir_x*i
                ny = start_y + dir_y*i
                grid[nx][ny] = word[i]

            placed = True
            break

        if not placed:
            print(f"Failed to place: {word}")

    # Fill empty cells
    for i in range(size):
        for j in range(size):
            if grid[i][j] == '':
                grid[i][j] = random.choice(string.ascii_uppercase)

    return grid
