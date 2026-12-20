"""Read selected paths for the opt-in, historically guarded Magento checks."""
import os
from pathlib import Path

import project


def selection(root):
    if project.locate(root) != (root, True):
        raise ValueError("An authorized initialized fixture is required")
    config = project.resolve(root, True)
    layout = config["magento_root"]
    paths = []
    for suite in ("unit", "integration"):
        name = os.environ[f"M2T_LIVE_{suite.upper()}_TEST"]
        project.relative(name)
        if not name.endswith(".php") or not project.present(root, str(Path(layout) / name)):
            raise ValueError("Select a reviewed fixture test")
        paths.append(name)
    return layout, *paths
