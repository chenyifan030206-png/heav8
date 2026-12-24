"""Effective values from the locked Phase I protocol manifest."""
from pathlib import Path
import yaml

PROTOCOL = yaml.safe_load(Path("configs/protocol.yaml").read_text(encoding="utf-8-sig"))
if PROTOCOL["locked_commit"] != "395cc5b2f861285545821217fde146f5576360a1":
    raise ValueError("Unrecognized Phase I protocol")
