"""Check project files for unwanted artifacts and invalid text."""

import os


def classify_entries(entries):
    """Classify (relative path, kind, content) entries in traversal order."""
    skipped = []
    for path, kind, content in entries:
        if any(path.startswith(directory + "/") for directory in skipped):
            continue
        if kind == "symlink":
            return "symlink: " + path
        if path.split("/")[-1] == ".git":
            if kind == "directory":
                skipped.append(path)
            continue
        if kind == "directory" and path.split("/")[-1] == "__pycache__":
            return "pycache: " + path
        if kind == "file":
            if b"\0" in content:
                return "nul: " + path
            try:
                content.decode("utf-8")
            except UnicodeDecodeError:
                return "utf8: " + path
    return None


def scan_tree(root):
    def entries(directory, prefix=""):
        with os.scandir(directory) as listing:
            for entry in sorted(listing, key=lambda item: item.name):
                relative = prefix + entry.name
                if entry.is_symlink():
                    yield relative, "symlink", b""
                elif entry.is_dir(follow_symlinks=False):
                    yield relative, "directory", b""
                    if entry.name not in (".git", "__pycache__"):
                        yield from entries(entry.path, relative + "/")
                elif entry.is_file(follow_symlinks=False):
                    if entry.name == ".git":
                        yield relative, "file", b""
                    else:
                        with open(entry.path, "rb") as source:
                            yield relative, "file", source.read()
    return classify_entries(entries(root))


if __name__ == "__main__":
    problem = scan_tree(".")
    if problem:
        print(problem)
        raise SystemExit(1)
