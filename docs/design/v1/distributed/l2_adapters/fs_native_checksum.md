# CRC32 for native filesystem objects

Same-length corruption can pass the native connector's read-length check.
The optional `checksum` argument on `FSNativeL2AdapterConfig` and
`LMCacheFSClient` (`FSConnector`) accepts `none` (default, raw files) or
`crc32`. This follows [RFC #5375](https://github.com/LMCache/LMCache/issues/5375)
and the final format in [#5374](https://github.com/LMCache/LMCache/pull/5374).

* Store hashes the submitted bytes, writes the payload and appends
  `LMC1 | crc32(payload) as uint32 little-endian` before rename.
  `NativeConnectorL2Adapter` accepts `object_overhead_bytes` (default zero)
  to account for the eight extra bytes per object in usage and deletion.
  Neither the L1 slot nor the read budget grows.
* Lookup still checks existence. Both read pools verify the trailer and EOF
  in the worker before reporting a hit. A failed check clears only that
  key's result. The destination may already contain unverified bytes.
  The reader leaves the path alone because a writer may have replaced it.
  Stores skip existing files, so a damaged file requires explicit removal.
* For direct I/O the payload includes any slot padding. Clear `O_DIRECT`
  on the worker's private descriptor for the eight trailer bytes. This
  keeps the payload and trailer on one inode even across a rename.
  Python `fs` and native files interoperate when their payload lengths agree.
* A shadow L1 view would bypass verification, so the adapter offers no
  file borrowing with CRC32 enabled.

CRC32 adds a pass over each buffer and detects accidental byte changes.
It cannot detect a valid record for the wrong key or guarantee buffer
ownership during I/O. Staging-file coordination and repair are separate.
