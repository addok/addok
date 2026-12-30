# Writing a document store

By default, addok stores the documents in Redis, next to the index. A document store puts them
somewhere else, usually to use less memory. It is a class with four methods.

This one, for example, writes each document in a file. It is a whole store, but only to show how one
works:

```python
from pathlib import Path


class FileStore:

    def __init__(self):
        self.folder = Path('/tmp/addok-documents')
        self.folder.mkdir(exist_ok=True)

    def fetch(self, *keys):
        for key in keys:
            path = self.folder / key.decode()
            if path.exists():
                yield key, path.read_bytes()

    def upsert(self, *docs):
        for key, document in docs:
            (self.folder / key).write_bytes(document)

    def remove(self, *keys):
        for key in keys:
            (self.folder / key).unlink(missing_ok=True)

    def flushdb(self):
        for path in self.folder.iterdir():
            path.unlink()


DOCUMENT_STORE_PYPATH = FileStore
```

You can try it in your [configuration file](config.md#registering-your-custom-config-file). In a
[plugin](writing-a-plugin.md), give its path instead: `'my_plugin.FileStore'`.

## The methods

- **fetch(\*keys)** yields each key with its document. It skips the documents that it does not have.
- **upsert(\*docs)** adds documents, or replaces them. It receives pairs: a key and a document.
- **remove(\*keys)** removes documents. Some of them may not exist.
- **flushdb()** removes everything. Only `addok reset` calls it.

## Good to know

- **The documents are bytes**: addok has already serialized them, with
  [DOCUMENT_SERIALIZER_PYPATH](config.md#document_serializer_pypath-python-path). Give them back as they
  are.
- **The keys are bytes in `fetch`**, as they come from Redis, but text in `upsert` and `remove`.
- **A search fetches many documents at once**, often about a hundred: read them in one request, if your
  database can do it.
- **An import uses several processes**: they write in the store at the same time.

[addok-sqlite-store](https://github.com/addok/addok-sqlite-store) is a complete example.
