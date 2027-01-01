def _parse(path):
    key, *rest = path.split(".", 1)
    return key, rest[0]

def execute(col, path, item):
    doc_id, field = _parse(path)
    col.update_one({"_id": doc_id},
                   {"$push": {field: item}},
                   upsert=True)