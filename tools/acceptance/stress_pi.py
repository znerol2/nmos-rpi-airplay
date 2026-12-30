"""Runs commands on the gateway for the stress tool, with and without sudo."""

import shlex

import acceptance
import board

sudo_password = ""


def host():
    return acceptance.setting("PI_HOST", "the gateway's SSH destination")


def ssh(cmd, timeout=120):
    return board.ssh(host(), cmd, timeout=timeout)


def read(cmd):
    """The output of a command that has to work."""
    return board.must(ssh(cmd), cmd[:50])


def use_sudo_password(password):
    global sudo_password
    sudo_password = password


def sudo(cmd):
    # The "; true" lets every setting run even when one fails; the caller then reads back what
    # took effect. sudo itself still fails when the password or the connection is wrong.
    command = "sudo -S -p '' sh -c " + shlex.quote(cmd + "; true")
    run = board.ssh(host(), command, sudo_password + "\n")
    return board.must(run, "sudo " + cmd[:50])
