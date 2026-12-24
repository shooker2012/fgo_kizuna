# -*- coding: utf-8 -*-
from app import DATA_DIR, process_dataset, save_json


def form_ok(form, ce):
    traits = set(form["traits"])
    return any(all(trait_id in traits for trait_id in group) for group in ce["groups"])


def main():
    ds = process_dataset()
    save_json(DATA_DIR / "processed.json", ds)
    print("meta", ds["meta"])
    print("ces:")
    for ce in ds["ces"]:
        print(ce["collectionNo"], ce["name"], ce["traitText"], ce["groups"])

    print("--- coverage ---")
    for ce in ds["ces"]:
        any_n = all_n = 0
        for servant in ds["servants"]:
            hits = [form_ok(form, ce) for form in servant["forms"]]
            if any(hits):
                any_n += 1
            if hits and all(hits):
                all_n += 1
        print(ce["name"], "any", any_n, "allforms", all_n)

    ces = [ce for ce in ds["ces"] if ce["collectionNo"] in (1949, 2052)]
    combo = []
    for servant in ds["servants"]:
        if any(all(form_ok(form, ce) for ce in ces) for form in servant["forms"]):
            combo.append(servant)
    print("kemono+lawfulgood", len(combo))
    print(", ".join(f"{s['collectionNo']}:{s['name']}" for s in combo))

    miyu = next(s for s in ds["servants"] if s["collectionNo"] == 449)
    ce = next(c for c in ds["ces"] if c["collectionNo"] == 2052)
    print("miyu forms:")
    for form in miyu["forms"]:
        print(" ", form["label"], form_ok(form, ce))


if __name__ == "__main__":
    main()
