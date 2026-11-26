import importlib.util
import os
import re
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from .io import adapter_inventory, digest, inside, read, valid_id, validate, write

BUILTINS = Path(__file__).parent / "extensions"
if not BUILTINS.is_dir():
    BUILTINS = Path(__file__).parents[2] / "extensions"


def _words(value):
    return set(re.findall(r"[a-z0-9]{2,}|[\u3400-\u9fff]{2,}", value.casefold()))


def executable(name):
    setting = "RDE_" + re.sub(r"[^A-Z0-9]", "_", name.upper())
    override = os.environ.get(setting)
    if override:
        path = Path(override)
        return str(path.resolve()) if path.is_file() else None
    path = shutil.which(name)
    return str(Path(path).resolve()) if path else None


def _availability(capability):
    dependencies = capability["requires"]
    commands = {name: executable(name) for name in dependencies["executables"]}
    missing = [name for name, path in commands.items() if not path]
    for name in dependencies["python_modules"]:
        try:
            if importlib.util.find_spec(name) is None:
                missing.append(name)
        except (ImportError, ValueError):
            missing.append(name)
    return commands, missing


class Registry:
    """Discover bundled and explicitly registered local science adapters."""

    def __init__(self, location=None):
        self.root = Path(location or os.environ.get("RDE_REGISTRY", Path.home() / ".rde")).resolve()
        self.capabilities = {}
        self.methods = {}
        self._extensions = {}
        self._registrations = {}
        for base in (BUILTINS, self.root / "extensions"):
            for manifest in sorted(base.glob("*/capability.json")):
                data = validate("capability", read(manifest))
                name = valid_id(data["id"])
                if name in self.capabilities:
                    raise ValueError(f"Duplicate capability: {name}")
                self.capabilities[name] = data
                self._extensions[name] = manifest.parent
                if base != BUILTINS:
                    self._registrations[name] = self.root / "receipts" / (name + ".json")
                inside(manifest.parent, data["command"])
                for method in sorted(manifest.parent.glob("method*.json")):
                    self._read_method(method)
        for manifest in sorted((self.root / "methods").glob("*.json")):
            self._read_method(manifest, overlay=True)

    def _read_method(self, manifest, overlay=False):
        data = validate("method", read(manifest))
        name = valid_id(data["id"])
        if name in self.methods and not overlay:
            raise ValueError(f"Duplicate method: {name}")
        if data["status"] == "executable_verified":
            evidence = self.root / "qualifications" / (name + ".json")
            if not evidence.is_file() or digest(evidence) != data["execution_evidence"]["qualification_sha256"]:
                raise ValueError(f"Missing or changed execution evidence for {name}")
            proof = read(evidence)
            self.assert_qualification(proof["capability"], proof["adapter_files"])
        self.methods[name] = data

    def assert_qualification(self, capability, files):
        if adapter_inventory(self.extension(capability)) != files:
            raise ValueError(f"Capability files differ from qualification for {capability}")

    def extension(self, capability):
        if capability not in self._extensions:
            raise ValueError(f"Unknown capability: {capability}")
        root = self._extensions[capability]
        if capability in self._registrations:
            receipt = self._registrations[capability]
            if not receipt.is_file() or adapter_inventory(root) != read(receipt):
                raise ValueError(f"Registered capability files changed: {capability}. Review and register a new version.")
        return root

    def method(self, name):
        if name not in self.methods:
            raise ValueError(f"Unknown method: {name}")
        return self.methods[name]

    def discover(self, requirements=None, *, question=""):
        request = requirements or {}
        query = _words(question)
        preferred = request.get("preferred", [])
        weights = {"cost": 0.2, "quality": 0.6, "reproducibility": 0.2} | request.get("weights", {})
        if not sum(weights.values()):
            raise ValueError("At least one capability score weight must be positive")
        candidates = []
        for name, data in self.capabilities.items():
            commands, missing = _availability(data)
            rejected = [f"missing dependency: {item}" for item in missing]
            for kind in ("operation", "method"):
                if kind in request and request[kind] not in data[kind + "s"]:
                    rejected.append(f"unsupported {kind}: {request[kind]}")
            if request.get("domain", data["domain"]) != data["domain"]:
                rejected.append("domain mismatch")
            for kind in ("input_types", "output_types"):
                if set(request.get(kind, [])) - set(data[kind]):
                    rejected.append(f"incompatible {kind}")
            if "software" in request and request["software"] not in data["software"]:
                rejected.append("software constraint mismatch")
            if "allowed" in request and name not in request["allowed"]:
                rejected.append("outside allowed tool scope")
            reproducibility = data.get("reproducibility", 0.5)
            if (data["quality"] < request.get("quality_min", 0)
                    or data["cost"] > request.get("cost_max", 1)
                    or reproducibility < request.get("reproducibility_min", 0)):
                rejected.append("quality, cost or reproducibility constraint")
            policy_score = (weights["quality"] * data["quality"] +
                            weights["reproducibility"] * reproducibility +
                            weights["cost"] * (1 - data["cost"])) / sum(weights.values())
            terms = sorted(query & _words(" ".join([name, data["description"], *data["methods"]])))
            item = data | {"available": not missing, "eligible": not rejected,
                           "reasons": rejected, "matched_terms": terms,
                           "declared_policy_score": round(policy_score, 6),
                           "resolved_executables": commands}
            candidates.append(item)
        return sorted(candidates, key=lambda item: (
            not item["eligible"], item["id"] not in preferred, -len(item["matched_terms"]),
            -item["declared_policy_score"], item["id"]))

    def import_paper(self, source):
        data = validate("method", read(source))
        name = valid_id(data["id"])
        if data["status"] != "candidate" or "execution_evidence" in data:
            raise ValueError("Import a candidate method. Use learn to qualify it with verified runs.")
        if not any(item["kind"] == "paper" for item in data["sources"]):
            raise ValueError("A paper method requires a paper and precise source locator")
        target = self.root / "methods" / (name + ".json")
        if name in self.methods:
            if self.methods[name] != data:
                raise ValueError(f"Method {name} already exists. Use a versioned identifier for edits.")
            return self.methods[name]
        target.parent.mkdir(parents=True, exist_ok=True)
        write(target, data)
        self.methods[name] = data
        return data

    def register(self, source, *, trust_local_code=False):
        if not trust_local_code:
            raise ValueError("Review the extension and confirm local code trust with --trust-local-code")
        source = Path(source).resolve(strict=True)
        capability = validate("capability", read(source / "capability.json"))
        name = valid_id(capability["id"])
        inside(source, capability["command"])
        seen = set(self.methods)
        for path in sorted(source.glob("method*.json")):
            method = validate("method", read(path))
            if method["capability"] != name or method["id"] in seen:
                raise ValueError(f"Extension has a conflicting method: {method['id']}")
            if method["status"] != "candidate" or "execution_evidence" in method:
                raise ValueError("Extension methods must enter as candidates")
            seen.add(method["id"])
        if name in self.capabilities:
            raise ValueError(f"Capability already exists: {name}")
        files = adapter_inventory(source)
        target = self.root / "extensions" / name
        receipt = self.root / "receipts" / (name + ".json")
        target.parent.mkdir(parents=True, exist_ok=True)
        receipt.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=self.root) as temporary:
            staged = Path(temporary) / name
            shutil.copytree(source, staged, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"))
            if adapter_inventory(staged) != files:
                raise ValueError("Extension changed during registration")
            # Exclusive final directory claim. A crash before receipt creation fails closed.
            target.mkdir()
            try:
                for file in staged.iterdir():
                    file.replace(target / file.name)
                write(receipt, files)
            except OSError:
                shutil.rmtree(target)
                raise
        self.__init__(self.root)
        return capability
