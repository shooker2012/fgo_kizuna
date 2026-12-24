#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FGO 国服特性牵绊加成筛选工具。"""

from __future__ import annotations

import json
import re
import threading
import urllib.error
import urllib.request
import webbrowser
from datetime import datetime, timezone, timedelta
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from optimizer import optimize_party

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
SAVE_DIR = ROOT / "save"
SAVE_PATH = SAVE_DIR / "roster.json"
STATIC_DIR = ROOT / "static"
SAVE_LOCK = threading.Lock()
ATLAS_EXPORT = "https://api.atlasacademy.io/export/CN"
HOST = "127.0.0.1"
PORT = 8765
CN_TZ = timezone(timedelta(hours=8))

CLASS_LABELS = {
    "saber": "剑阶",
    "archer": "弓阶",
    "lancer": "枪阶",
    "rider": "骑阶",
    "caster": "术阶",
    "assassin": "杀阶",
    "berserker": "狂阶",
    "shielder": "盾阶",
    "ruler": "尺阶",
    "avenger": "仇阶",
    "alterEgo": "他人格",
    "moonCancer": "月癌",
    "foreigner": "降临者",
    "pretender": "伪装者",
    "beast": "兽阶",
    "beastEresh": "兽阶（埃列什）",
    "unBeastOlgaMarie": "非兽阶",
}

SCHEMA_VERSION = 5

REWARD_FUNC_TYPES = {
    "servantFriendshipUp",
    "qpUp",
    "qpDropUp",
    "friendPointUp",
    "friendPointUpDuplicate",
    "userEquipExpUp",
    "expUp",
    "eventDropUp",
    "eventDropRateUp",
    "classDropUp",
}
IGNORE_FUNC_TYPES = {"none"}

DEFAULT_OWNED_BOND_CES = {
    99, 330, 910, 1080, 1121, 1149, 1410,
    1949, 2020, 2052, 2124, 2142, 2209, 2233, 2437, 2509,
}

# 英灵肖像、英灵极点数量多且效果相同，自动计算时不纳入常用羁绊礼装。
# 英灵肖像：玛修·基列莱特单独保留，便于计算固定羁绊点数。
BULK_BOND_CE_PREFIXES = ("英灵肖像", "英灵极点")
EXTRA_COMMON_BOND_CES = {99}

TRAIT_LABELS = {
    1: "男性",
    2: "女性",
    3: "性别不明",
    100: "剑阶",
    101: "枪阶",
    102: "弓阶",
    103: "骑阶",
    104: "术阶",
    105: "杀阶",
    106: "狂阶",
    203: "星之力",
    300: "秩序",
    301: "混沌",
    303: "善",
    304: "恶",
    2654: "活在当下的人类",
    2780: "持有灵衣之人",
    2821: "兽科从者",
    2858: "七骑士",
    2883: "Fate/stay night从者",
    2801200: "所罗门（伪装者）",
}

DATA_LOCK = threading.Lock()
DATASET: dict[str, Any] | None = None


def cn_now_text() -> str:
    return datetime.now(CN_TZ).strftime("%Y-%m-%d %H:%M:%S")


def ts_to_cn(ts: int | None) -> str:
    if not ts:
        return ""
    return datetime.fromtimestamp(ts, CN_TZ).strftime("%Y-%m-%d %H:%M:%S")


def download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".tmp")
    req = urllib.request.Request(url, headers={"User-Agent": "ChaldeaFilter/1.0"})
    with urllib.request.urlopen(req, timeout=120) as resp, tmp.open("wb") as out:
        while True:
            chunk = resp.read(1024 * 256)
            if not chunk:
                break
            out.write(chunk)
    tmp.replace(dest)


def fetch_json(url: str) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": "ChaldeaFilter/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def save_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, separators=(",", ":"))
    tmp.replace(path)


def trait_ids(traits: list[dict[str, Any]] | None) -> list[int]:
    return [int(item["id"]) for item in (traits or [])]


def extract_groups(func: dict[str, Any]) -> list[list[int]]:
    overwrite = (func.get("script") or {}).get("overwriteTvals")
    if overwrite:
        return [[int(trait["id"]) for trait in group] for group in overwrite if group]
    tvals = func.get("functvals") or []
    if tvals:
        # 同一组 functvals 在牵绊礼装里按“满足其一”判定，例如星之力或恶。
        return [[int(trait["id"])] for trait in tvals]
    return []


def mlb_friendship_func(equip: dict[str, Any]) -> dict[str, Any] | None:
    chosen = None
    for skill in equip.get("skills") or []:
        detail = skill.get("detail") or ""
        if "活动限定" in detail:
            continue
        for func in skill.get("functions") or []:
            if func.get("funcType") != "servantFriendshipUp":
                continue
            rate = ((func.get("svals") or [{}])[0] or {}).get("RateCount")
            groups = extract_groups(func)
            if not groups or rate != 200:
                continue
            chosen = {
                "detail": detail,
                "rate": rate,
                "groups": groups,
                "condLimitCount": skill.get("condLimitCount"),
            }
    return chosen


def equip_face(equip: dict[str, Any]) -> str:
    faces = ((equip.get("extraAssets") or {}).get("equipFace") or {}).get("equip") or {}
    face = next(iter(faces.values()), "")
    if face:
        return face
    return f"https://static.atlasacademy.io/CN/EquipFaces/f_{equip['id']}0.png"


def parse_bond_equip(equip: dict[str, Any]) -> dict[str, Any] | None:
    best = None
    for skill in equip.get("skills") or []:
        detail = skill.get("detail") or ""
        if "活动限定" in detail or "牵绊" not in detail:
            continue
        for func in skill.get("functions") or []:
            if func.get("funcType") != "servantFriendshipUp":
                continue
            sval = ((func.get("svals") or [{}])[0] or {})
            rate_count = int(sval.get("RateCount") or 0)
            flat = int(sval.get("AddCount") or 0)
            if rate_count <= 0 and flat <= 0:
                continue
            support_match = re.search(r"助战时增加(\d+(?:\.\d+)?)%", detail)
            candidate = {
                "detail": detail.replace("[最大解放]", "").strip(),
                "rate": rate_count / 10.0,
                "supportRate": float(support_match.group(1)) if support_match else rate_count / 10.0,
                "flat": flat,
                "groups": extract_groups(func),
                "mlb": "最大解放" in detail or int(skill.get("condLimitCount") or 0) == 4,
            }
            if best is None:
                best = candidate
                continue
            best_score = (best["mlb"], best["rate"], best["flat"])
            cand_score = (candidate["mlb"], candidate["rate"], candidate["flat"])
            if cand_score > best_score:
                best = candidate
    if not best:
        return None
    groups = best["groups"]
    return {
        "id": equip["id"],
        "collectionNo": equip["collectionNo"],
        "name": equip["name"],
        "face": equip_face(equip),
        "cost": int(equip.get("cost") or 0),
        "rarity": equip.get("rarity"),
        "detail": best["detail"],
        "rate": best["rate"],
        "supportRate": best["supportRate"],
        "flat": best["flat"],
        "groups": groups,
        "traitText": group_label(groups, best["detail"]) if groups else "全体从者",
        "bond": True,
        "commonBond": (
            int(equip.get("collectionNo") or 0) in EXTRA_COMMON_BOND_CES
            or not str(equip.get("name") or "").startswith(BULK_BOND_CE_PREFIXES)
        ),
        "defaultOwned": equip["collectionNo"] in DEFAULT_OWNED_BOND_CES,
    }


def is_reward_equip(equip: dict[str, Any]) -> bool:
    types: set[str] = set()
    for skill in equip.get("skills") or []:
        for func in skill.get("functions") or []:
            func_type = str(func.get("funcType") or "")
            if func_type:
                types.add(func_type)
    types -= IGNORE_FUNC_TYPES
    return bool(types) and types <= REWARD_FUNC_TYPES


def compact_equip(equip: dict[str, Any]) -> dict[str, Any]:
    parsed = parse_bond_equip(equip)
    item = {
        "id": equip["id"],
        "collectionNo": equip["collectionNo"],
        "name": equip["name"],
        "face": equip_face(equip),
        "cost": int(equip.get("cost") or 0),
        "rarity": equip.get("rarity"),
        "bond": bool(parsed),
        "rewardCe": is_reward_equip(equip),
        "commonBond": bool(parsed and parsed.get("commonBond")),
        "rate": parsed["rate"] if parsed else 0.0,
        "supportRate": parsed["supportRate"] if parsed else 0.0,
        "flat": parsed["flat"] if parsed else 0,
        "groups": parsed["groups"] if parsed else [],
        "traitText": parsed["traitText"] if parsed else "无羁绊加成",
        "detail": parsed["detail"] if parsed else "",
        "defaultOwned": (
            parsed["defaultOwned"]
            if parsed and parsed.get("commonBond")
            else (False if parsed else True)
        ),
    }
    return item


def group_label(groups: list[list[int]], detail: str = "") -> str:
    labels = re.findall(r"〔([^〕]+)〕", detail or "")
    if labels:
        return " / ".join(labels)
    parts = []
    for group in groups:
        names = [TRAIT_LABELS.get(tid, f"特性{tid}") for tid in group]
        parts.append("且".join(names) if len(names) > 1 else names[0])
    return " 或 ".join(parts)


def servant_face(servant: dict[str, Any]) -> str:
    faces = ((servant.get("extraAssets") or {}).get("faces") or {}).get("ascension") or {}
    for key in ("4", "3", "2", "1"):
        if faces.get(key):
            return faces[key]
    if faces:
        return next(iter(faces.values()))
    return f"https://static.atlasacademy.io/CN/Faces/f_{servant['id']}0.png"


def costume_face(servant: dict[str, Any], costume_id: str) -> str:
    faces = ((servant.get("extraAssets") or {}).get("faces") or {}).get("costume") or {}
    return faces.get(str(costume_id)) or servant_face(servant)


def ascension_face(servant: dict[str, Any], stage: str) -> str:
    faces = ((servant.get("extraAssets") or {}).get("faces") or {}).get("ascension") or {}
    mapped = str(int(stage) + 1) if str(stage).isdigit() else stage
    return faces.get(mapped) or faces.get(stage) or servant_face(servant)


def build_forms(servant: dict[str, Any], costume_names: dict[str, str]) -> list[dict[str, Any]]:
    forms: list[dict[str, Any]] = []
    base_traits = trait_ids(servant.get("traits"))
    individuality = ((servant.get("ascensionAdd") or {}).get("individuality") or {})
    ascension = individuality.get("ascension") or {}
    costume = individuality.get("costume") or {}

    # 空列表表示该再临沿用基础特性，不能当成“没有任何特性”。
    if ascension:
        stages = sorted({int(stage) for stage in ascension if str(stage).isdigit()} | set(range(5)))
        for stage in stages:
            override = ascension.get(str(stage)) or []
            forms.append(
                {
                    "id": f"asc-{stage}",
                    "label": f"第{stage + 1}再临",
                    "traits": trait_ids(override) if override else base_traits,
                    "face": ascension_face(servant, str(stage)),
                }
            )
    else:
        forms.append(
            {
                "id": "default",
                "label": "默认",
                "traits": base_traits,
                "face": servant_face(servant),
            }
        )

    for costume_id, override in costume.items():
        label = costume_names.get(str(costume_id))
        if not label:
            continue
        forms.append(
            {
                "id": f"costume-{costume_id}",
                "label": label,
                "traits": trait_ids(override) if override else base_traits,
                "face": costume_face(servant, str(costume_id)),
            }
        )
    return forms


def process_dataset() -> dict[str, Any]:
    info = load_json(DATA_DIR / "info.json")
    servants_raw = load_json(DATA_DIR / "nice_servant.json")
    equips_raw = load_json(DATA_DIR / "nice_equip.json")
    basic_servants = load_json(DATA_DIR / "basic_servant.json")

    costume_names_by_svt: dict[int, dict[str, str]] = {}
    for item in basic_servants:
        names = {}
        for costume_id, costume in (item.get("costume") or {}).items():
            short_name = (costume or {}).get("shortName") or ""
            if short_name:
                names[str(costume_id)] = short_name
        costume_names_by_svt[int(item["id"])] = names

    ces = []
    bond_ces = []
    equips = []
    for equip in equips_raw:
        compact = compact_equip(equip)
        equips.append(compact)
        if compact["commonBond"]:
            bond_ces.append(compact)
        parsed = mlb_friendship_func(equip)
        if not parsed:
            continue
        ces.append(
            {
                "id": equip["id"],
                "collectionNo": equip["collectionNo"],
                "name": equip["name"],
                "face": equip_face(equip),
                "cost": int(equip.get("cost") or 0),
                "detail": parsed["detail"].replace("[最大解放]", "").strip(),
                "bonus": 20,
                "groups": parsed["groups"],
                "traitText": group_label(parsed["groups"], parsed["detail"]),
            }
        )
    ces.sort(key=lambda item: item["collectionNo"])
    bond_ces.sort(key=lambda item: item["collectionNo"])
    equips.sort(key=lambda item: item["collectionNo"])

    servants = []
    for servant in servants_raw:
        if servant.get("type") not in ("normal", "heroine"):
            continue
        forms = build_forms(servant, costume_names_by_svt.get(int(servant["id"]), {}))
        servants.append(
            {
                "id": servant["id"],
                "collectionNo": servant["collectionNo"],
                "name": servant["name"],
                "className": servant["className"],
                "classLabel": CLASS_LABELS.get(servant["className"], servant["className"]),
                "rarity": servant["rarity"],
                "cost": int(servant.get("cost") or 0),
                "face": servant_face(servant),
                "gainsBond": servant.get("type") != "heroine",
                "forms": forms,
            }
        )
    numbered = {(item["name"], item["className"]) for item in servants if item["collectionNo"] > 0}
    servants = [
        item
        for item in servants
        if item["collectionNo"] > 0 or (item["name"], item["className"]) not in numbered
    ]
    servants.sort(key=lambda item: (item["collectionNo"] or 9999, item["id"]))

    latest = max(servants, key=lambda item: (item["collectionNo"], item["id"]))
    return {
        "meta": {
            "schema": SCHEMA_VERSION,
            "region": "CN",
            "source": "Atlas Academy",
            "hash": info.get("hash"),
            "dataTimestamp": info.get("timestamp"),
            "dataTimeText": ts_to_cn(info.get("timestamp")),
            "serverTimestamp": info.get("serverTimestamp"),
            "serverTimeText": ts_to_cn(info.get("serverTimestamp")),
            "builtAt": cn_now_text(),
            "servantCount": len(servants),
            "ceCount": len(ces),
            "bondCeCount": len(bond_ces),
            "equipCount": len(equips),
            "latestServant": {
                "collectionNo": latest["collectionNo"],
                "name": latest["name"],
                "classLabel": latest["classLabel"],
            },
        },
        "ces": ces,
        "bondCes": bond_ces,
        "equips": equips,
        "servants": servants,
    }


def local_info_hash() -> str | None:
    path = DATA_DIR / "info.json"
    processed = DATA_DIR / "processed.json"
    if not path.exists() or not processed.exists():
        return None
    try:
        return load_json(path).get("hash")
    except (OSError, json.JSONDecodeError):
        return None


def refresh_data(force: bool = False) -> dict[str, Any]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    remote_info = fetch_json(f"{ATLAS_EXPORT}/info.json")
    current_hash = local_info_hash()
    need_download = force or current_hash != remote_info.get("hash")
    files = {
        "info.json": f"{ATLAS_EXPORT}/info.json",
        "nice_servant.json": f"{ATLAS_EXPORT}/nice_servant.json",
        "nice_equip.json": f"{ATLAS_EXPORT}/nice_equip.json",
        "basic_servant.json": f"{ATLAS_EXPORT}/basic_servant.json",
        "nice_trait.json": f"{ATLAS_EXPORT}/nice_trait.json",
    }
    missing = [name for name in files if not (DATA_DIR / name).exists()]
    if need_download or missing:
        print("正在同步国服最新数据...")
        for name, url in files.items():
            print(f"  下载 {name}")
            download(url, DATA_DIR / name)

    processed = DATA_DIR / "processed.json"
    if (not force) and (not need_download) and (not missing) and processed.exists():
        cached = load_json(processed)
        if (cached.get("meta") or {}).get("schema") == SCHEMA_VERSION:
            return cached

    dataset = process_dataset()
    save_json(processed, dataset)
    print(
        f"数据已更新：{dataset['meta']['servantCount']} 名从者，"
        f"{dataset['meta']['ceCount']} 张特性牵绊礼装，"
        f"{dataset['meta']['bondCeCount']} 张常用羁绊礼装"
    )
    return dataset


def get_dataset(force: bool = False) -> dict[str, Any]:
    global DATASET
    with DATA_LOCK:
        if DATASET is None or force:
            DATASET = refresh_data(force=force)
        return DATASET


def load_save() -> dict[str, Any]:
    if not SAVE_PATH.exists():
        return {}
    try:
        payload = json.loads(SAVE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def write_save(payload: dict[str, Any]) -> None:
    SAVE_DIR.mkdir(parents=True, exist_ok=True)
    tmp_path = SAVE_PATH.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp_path.replace(SAVE_PATH)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(STATIC_DIR), **kwargs)

    def log_message(self, format: str, *args: Any) -> None:
        print("[%s] %s" % (self.log_date_time_string(), format % args))

    def _send_json(self, payload: Any, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        self.send_header("Pragma", "no-cache")
        super().end_headers()

    def do_GET(self) -> None:  # noqa: N802
        if self.path.split("?", 1)[0] == "/api/dataset":
            try:
                self._send_json(get_dataset())
            except Exception as exc:  # noqa: BLE001
                self._send_json({"error": str(exc)}, 500)
            return
        if self.path.split("?", 1)[0] == "/api/save":
            try:
                with SAVE_LOCK:
                    self._send_json({"ok": True, "data": load_save(), "path": "save/roster.json"})
            except Exception as exc:  # noqa: BLE001
                self._send_json({"ok": False, "error": str(exc)}, 500)
            return
        if self.path in ("/", "/index.html"):
            self.path = "/index.html"
        return super().do_GET()

    def _read_json(self) -> Any:
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        return json.loads(raw.decode("utf-8") or "{}")

    def do_POST(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path == "/api/refresh":
            try:
                dataset = get_dataset(force=True)
                self._send_json({"ok": True, "meta": dataset["meta"]})
            except Exception as exc:  # noqa: BLE001
                self._send_json({"ok": False, "error": str(exc)}, 500)
            return
        if path == "/api/optimize":
            try:
                payload = self._read_json()
                self._send_json(optimize_party(get_dataset(), payload))
            except Exception as exc:  # noqa: BLE001
                self._send_json({"ok": False, "error": str(exc)}, 500)
            return
        if path == "/api/save":
            try:
                payload = self._read_json()
                if not isinstance(payload, dict):
                    self._send_json({"ok": False, "error": "存档格式无效。"}, 400)
                    return
                with SAVE_LOCK:
                    write_save(payload)
                self._send_json({"ok": True, "path": "save/roster.json"})
            except Exception as exc:  # noqa: BLE001
                self._send_json({"ok": False, "error": str(exc)}, 500)
            return
        self._send_json({"error": "not found"}, 404)


def main() -> None:
    STATIC_DIR.mkdir(parents=True, exist_ok=True)
    print("FGO 国服特性牵绊筛选")
    print("正在检查国服数据...")
    try:
        dataset = get_dataset()
        meta = dataset["meta"]
        print(
            f"当前数据：{meta['servantCount']} 名从者，最新收录 "
            f"No.{meta['latestServant']['collectionNo']} {meta['latestServant']['name']}"
        )
        print(f"数据时间：{meta['dataTimeText']}")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        processed = DATA_DIR / "processed.json"
        if processed.exists():
            print(f"在线更新失败，改用本地缓存：{exc}")
            global DATASET
            DATASET = load_json(processed)
        else:
            raise SystemExit(f"无法获取国服数据：{exc}") from exc

    SAVE_DIR.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    url = f"http://{HOST}:{PORT}/"
    print(f"已启动：{url}")
    print(f"存档文件：{SAVE_PATH}")
    threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")
        server.server_close()


if __name__ == "__main__":
    main()
