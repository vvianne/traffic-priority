#!/usr/bin/env python3
"""Start os-ken applications; os-ken ships no osken-manager command.

Usage: osken_manager.py [--ofp-tcp-listen-port=PORT] APP_MODULE [APP_MODULE ...]
Options must use the --name=value form; any other word is an app module.
"""

import sys

from os_ken import cfg, log
from os_ken.base.app_manager import AppManager
import os_ken.controller.controller  # noqa: F401  registers --ofp-tcp-listen-port


def main(argv):
    applications = [argument for argument in argv if not argument.startswith("-")]
    options = [argument for argument in argv if argument.startswith("-")]
    if not applications:
        raise SystemExit(__doc__)
    cfg.CONF(options, project="os_ken")
    log.init_log()
    AppManager.run_apps(applications)


if __name__ == "__main__":
    main(sys.argv[1:])
