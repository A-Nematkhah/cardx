# Component cache decision

**OFF.** Do not spend further research time optimizing component caching.

Existing warm recombine microbenchmarks do not establish a meaningful advantage over the
actual warm total `RelabelCache` path for same-spec offline / single-candidate use.
Default remains total label cache only.
