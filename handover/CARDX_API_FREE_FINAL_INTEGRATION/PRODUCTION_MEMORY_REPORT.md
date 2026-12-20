# Production memory qualification

The production-capacity probe was blocked before allocation. The Windows preflight measured 1,070,059,520 bytes available physical RAM, 5,640,830,976 bytes commit headroom, 503,844,864 bytes worker working set, 1,408,348,160 bytes private commit and 81,936,666,624 bytes free disk. These are preflight readings. Peak production-capacity RAM, private commit, serialization time, restoration time and disk usage remain unmeasured.

The replay shape is 116 observations and two actions with a capacity of 1,000,000 transitions. A fully touched online replay is projected at 948,000,000 bytes. Observation and action arrays for 300,000 donor rows add 280,800,000 bytes, excluding metadata. The conservative probe holds an original and a restored replay, for 2,176,800,000 additional projected bytes. Its intake must leave at least 4 GiB available after that projection, so admission requires approximately 6.03 GiB host RAM available at sampling. The existing 4 GiB available RAM floor, 8 GiB worker limit and 70 GiB free disk floor remain in force. Preflight also checks commit headroom. The projection omits smaller transient copies and production metadata.

The separate live smoke allocated 948,000,000 bytes of replay arrays with a small populated prefix. Its sampled process-tree peak working set was 1,973,743,616 bytes, and available host RAM bottomed at 5,234,900,992 bytes. Peak sampled stage artifacts were 139,441,851 bytes. Its maximum checkpoint publication and restoration times were 3.772 and 2.412 seconds. These smoke readings represent its measured load. They do not qualify a fully populated production replay and donor bank. No operating-system guard was relaxed.

Run the no-simulator capacity probe on a fresh output directory when protected headroom becomes available. Preserve and review its result before production activation.

[Memory and smoke resource receipts](VERIFICATION_EVIDENCE.json)
