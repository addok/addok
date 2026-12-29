# Writing a plugin

As usual, the best way to learn is to look at the code: look at the
[other plugins](plugins.md) for inspiration.

## Anatomy of a plugin

An Addok plugin is simply a Python module:

- it must be installed in the PYTHONPATH for addok to be able to import it
- it should have the `addok.ext` entry point if it uses the hooks below

## addok.ext entry point

Note: this is only needed if you want to use hooks within your plugin.
For example, if the plugin only deals with configuration
(adding a PROCESSOR, changing the document store, etc), there is no need
for that.

Add this to your `pyproject.toml`:

```toml
[project.entry-points."addok.ext"]
mysuperplugin = "relative.path.to.plugin"
```

Say for example that the plugin structure is:

```
mysuperplugin/
    pyproject.toml
    README.md
    mysuperplugin/
        __init__.py
        utils.py
        hooks.py
```

If you put the hooks in `hooks.py`, then your entrypoint should be:

```toml
[project.entry-points."addok.ext"]
mysuperplugin = "mysuperplugin.hooks"
```

## Plugin hooks

If you have added an entry point to your plugin, addok will look for some hooks
and call them if you have defined them.

Important: those hooks must be in the module defined in the entrypoint.


### preconfigure(config)

Modifies the config object before the configuration file of the user is loaded (for example to
set default values, that users can change in their file).


### configure(config)

Modifies the config object after the configuration file of the user has been loaded.


### register_http_endpoint(api)

Adds new endpoints to the HTTP API. It uses [Falcon](http://falcon.readthedocs.io/)
so each [view](http://falcon.readthedocs.io/en/stable/api/request_and_response.html)
must comply with Falcon's contract:

```python
class MyFalconView:

    def on_get(self, req, resp, myparameter):
        resp.text = do_something(myparameter)
        resp.status = 200
        resp.content_type = 'text/html'

def register_http_endpoint(api):
    api.add_route('/path/{myparameter}', MyFalconView())
```

### register_http_middleware(middlewares)

Adds new middlewares to the HTTP API. It uses [Falcon](http://falcon.readthedocs.io/)
so each [middleware](http://falcon.readthedocs.io/en/stable/api/middleware.html)
must comply with Falcon's contract:

```python
class MyFalconMiddleware:

    def process_request(self, req, resp):
        ...

    def process_resource(self, req, resp, resource, params):
        ...

    def process_response(self, req, resp, resource, req_succeeded):
        ...

def register_http_middleware(middlewares):
    middlewares.append(MyFalconMiddleware())
```

### register_command(subparsers)

Registers a command for the command line of Addok.

```python
def my_callable(*args):
    # `args` are parsed from command-line.
    do_whatever_with(args)


def register_command(subparsers):
    parser = subparsers.add_parser('mycommand', help='Documentation.')
    parser.set_defaults(func=my_callable)
```

### register_shell_command(cmd)

Registers a command for the shell of Addok. The name of the function must start with
`do_`, followed by the name of the command in upper case.

The first line of the command docstring will be displayed when using `HELP`
in the shell and the whole docstring will be displayed when using
`HELP WHATEVER`.

```python
def do_WHATEVER(cmd, remaining_string):
    """Allow to use the `WHATEVER` command within the shell."""
    # `cmd` is the Cmd instance.
    # `remaining_string` is everything typed by the user after the
    # command name.

def register_shell_command(cmd):
    cmd.register_command(do_WHATEVER)
```
