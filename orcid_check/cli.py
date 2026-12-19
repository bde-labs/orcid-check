"""Command line interface for checking a saved ORCID URI."""

import os
import sys


def read_saved(path):
    try:
        mode = os.lstat(path).st_mode
        if mode & 0o170000 != 0o100000:
            return "unreadable"
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        try:
            # A single read is not guaranteed to return all available bytes.
            chunks = []
            size = 0
            while size < 257:
                chunk = os.read(fd, 257 - size)
                if not chunk:
                    break
                chunks.append(chunk)
                size += len(chunk)
            data = b"".join(chunks)
        finally:
            os.close(fd)
    except OSError:
        return "unreadable"
    if len(data) > 256:
        return "too-large"
    return data


def check_content(data):
    if data.endswith(b"\n"):
        data = data[:-1]
    if b"\n" in data or b"\r" in data:
        return "bad-line"
    allowed = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789:/.-?#@"
    if any(byte not in allowed for byte in data):
        return "bad-uri"
    if data.count(b"://") != 1:
        return "bad-uri"
    scheme, remainder = data.split(b"://")
    authority = remainder
    for separator in (b"/", b"?", b"#"):
        authority = authority.split(separator, 1)[0]
    if b"@" in authority or b":" in authority or authority != b"orcid.org":
        return "bad-uri"
    if scheme == b"http":
        return "bad-scheme"
    if scheme != b"https":
        return "bad-uri"
    prefix = b"https://orcid.org/"
    if not data.startswith(prefix):
        return "bad-uri"
    path = data[len(prefix):]
    if any(separator in path for separator in (b"/", b"?", b"#")):
        return "bad-uri"
    pieces = path.split(b"-")
    if len(pieces) != 4 or any(len(piece) != 4 for piece in pieces):
        return "bad-path"
    digits = b"".join(pieces)
    if any(digit < 48 or digit > 57 for digit in digits[:15]):
        return "bad-digit"
    if not (48 <= digits[15] <= 57 or digits[15] == 88):
        return "bad-digit"
    total = 0
    for digit in digits[:15]:
        total = (total + digit - 48) * 2
    result = (12 - total % 11) % 11
    expected = 88 if result == 10 else result + 48
    if digits[15] != expected:
        return "bad-check"
    return path.decode("ascii")


def main(argv=None, read_saved=None):
    if argv is None:
        argv = sys.argv[1:]
    if len(argv) == 1 and argv[0] in ("-h", "--help"):
        print("orcid-check: check one saved ORCID https URI")
        print("usage: orcid-check <file>")
        return 0
    if len(argv) != 1 or argv[0].startswith("-"):
        print("usage: orcid-check <file>", file=sys.stderr)
        return 2
    if read_saved is None:
        read_saved = globals()["read_saved"]
    try:
        data = read_saved(argv[0])
    except OSError:
        data = "unreadable"
    result = check_content(data) if isinstance(data, bytes) else data
    if result in ("unreadable", "too-large", "bad-line", "bad-uri", "bad-scheme", "bad-path", "bad-digit", "bad-check"):
        print("error " + result)
        return 1
    print("orcid " + result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
