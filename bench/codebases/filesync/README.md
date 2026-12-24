# filesync

A command-line backup tool: copy changed files to a backup folder, pack a folder into an archive
and restore it, and push archives to a remote host with rsync.

    python -m filesync.cli sync SRC DEST
    python -m filesync.cli pack SRC ARCHIVE.tar.gz
    python -m filesync.cli restore ARCHIVE.tar.gz DEST
    python -m filesync.cli push ARCHIVE.tar.gz user@host:backups/
