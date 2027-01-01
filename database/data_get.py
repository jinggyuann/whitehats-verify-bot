def _parse(path):
    key, *rest = path.split(".", 1)
    return key, rest[0] if rest else None

def execute(col, path):
    doc_id, field = _parse(path)
    doc = col.find_one({"_id": doc_id})
    if not doc:
        return None
    doc.pop("_id", None)
    if not field:
        return doc
    # traverse nested
    parts = field.split(".")
    val = doc
    for p in parts:
        if not isinstance(val, dict) or p not in val:
            return None
        val = val[p]

    if val is None: return
    return val