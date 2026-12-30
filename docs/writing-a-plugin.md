# Writing a plugin

A plugin is a Python package that addok loads by itself once it is installed. It can bring
[steps](adding-a-step.md), settings, commands or endpoints of the API.

## A whole plugin

This one completes the German abbreviation of "straße", so that `Hauptstr.` finds `Hauptstraße`. It
is made of two files:

```
addok-german/
    pyproject.toml
    addok_german/
        __init__.py
```

`pyproject.toml` declares the plugin to addok, with the `addok.ext` entry point:

```toml
[project]
name = "addok-german"
version = "1.0.0"
dependencies = ["addok"]

[project.entry-points."addok.ext"]
german = "addok_german"
```

`addok_german/__init__.py` has the step, and adds it to the configuration:

```python
from addok.helpers import yielder


@yielder
def complete_street(token):
    if token.endswith('str'):
        return token.update(token + 'asse')
    return token


def preconfigure(config):
    config.PROCESSORS_PYPATHS.insert(2, complete_street)
```

Install it in the environment of addok:

    pip install -e addok-german

At the next start, addok gives `german==1.0.0` in the list of the loaded plugins. As this one changes
the index, run `addok reset`, and import your data again.

If the user has their own `PROCESSORS_PYPATHS`, it replaces the one of the plugin. Tell them which line
to add: here, `'addok_german.complete_street'`.

## Hooks

`preconfigure` is a hook: a function that addok calls if the module of the entry point has it. All of
them are optional.

### preconfigure(config)

Changes the configuration before addok reads the file of the user. This is the place for the default
value of your own settings, that users can then change in their file or with an environment variable:

```python
def preconfigure(config):
    config.MY_SETTING = 10
```

In your functions, read it with `from addok.config import config`, then `config.MY_SETTING`.

### configure(config)

Changes the configuration after the file of the user and the environment variables. What you set here
replaces what the user chose.

### register_http_endpoint(api)

Adds endpoints to the API. It uses [Falcon](https://falcon.readthedocs.io/), and each
[view](https://falcon.readthedocs.io/en/stable/api/request_and_response.html) follows its rules:

```python
class Hello:

    def on_get(self, req, resp, name):
        resp.media = {'hello': name}


def register_http_endpoint(api):
    api.add_route('/hello/{name}', Hello())
```

### register_http_middleware(middlewares)

Adds [middlewares](https://falcon.readthedocs.io/en/stable/api/middleware.html) to the API, to do
something at each request:

```python
class PoweredBy:

    def process_response(self, req, resp, resource, req_succeeded):
        resp.set_header('X-Powered-By', 'addok')


def register_http_middleware(middlewares):
    middlewares.append(PoweredBy())
```

### register_command(subparsers)

Adds a command to the command line of addok. It uses
[argparse](https://docs.python.org/3/library/argparse.html):

```python
def hello(args):
    print('Hello', args.name)


def register_command(subparsers):
    parser = subparsers.add_parser('hello', help='Say hello')
    parser.add_argument('name')
    parser.set_defaults(func=hello)
```

### register_shell_command(cmd)

Adds a command to the [shell](shell.md) of addok. The function receives the shell, and the text typed
after the command:

```python
def do_HELLO(cmd, text):
    """Say hello.
    HELLO world"""
    print('Hello', text)


def register_shell_command(cmd):
    cmd.register_command(do_HELLO)
```

`HELP` gives the first line of its documentation, and `HELP HELLO` all of it.
