"""Hidden behavior test, copied in only after the agent exits."""

import os
import sys

ROOT = os.getcwd()
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, ROOT)

import click
from click.testing import CliRunner


def check(condition, message):
    if not condition:
        print("FAIL:", message)
        sys.exit(1)


@click.group()
def cli():
    pass


@cli.command()
@click.option("--name/--no-name", is_flag=True, show_default=True, help="name flag")
def foo(name):
    click.echo(name)


runner = CliRunner()

result = runner.invoke(cli, ["foo"])
check(result.exit_code == 0, f"foo failed: {result.output}")
check("False" in result.output, "default invocation prints False")

result = runner.invoke(cli, ["foo", "--help"])
check(result.exit_code == 0, f"foo --help failed: {result.output}")
check("default: no-name" in result.output, "help shows the decorator default")

result = runner.invoke(cli, ["foo"], default_map={"foo": {"name": True}})
check(result.exit_code == 0, f"foo with default_map failed: {result.output}")
check("True" in result.output, "default_map value is used at runtime")

result = runner.invoke(cli, ["foo", "--help"], default_map={"foo": {"name": True}})
check(result.exit_code == 0, f"foo --help with default_map failed: {result.output}")
check("default: name" in result.output, "help shows the default_map value")

print("hidden tests passed")
