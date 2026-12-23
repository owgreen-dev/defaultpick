"""Builds the offline-mode archive for LaunchDarkly's Relay Proxy (fakeflags/start.sh).

The archive holds one environment whose SDK key is envfill's LAUNCHDARKLY_SDK_KEY and
one flag, new-checkout, set up the way the feature-flags prompts describe it: on for
users whose `plan` attribute is "beta", and a 20% rollout (bucketed by context key) for
everyone else. Format: ld-relay internal/filedata/archive_reader.go (v9.3.1): <env>.json,
<env>-data.json and checksum.md5 (raw MD5 of both files, sorted by path).
"""

import hashlib
import io
import json
import sys
import tarfile

ENV_ID = "stackpicks-test-env"
SDK_KEY = "sdk-stackpicks-test-0000"  # envfill.LAUNCHDARKLY_SDK_KEY
FLAG = {
    "key": "new-checkout",
    "version": 1,
    "on": True,
    "prerequisites": [],
    "targets": [],
    "contextTargets": [],
    "rules": [
        {
            "id": "beta-plan",
            "clauses": [
                {
                    "contextKind": "user",
                    "attribute": "plan",
                    "op": "in",
                    "values": ["beta"],
                    "negate": False,
                }
            ],
            "variation": 0,
            "trackEvents": False,
        }
    ],
    "fallthrough": {
        "rollout": {
            "variations": [{"variation": 0, "weight": 20000}, {"variation": 1, "weight": 80000}]
        }
    },
    "offVariation": 1,
    "variations": [True, False],
    "salt": "new-checkout",
    "trackEvents": False,
    "trackEventsFallthrough": False,
    "clientSide": False,
    "deleted": False,
}


def archive_files() -> dict[str, bytes]:
    meta = {
        "env": {
            "envID": ENV_ID,
            "envKey": "production",
            "envName": "Production",
            "mobKey": "mob-stackpicks-test-0000",
            "projKey": "acme",
            "projName": "Acme",
            "sdkKey": {"value": SDK_KEY, "expiring": {"value": "", "timestamp": 0}},
            "defaultTtl": 0,
            "secureMode": False,
            "version": 1,
        },
        "dataId": "1",
    }
    data = {"flags": {FLAG["key"]: FLAG}, "segments": {}}
    files = {
        f"{ENV_ID}.json": json.dumps(meta).encode(),
        f"{ENV_ID}-data.json": json.dumps(data).encode(),
    }
    h = hashlib.md5()
    for name in sorted(files):
        h.update(files[name])
    files["checksum.md5"] = h.digest()
    return files


def write_archive(path: str) -> None:
    with tarfile.open(path, "w:gz") as tar:
        for name, content in archive_files().items():
            info = tarfile.TarInfo(name)
            info.size = len(content)
            info.mode = 0o644
            tar.addfile(info, io.BytesIO(content))


if __name__ == "__main__":
    write_archive(sys.argv[1])
