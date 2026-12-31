# SPDX-License-Identifier: Apache-2.0
"""Smoke-test native FS CRC32 and optionally inspect Linux wheel linkage."""

# Standard
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import select
import subprocess
import sys

# Third Party
import torch  # noqa: F401  # Load libtorch before the extension.

# First Party
from lmcache import lmcache_fs


def _check_linux_linkage() -> None:
    """Verify the installed ELF uses the system zlib ABI available since 1.2.9."""
    elf = subprocess.check_output(
        ["readelf", "-W", "-d", "--dyn-syms", lmcache_fs.__file__], text=True
    )
    for line in elf.splitlines():
        if "(NEEDED)" in line or "crc32_z" in line:
            print(line)
    if "[libz.so.1]" not in elf or "crc32_z@ZLIB_1.2.9" not in elf:
        raise RuntimeError("Expected a direct libz.so.1 dependency and ZLIB_1.2.9 CRC")


def _wait(client: lmcache_fs.LMCacheFSClient, task: int) -> list[bool] | None:
    """Wait for the only in-flight operation, failing on a timeout or batch error."""
    if not select.select([client.event_fd()], [], [], 10)[0]:
        raise TimeoutError(f"FS operation {task} timed out")
    [(completed, ok, error, hits)] = client.drain_completions()
    if completed != task or not ok:
        raise RuntimeError(f"Expected task {task}, got {completed=}, {ok=}, {error=}")
    return hits


def _check_crc32() -> None:
    """Check the standard CRC32 test vector, then corrupt one byte in place."""
    keys = ["smoke@00000000@0@00000001"]
    src = bytearray(b"123456789")
    dst = bytearray(len(src))
    with TemporaryDirectory() as directory:
        client = lmcache_fs.LMCacheFSClient(directory, 1, checksum="crc32")
        try:
            _wait(client, client.submit_batch_set(keys, [memoryview(src)]))
            [path] = Path(directory).glob("*.data")
            if path.read_bytes() != src + b"LMC1" + bytes.fromhex("2639f4cb"):
                raise RuntimeError("Unexpected native CRC32 record")
            hits = _wait(client, client.submit_batch_get(keys, [memoryview(dst)]))
            if hits != [True] or dst != src:
                raise RuntimeError("Valid CRC32 record did not round-trip")
            with path.open("r+b") as stream:
                stream.write(b"0")
            hits = _wait(client, client.submit_batch_get(keys, [memoryview(dst)]))
            if hits != [False]:
                raise RuntimeError("Corrupt CRC32 record was accepted")
        finally:
            client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check-elf-linkage",
        action="store_true",
        help="Use readelf to check the Linux extension for libz.so.1 and ZLIB_1.2.9.",
    )
    args = parser.parse_args()
    if args.check_elf_linkage and sys.platform != "linux":
        parser.error("--check-elf-linkage requires Linux")

    print(f"Checking {lmcache_fs.__file__}", flush=True)
    if args.check_elf_linkage:
        _check_linux_linkage()
    _check_crc32()
    print("Native FS CRC32 round trip and corruption check passed")
