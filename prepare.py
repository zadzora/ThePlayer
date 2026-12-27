"""Download pinned runtime assets, separate from the Python environment."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parent


def fetch(url, path, digest=None):
    def valid(file):
        if not file.is_file():
            return False
        with file.open("rb") as stream:
            return digest is None or file_digest(stream, "sha256").hexdigest() == digest

    if valid(path):
        return
    print("Downloading", path, flush=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    subprocess.run(["curl.exe", "-fsSL", "--retry", "3", "-o", str(tmp), url], check=True)
    if not valid(tmp):
        raise ValueError(f"Checksum mismatch: {path}")
    tmp.replace(path)


def mpv():
    archive = ROOT / "build" / "mpv.7z"
    fetch("https://github.com/shinchiro/mpv-winbuild-cmake/releases/download/20261210/mpv-dev-x86_64-20261210-git-afd386480c.7z",
          archive, "9f7cb0c52e4e1297aa5ab2e33fe59273b81646a8d93b9361042d8d4c875d3af5")
    if not (ROOT / "libmpv-2.dll").is_file() or (ROOT / "libmpv-2.dll").stat().st_size != 123267584:
        subprocess.run(["tar.exe", "-xf", str(archive), "-C", str(ROOT), "libmpv-2.dll"], check=True)
    assert (ROOT / "libmpv-2.dll").is_file()


def model(name, repo, revision, digest, files):
    for file in files.split() + ["model.bin"]:
        fetch(f"https://huggingface.co/{repo}/resolve/{revision}/{file}",
              ROOT / "models" / name / file, digest if file == "model.bin" else None)


if __name__ == "__main__":
    with ThreadPoolExecutor(3) as pool:
        tasks = [pool.submit(mpv),
                 pool.submit(model, "whisper", "Systran/faster-whisper-small",
                             "536b0662742c02347bc0e980a01041f333bce120",
                             "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671",
                             "config.json tokenizer.json vocabulary.txt README.md"),
                 pool.submit(model, "translation", "mydubber-org/m2m100-418M-ct2-int8",
                             "71ff251591f41fa743595db5577a144460d77296",
                             "590e9c7e229e84de8affe7b15487660a286d3d76e44a4ca10e33099b198d9a76",
                             "config.json sentencepiece.bpe.model shared_vocabulary.json LICENSE README.md")]
        for task in tasks:
            task.result()
