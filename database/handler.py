import os
from dotenv import load_dotenv
from pymongo import MongoClient, errors
import dns.resolver
import json
from settings_loader import settingsRetrieve

load_dotenv()
URI        = os.getenv("MONGO_URI")
DB_NAME    = os.getenv("MONGO_DB_NAME", "testing_database")
COL_NAME   = os.getenv("MONGO_COLLECTION", "data")

settingsdb = settingsRetrieve("database")
if settingsdb == "test":
    DB_NAME = "testing_database"

resolver = dns.resolver.Resolver(configure=False)
resolver.nameservers = ["8.8.8.8", "1.1.1.1"]
dns.resolver.default_resolver = resolver

_client   = MongoClient(URI)
_db       = _client[DB_NAME]
_collection = _db[COL_NAME]

from .data_set    import execute as _set
from .data_delete import execute as _delete
from .data_push   import execute as _push
from .data_pull   import execute as _pull
from .data_add    import execute as _add
from .data_minus  import execute as _minus
from .data_get    import execute as _get

class DBHandler:
    def __init__(self, collection):
        self.col = collection

    def set(self, path, value):
        return _set(self.col, path, value)

    def delete(self, path):
        return _delete(self.col, path)

    def push(self, path, item):
        return _push(self.col, path, item)

    def pull(self, path, item):
        return _pull(self.col, path, item)

    def add(self, path, amount=1):
        return _add(self.col, path, amount)

    def minus(self, path, amount=1):
        return _minus(self.col, path, amount)

    def get(self, path):
        return _get(self.col, path)

# singleton
db = DBHandler(_collection)