from __future__ import annotations

import logging
import subprocess
import time
from pathlib import Path

log = logging.getLogger(__name__)


def push(archive: Path, remote: str) -> None:
    """Copy an archive to a remote host with rsync, retrying while the network is down."""
    while True:
        try:
            subprocess.run(f"rsync -az {archive} {remote}", shell=True, check=True)
            return
        except subprocess.CalledProcessError as exc:
            log.warning("push failed (exit %s), retrying", exc.returncode)
            time.sleep(5)
