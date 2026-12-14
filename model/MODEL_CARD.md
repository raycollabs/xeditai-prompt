# xeditai-prompt revision 7

This GGUF LoRA adapter prepares implementation briefs for human review. It can request approved tools through the host. It has no authority to book trades or deploy software.

Use the PTQ1_0 base named in SHA256SUMS with the tested llama.cpp Prism server. The adapter uses slot 0 at scale 1.0, an 8192-token context and a single concurrent slot. The tested host splits GPU layers across two devices. Supply the base separately.

## Training and evaluation

One supervised pass used 112 reviewed native assistant actions. Mean loss on ten development actions fell from 0.371058 to 0.355628. The development set is small. The regression examples include known workflow specifications.

The Kafka, P&L and T+1 briefs matched their accepted hashes with live PostgreSQL retrieval. Fresh Sol and Luna prototypes each passed five frozen and four supplemental Kafka checks. The implementations used local simulations. These results do not establish production trading correctness. Earlier evaluations identified requested-currency and per-parcel acknowledgement gaps.

## Distribution

Release v0.1.0 includes the revision 7 LoRA adapter and synthetic regression fixtures under [Apache-2.0](../LICENSE). It excludes base weights, training records, database dumps and credentials. See the [attribution notice](../NOTICE) and [upstream model card](https://huggingface.co/prism-ml/Ternary-Bonsai-2.5-27B-GGUF). The PTQ1_0 file digest in SHA256SUMS matches the upstream file.

## Artifact identity

The original live GGUF has SHA-256 `7207bd8350f842b40e990d1f3457535143488f11a6eaff77f1507c21ead99ca6`. The distribution file has SHA-256 `5cad81be895008d666bf18ba3081d07a06435ad4fae12a5897535bf2a30f5853`. Only two 39-byte descriptive strings changed. They start at byte offsets 392 and 494, counting from zero. Both identify the base model without a workstation path. All bytes from offset 533 through the tensor payload are identical.
