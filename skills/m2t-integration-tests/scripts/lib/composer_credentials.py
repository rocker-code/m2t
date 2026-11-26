"""Fixed executor credential source. Run isolated; never import project modules."""

import json
import os
import stat
import sys


def read_fixed():
    home = os.environ.get("HOME", "")
    if not home or not os.path.isabs(home):
        raise FileNotFoundError("executor HOME unavailable")
    path = os.path.join(home, ".composer", "auth.json")
    info = os.stat(path)
    if not stat.S_ISREG(info.st_mode) or not info.st_mode & 0o444:
        raise PermissionError("fixed credential is not readable")
    with open(path, encoding="utf-8") as stream:
        contents = stream.read()
    if not isinstance(json.loads(contents), dict):
        raise ValueError("fixed credential must be a JSON object")
    return contents


def main():
    try:
        contents = read_fixed()
        if sys.argv[1] == "read":
            sys.stdout.write(contents)
    except FileNotFoundError:
        return 2
    except OSError:
        return 3
    except (ValueError, UnicodeError):
        return 4
    return 0


if __name__ == "__main__":
    sys.exit(main())
