"""Fixed cell ranking and Stage 1 gates."""


def rank(cell):
    return (cell["lower"], cell["mean"], -cell["theta"], -cell["L"], -cell["H"],
            cell["direction"] == "continuation")


def choose_cell(cells):
    candidates = [cell for cell in cells if cell["n"] >= 200]
    return max(candidates, key=rank) if candidates else None


def gate_failures(cell):
    if cell is None:
        return ["G1"]
    failures = []
    checks = (cell["n"] >= 200, cell["mean"] is not None and cell["mean"] > 0,
              cell["lower"] is not None and cell["lower"] > 0,
              cell["beats"] >= 951, cell["total"] > 0 and cell["concentration"] <= .25,
              all(value is not None and value > 0 for value in cell["half_means"]))
    for i, okay in enumerate(checks, 1):
        if not okay:
            failures.append(f"G{i}")
    return failures
