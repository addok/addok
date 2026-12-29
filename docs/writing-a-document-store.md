# Writing a document store

Document stores are particular plugins, as they must follow a strict API.
Check out existing stores (especially
[SQLite](https://github.com/addok/addok-sqlite-store)) for inspiration.

It has to be a class with 4 methods:

## fetch(self, *keys)

Must yield the key and the document for each key passed as parameter.

## upsert(self, *docs)

Must insert or update the documents passed as parameters.

## remove(self, *keys)

Must remove the documents of the keys passed as parameters.

## flushdb(self)

Must remove all documents from the database.
Only used by the `reset` command.

Once your store plugin is compliant, do not forget to update the
[DOCUMENT_STORE_PYPATH](config.md) setting to test it.
