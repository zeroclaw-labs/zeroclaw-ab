# Isolated heap allocation

Medians of paired runs, in requested Rust heap bytes except for allocation counts. Both modes use the same binary, installed policy bindings and grants. Only paired mode builds a table of resolved peers alongside the config. The delta excludes the fixed cost of fields present in both modes, allocator metadata and all daemon services. The read columns count calls for one allowed peer. The update columns show temporary extra bytes during clone and publication.

| Agents | Aliases | Dynamic | Paired | Delta | Policies | Read allocs D | Read allocs P | Update peak D | Update peak P |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1 | 37,484 | 37,850 | 366 | 3,513 | 17 | 4 | 12,486 | 13,031 |
| 1 | 16 | 49,882 | 54,078 | 4,196 | 3,513 | 17 | 4 | 24,830 | 28,689 |
| 1 | 64 | 91,930 | 108,702 | 16,772 | 3,513 | 17 | 4 | 66,734 | 81,729 |
| 16 | 1 | 122,298 | 122,664 | 366 | 56,232 | 17 | 4 | 44,452 | 44,997 |
| 16 | 16 | 134,696 | 138,892 | 4,196 | 56,232 | 17 | 4 | 56,802 | 60,661 |
| 16 | 64 | 176,744 | 193,516 | 16,772 | 56,232 | 17 | 4 | 98,706 | 113,701 |
| 64 | 1 | 400,890 | 401,256 | 366 | 225,048 | 17 | 4 | 153,844 | 154,389 |
| 64 | 16 | 413,288 | 417,484 | 4,196 | 225,048 | 17 | 4 | 166,212 | 170,071 |
| 64 | 64 | 455,336 | 472,108 | 16,772 | 225,048 | 17 | 4 | 208,146 | 223,141 |
