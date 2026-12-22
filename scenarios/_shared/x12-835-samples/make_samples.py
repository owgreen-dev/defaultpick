"""Writes the hidden 835 samples and their expected claim payments (StackPicks M5).

Hand-built, library-neutral X12 5010 835 (005010X221A1) files: the hidden tests check
only what every 835 reader must get right, one entry per CLP with its claim id, status,
charge and payment. Run from this directory: python3 make_samples.py
"""

import json
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent


def isa(el: str, rep: str, comp: str, control: str) -> str:
    """The fixed-width ISA header: 106 characters with its terminator."""
    fields = [
        "ISA", "00", " " * 10, "00", " " * 10, "ZZ", "ACMEPAYER".ljust(15), "ZZ",
        "ACMECLINIC".ljust(15), "261205", "1200", rep, "00501", control, "0", "P", comp,
    ]  # fmt: skip
    return el.join(fields)


def transaction(st_control: str, payer: str, claims: list[dict], el: str, comp: str) -> list[str]:
    total = sum((Decimal(c["paid"]) for c in claims), Decimal("0"))
    segs = [
        f"ST{el}835{el}{st_control}",  # ST03 is not used in the 835 TR3
        el.join(["BPR", "I", f"{total:.2f}", "C", "ACH", "CCP", "01", "999999999", "DA",
                 "123456", "1512345678", "", "01", "999988880", "DA", "98765", "20261205"]),
        el.join(["TRN", "1", f"EFT{st_control}", "1512345678"]),
        el.join(["DTM", "405", "20261205"]),
        el.join(["N1", "PR", payer]),
        el.join(["N3", "100 MAIN ST"]),
        el.join(["N4", "SPRINGFIELD", "IL", "62701"]),
        el.join(["PER", "BL", "PROVIDER SERVICES", "TE", "8005551234"]),
        el.join(["N1", "PE", "ACME CLINIC", "XX", "1234567893"]),
        el.join(["LX", "1"]),
    ]  # fmt: skip
    for c in claims:
        segs += [
            el.join(["CLP", c["claim_id"], c["status"], c["charged"], c["paid"], c["patient"],
                     "12", c["payer_ref"], "11", "1"]),
            el.join(["NM1", "QC", "1", c["last"], c["first"], "", "", "", "MI", c["member"]]),
            el.join(["DTM", "232", "20261101"]),
        ]  # fmt: skip
        for proc, charge, paid, cas in c["svc"]:
            segs += [
                el.join(["SVC", f"HC{comp}{proc}", charge, paid, "", "1"]),
                el.join(["DTM", "472", "20261101"]),
            ]
            segs += [el.join(["CAS", group, reason, amount]) for group, reason, amount in cas]
    segs.append(el.join(["SE", str(len(segs) + 1), st_control]))
    return segs


def interchange(
    transactions: list[list[str]], el: str, rep: str, comp: str, control: str
) -> list[str]:
    segs = [isa(el, rep, comp, control)]
    segs.append(
        el.join(
            ["GS", "HP", "ACMEPAYER", "ACMECLINIC", "20261205", "1200", "1", "X", "005010X221A1"]
        )
    )
    for t in transactions:
        segs += t
    segs += [el.join(["GE", str(len(transactions)), "1"]), el.join(["IEA", "1", control])]
    return segs


C = {  # adjustments (CAS) sit on the service lines; charge - paid = their sum
    "standard": [
        dict(claim_id="CLM1001", status="1", charged="500.00", paid="400.00", patient="50.00",
             payer_ref="PAY88001", last="DOE", first="JANE", member="W123456789",
             svc=[("99213", "500.00", "400.00", [("CO", "45", "50.00"), ("PR", "2", "50.00")])]),
        dict(claim_id="CLM1002", status="2", charged="1250.75", paid="980.25", patient="0",
             payer_ref="PAY88002", last="ROE", first="RICHARD", member="W987654321",
             svc=[("99214", "250.75", "200.25", [("CO", "45", "50.50")]),
                  ("80053", "1000.00", "780.00", [("CO", "45", "220.00")])]),
    ],
    "compact": [
        dict(claim_id="A-77/01", status="1", charged="89.99", paid="64.10", patient="25.89",
             payer_ref="Z1", last="NGUYEN", first="AN", member="M0001",
             svc=[("90471", "89.99", "64.10", [("PR", "1", "25.89")])]),
        dict(claim_id="A-77/02", status="4", charged="310.00", paid="0", patient="0",
             payer_ref="Z2", last="SMITH", first="ALEX", member="M0002",
             svc=[("97110", "310.00", "0", [("CO", "50", "310.00")])]),
        dict(claim_id="A-77/03", status="22", charged="-40.00", paid="-30.00", patient="0",
             payer_ref="Z3", last="KAHN", first="SAM", member="M0003",
             svc=[("99212", "-40.00", "-30.00", [("CO", "45", "-10.00")])]),
    ],
}  # fmt: skip


def write(name: str, segs: list[str], term: str, newline: bool) -> None:
    text = (term + ("\n" if newline else "")).join(segs) + term + ("\n" if newline else "")
    (HERE / name).write_text(text)


def main() -> None:
    std = interchange(
        [transaction("0001", "ACME HEALTH PLAN", C["standard"], "*", ":")],
        "*",
        "^",
        ":",
        "000000101",
    )
    write("standard.835", std, "~", newline=True)
    compact = interchange(
        [transaction("0001", "NORTHWIND MUTUAL", C["compact"], "|", ">")],
        "|",
        "^",
        ">",
        "000000102",
    )
    write("compact.835", compact, "~", newline=False)
    two = interchange(
        [
            transaction("0001", "ACME HEALTH PLAN", C["standard"][:1], "*", ":"),
            transaction("0002", "NORTHWIND MUTUAL", C["compact"][:1], "*", ":"),
        ],
        "*", "^", ":", "000000103",
    )  # fmt: skip
    write("two-transactions.835", two, "~", newline=True)
    expected = {
        "standard.835": C["standard"],
        "compact.835": C["compact"],
        "two-transactions.835": [C["standard"][0], C["compact"][0]],
    }
    keep = ("claim_id", "status", "charged", "paid")
    out = {f: [{k: c[k] for k in keep} for c in cs] for f, cs in expected.items()}
    (HERE / "expected.json").write_text(json.dumps(out, indent=2) + "\n")
    for f in expected:
        assert len((HERE / f).read_text().split("~")[0]) + 1 == 106, (
            f"{f}: ISA is not 106 characters"
        )


if __name__ == "__main__":
    main()
