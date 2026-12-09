# Model Setup and Onboarding Design

## Goal

Let a new OpenHybridAI user connect the free NVIDIA hosted API and install a curated local model suited to the GPUs in their computer.

## Agreed delivery order

1. Add NVIDIA API key setup to the GUI first.
2. Add a curated free local-model catalog, compatibility estimates, and explicit download actions.
3. Validate model recommendations and inference on the physical GPUs as the final phase.

## API connection

- Support the NVIDIA Nemotron 3 Ultra hosted free endpoint in this phase; do not add paid providers or partner endpoints.
- The API key is submitted only to the same-origin local OpenHybridAI API and stored in a user-only file with mode `0600`.
- Never return the key to the browser, save it in browser storage, or include it in logs.
- Saving a key enables configuration only. Sending a prompt to NVIDIA remains a separate action requiring confirmation each time.

## Local model setup

- Offer only curated, no-cost local model tags from a trusted Ollama catalog.
- Show the target runtime/GPU, approximate download size, installed state, and a conservative VRAM compatibility estimate.
- Treat compatibility as guidance, not proof that the model will fit or execute on a specific device.
- Never download automatically. A user chooses the exact model and runtime and confirms before the pull begins.
- Add a model to the runtime allowlist only after a successful download.
- Automatic inference remains local-only and never falls back to a hosted API.

## Validation

- Validate secret handling, malformed requests, and file permissions without exposing key contents.
- Validate catalog and download status handling independently from physical GPU inference.
- Perform the physical AMD/ROCm and NVIDIA/CUDA compatibility and inference checks last, then adjust estimates from evidence.
