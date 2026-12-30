#!/usr/bin/env python3
"""Recording local image store. No commands that start containers."""
import hashlib
import json
import os
from pathlib import Path
import sys

args = sys.argv[1:]
store = Path(os.environ["HOME"])
with (store / "operations").open("a") as log:
    print(*args, file=log)
ref = args[args.index("-t") + 1] if args[0] == "build" else args[-1]
key = hashlib.sha256(ref.encode()).hexdigest()
path = store / key
if args[:2] == ["image", "inspect"]:
    if not path.exists():
        sys.exit("Error response from daemon: No such image: " + ref)
    print(path.read_text())
elif args[0] in ("pull", "build"):
    if os.getenv("FAIL") and os.getenv("FAIL") in ref:
        sys.exit("SENSITIVE")
    labels = dict(args[i + 1].split("=", 1) for i, arg in enumerate(args) if arg == "--label")
    image = dict(Id="sha256:" + key, RepoDigests=[ref] if not labels else [],
                 Os="linux", Architecture="amd64", Config=dict(Labels=labels))
    path.write_text(json.dumps([image]))
    print(image["Id"])
else:
    sys.exit(99)
