def _parse(path):
    key, *rest = path.split(".", 1)
    return key, rest[0] if rest else None

def execute(col, path, value):
    doc_id, field = _parse(path)
    if field:
        col.update_one({"_id": doc_id},
                       {"$set": {field: value}},
                       upsert=True)
    else:
        doc = value if isinstance(value, dict) else {"value": value}
        doc["_id"] = doc_id
        col.replace_one({"_id": doc_id}, doc, upsert=True)