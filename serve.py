import argparse
from hashlib import file_digest
from pathlib import Path
import subprocess

MODEL = Path(__file__).resolve().parent / "model"
ADAPTER = MODEL / "laiampt-open-27b-tunrai-native-pilot-v7-lora.gguf"
BASE = "Ternary-Bonsai-2.5-27B-PTQ1_0.gguf"
SUMS = {name: value for value, name in (line.split() for line in (MODEL / "SHA256SUMS").read_text().splitlines())}


def verify(path, name=None, expected_sha256=None):
    # Sample: Pass model/xeditai-prompt-r7.gguf and its SHA-256 hex digest. Check matching digest or raise ValueError.
    expected = expected_sha256 if expected_sha256 is not None else SUMS[name]
    with path.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"Checksum mismatch for {name or path.name}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path)
    parser.add_argument("--sha256")
    parser.add_argument("--base", type=Path)
    parser.add_argument("--server", default="llama-server")
    parser.add_argument("--port", type=int, default=11527)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    if args.model and args.base:
        parser.error("Use --model for standalone or --base for legacy adapter mode")
    if args.model:
        expected = args.sha256 or SUMS.get(args.model.name)
        if expected:
            verify(args.model, args.model.name, expected_sha256=expected)
        if args.verify_only:
            print("Verified standalone model" if expected else "Found standalone model (no digest pin)")
            return
        cmd = [args.server, "-m", str(args.model),
               "--alias", "xeditai-prompt", "--host", "127.0.0.1", "--port", str(args.port),
               "-c", "8192", "-np", "1", "-ngl", "99", "--tensor-split", "1,1",
               "--reasoning", "off", "--min-p", "0"]
        subprocess.run(cmd, check=True)
        return
    verify(ADAPTER, ADAPTER.name)
    if args.base:
        verify(args.base, BASE)
    if args.verify_only:
        print("Verified adapter and base" if args.base else "Verified adapter only")
        return
    if not args.base:
        parser.error("--model or --base is required to serve")
    subprocess.run([args.server, "-m", str(args.base), "--lora", str(ADAPTER),
                    "--alias", "xeditai-prompt", "--host", "127.0.0.1", "--port", str(args.port),
                    "-c", "8192", "-np", "1", "-ngl", "99", "--tensor-split", "1,1",
                    "--reasoning", "off", "--min-p", "0"], check=True)


if __name__ == "__main__":
    main()
