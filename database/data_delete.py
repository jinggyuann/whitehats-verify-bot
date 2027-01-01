def _parse(path):
    key, *rest = path.split(".", 1)
    return key, rest[0] if rest else None

def execute(col, path):
    doc_id, field = _parse(path)
    if field:
        col.update_one({"_id": doc_id}, {"$unset": {field: ""}})
    else:
        col.delete_one({"_id": doc_id})