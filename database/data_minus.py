from .data_add import execute as _add

def execute(col, path, amount=1):
    # reuse data_add with negative amount
    return _add(col, path, -amount)