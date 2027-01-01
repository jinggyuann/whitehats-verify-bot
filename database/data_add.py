def _parse(path):
    key, *rest = path.split(".", 1)
    return key, rest[0]

def execute(col, path, amount=1):
    doc_id, field = _parse(path)
    col.update_one({"_id": doc_id},
                   {"$inc": {field: amount}},
                   upsert=True)