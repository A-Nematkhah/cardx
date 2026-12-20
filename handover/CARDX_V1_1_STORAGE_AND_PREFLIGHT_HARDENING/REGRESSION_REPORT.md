# Zero-physical regression

The focused regression passed **46 tests** under runtime scope `offline`. It included both receipt schemas, malformed/corrupt receipts, environment and runtime identity sensitivity, qualified prompt capacity, the four AGS/DEB feature combinations, and runtime authorization enforcement. The corrected CLI separately verified the original V1.1 raw measurement through its trusted evidence envelope. The CLI returned its expected blocked overall verdict because provider evidence was absent. Its memory, current disk floor, worker guard and Gen1 input checks passed.

No engineering capacity probe requiring actual training or environment construction was repeated. The detached exercise was an inert process only. [Test log](REGRESSION.txt) · [CLI result](PREFLIGHT_CLI_RESULT.json)
