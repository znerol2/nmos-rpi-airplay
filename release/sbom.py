"""Prints an SPDX 2.3 SBOM of a gateway release, made from its manifest.json.

    SOURCE_DATE_EPOCH=<commit time> python3 -I release/sbom.py MANIFEST > sbom.spdx.json

The release contains the staged packages, the libraries bundled from the build image and the
pinned sources it compiles. The other downloads are build dependencies.
"""

import json
import os
import re
import sys
import time

REPOSITORY = "https://github.com/znerol2/nmos-rpi-airplay"
SOURCES = {
    "nmos-cpp": "https://github.com/sony/nmos-cpp",
    "nqptp": "https://github.com/mikebrady/nqptp",
    "shairport-sync": "https://github.com/mikebrady/shairport-sync",
    "linux": "https://github.com/raspberrypi/linux",
}
# A Debian file name: NAME_VERSION.dsc, NAME_VERSION.orig.tar.*, NAME_VERSION_ARCH.deb and so on.
DEBIAN_FILE = re.compile(
    r"([^_]+)_([^_]+?)" r"(?:_\w+\.deb|\.dsc|\.orig\.tar\.\w+|\.debian\.tar\.\w+)"
)


def package(spdx_id, name, version, location, sha256=None):
    entry = {
        "SPDXID": f"SPDXRef-{spdx_id}",
        "name": name,
        "versionInfo": version,
        "downloadLocation": location,
        "filesAnalyzed": False,
    }
    if sha256:
        entry["checksums"] = [{"algorithm": "SHA256", "checksumValue": sha256}]
    return entry


def downloaded(prefix, downloads):
    """A package for each file of a download list."""
    for number, item in enumerate(downloads):
        name, version = DEBIAN_FILE.fullmatch(os.path.basename(item["url"])).groups()
        yield package(f"{prefix}-{number}", name, version, item["url"], item["sha256"])


def contents(manifest):
    yield from downloaded("stage", manifest["stage_packages"])
    for number, item in enumerate(manifest["bundled_packages"]):
        yield package(f"bundled-{number}", item["name"], item["version"], "NOASSERTION")
    for name, url in SOURCES.items():
        commit = manifest["upstream"][name]
        yield package(f"source-{name}", name, commit, f"git+{url}@{commit}")


def relationships(gateway, contained, build):
    """The SPDX relations: the document describes the gateway, which contains its files and
    needs what the build downloaded."""
    pairs = [("DESCRIBES", "SPDXRef-DOCUMENT", gateway)]
    pairs += [("CONTAINS", gateway["SPDXID"], p) for p in contained]
    pairs += [("BUILD_DEPENDENCY_OF", p["SPDXID"], gateway) for p in build]
    return [
        {"spdxElementId": source, "relationshipType": kind, "relatedSpdxElement": target["SPDXID"]}
        for kind, source, target in pairs
    ]


def sbom(manifest, created):
    gateway = package("gateway", "nmos-rpi-airplay-gateway", manifest["version"], REPOSITORY)
    contained = list(contents(manifest))
    build = list(downloaded("build", manifest["build_inputs"]))
    return {
        "spdxVersion": "SPDX-2.3",
        "dataLicense": "CC0-1.0",
        "SPDXID": "SPDXRef-DOCUMENT",
        "name": f"nmos-rpi-airplay-gateway-{manifest['version']}",
        "documentNamespace": f"{REPOSITORY}/spdx/{manifest['source_commit']}",
        "creationInfo": {
            "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(created)),
            "creators": ["Tool: release/sbom.py"],
        },
        "packages": [gateway] + contained + build,
        "relationships": relationships(gateway, contained, build),
    }


if __name__ == "__main__":
    with open(sys.argv[1]) as f:
        json.dump(sbom(json.load(f), int(os.environ["SOURCE_DATE_EPOCH"])), sys.stdout, indent=2)
    print()
