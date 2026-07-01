#!/usr/bin/env python3
"""Evaluate board/ONNX/PyTorch YOLO26n on a fixed COCO val2017 subset."""

from __future__ import annotations

import argparse
import json
import os
import random
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

import numpy as np

from compare_yolo26n_board_output import letterbox, unletterbox_xyxy

COCO_URLS = {
    "val2017.zip": "http://images.cocodataset.org/zips/val2017.zip",
    "annotations_trainval2017.zip": "http://images.cocodataset.org/annotations/annotations_trainval2017.zip",
}
SSH_OPTS = [
    "-o",
    "BatchMode=yes",
    "-o",
    "ConnectTimeout=10",
    "-o",
    "StrictHostKeyChecking=no",
    "-o",
    "UserKnownHostsFile=/tmp/sigmastar-ifliegen-known_hosts",
    "-o",
    "HostKeyAlgorithms=+ssh-rsa",
    "-o",
    "PubkeyAcceptedAlgorithms=+ssh-rsa",
    "-o",
    "ControlMaster=auto",
    "-o",
    "ControlPersist=300",
    "-o",
    "ControlPath=/tmp/sigmastar-ifliegen-%r@%h:%p",
]


def ensure_coco(data_dir: Path) -> tuple[Path, Path]:
    data_dir.mkdir(parents=True, exist_ok=True)
    for name, url in COCO_URLS.items():
        dst = data_dir / name
        if not dst.exists():
            print(f"download {url}")
            urllib.request.urlretrieve(url, dst)
        marker = data_dir / (name + ".extracted")
        if not marker.exists():
            with zipfile.ZipFile(dst) as zf:
                zf.extractall(data_dir)
            marker.write_text("ok\n", encoding="utf-8")
    return data_dir / "val2017", data_dir / "annotations" / "instances_val2017.json"


def bgr_to_nv12(image: np.ndarray, size: int = 640) -> bytes:
    import cv2

    letterboxed, _, _, _ = letterbox(image, size)
    i420 = cv2.cvtColor(letterboxed, cv2.COLOR_BGR2YUV_I420).reshape(-1)
    y_size = size * size
    uv_size = y_size // 4
    y = i420[:y_size]
    u = i420[y_size : y_size + uv_size]
    v = i420[y_size + uv_size : y_size + uv_size * 2]
    uv = np.empty(uv_size * 2, dtype=np.uint8)
    uv[0::2] = u
    uv[1::2] = v
    return np.concatenate([y, uv]).tobytes()


def ssh_cmd(args: argparse.Namespace, remote_cmd: str) -> list[str]:
    return ["ssh", "-i", str(args.board_key), *SSH_OPTS, args.board_host, remote_cmd]


def board_infer(args: argparse.Namespace, nv12: bytes) -> np.ndarray:
    remote = (
        f"cat > {args.board_dir}/coco_eval_input_nv12.bin; "
        f"cd {args.board_dir}; "
        f"LD_LIBRARY_PATH=/config/lib ./{args.runner} {args.model} "
        "coco_eval_input_nv12.bin coco_eval_output.bin 1 0 >/tmp/yolo26n_coco_eval.log 2>&1; "
        "status=$?; cat /tmp/yolo26n_coco_eval.log >&2; "
        "if [ $status -ne 0 ]; then exit $status; fi; "
        "cat coco_eval_output.bin"
    )
    proc = subprocess.run(ssh_cmd(args, remote), input=nv12, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.decode("utf-8", errors="replace"))
    if len(proc.stdout) != 300 * 6 * 4:
        raise RuntimeError(f"board output size mismatch: {len(proc.stdout)}")
    return np.frombuffer(proc.stdout, dtype=np.float32).copy().reshape(300, 6)


def contiguous_to_coco_categories(model_names: dict[int, str], coco) -> dict[int, int]:
    cats = coco.loadCats(coco.getCatIds())
    name_to_id = {cat["name"]: cat["id"] for cat in cats}
    return {int(idx): name_to_id[name] for idx, name in model_names.items() if name in name_to_id}


def rows_to_coco_dets(
    image_id: int,
    rows: np.ndarray,
    width: int,
    height: int,
    class_to_cat: dict[int, int],
    score_threshold: float,
    scale: float,
    left: int,
    top: int,
) -> list[dict]:
    keep = rows[:, 4] >= score_threshold
    kept = rows[keep].astype(np.float32).copy()
    if kept.size == 0:
        return []
    boxes = unletterbox_xyxy(kept[:, :4], scale, left, top, width, height)
    out = []
    for box, row in zip(boxes, kept):
        cls = int(round(float(row[5])))
        if cls not in class_to_cat:
            continue
        x1, y1, x2, y2 = [float(x) for x in box]
        if x2 <= x1 or y2 <= y1:
            continue
        out.append(
            {
                "image_id": int(image_id),
                "category_id": int(class_to_cat[cls]),
                "bbox": [x1, y1, x2 - x1, y2 - y1],
                "score": float(row[4]),
            }
        )
    return out


def torch_to_coco_dets(image_id: int, boxes: np.ndarray, class_to_cat: dict[int, int], score_threshold: float) -> list[dict]:
    out = []
    for row in boxes:
        if float(row[4]) < score_threshold:
            continue
        cls = int(round(float(row[5])))
        if cls not in class_to_cat:
            continue
        x1, y1, x2, y2 = [float(x) for x in row[:4]]
        if x2 <= x1 or y2 <= y1:
            continue
        out.append(
            {
                "image_id": int(image_id),
                "category_id": int(class_to_cat[cls]),
                "bbox": [x1, y1, x2 - x1, y2 - y1],
                "score": float(row[4]),
            }
        )
    return out


def evaluate_json(coco, image_ids: list[int], result_path: Path) -> dict:
    from pycocotools.cocoeval import COCOeval

    if result_path.stat().st_size == 0 or json.loads(result_path.read_text(encoding="utf-8")) == []:
        return {"AP": 0.0, "AP50": 0.0, "AP75": 0.0, "APs": 0.0, "APm": 0.0, "APl": 0.0}
    detections = coco.loadRes(str(result_path))
    evaluator = COCOeval(coco, detections, "bbox")
    evaluator.params.imgIds = image_ids
    evaluator.evaluate()
    evaluator.accumulate()
    evaluator.summarize()
    keys = ["AP", "AP50", "AP75", "APs", "APm", "APl"]
    return {key: float(value) for key, value in zip(keys, evaluator.stats[:6])}


def box_iou_xywh(a: list[float], b: list[float]) -> float:
    ax1, ay1, aw, ah = a
    bx1, by1, bw, bh = b
    ax2, ay2 = ax1 + aw, ay1 + ah
    bx2, by2 = bx1 + bw, by1 + bh
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    union = aw * ah + bw * bh - inter
    return inter / union if union else 0.0


def error_examples(coco, image_ids: list[int], image_dir: Path, board_dets: list[dict], limit: int = 8) -> list[dict]:
    by_image: dict[int, list[dict]] = {}
    for det in board_dets:
        if det["score"] >= 0.25:
            by_image.setdefault(det["image_id"], []).append(det)
    examples = []
    for image_id in image_ids:
        anns = [ann for ann in coco.loadAnns(coco.getAnnIds(imgIds=[image_id], iscrowd=False)) if ann.get("area", 0) > 0]
        dets = by_image.get(image_id, [])
        used: set[int] = set()
        tp = 0
        fp = 0
        for det in sorted(dets, key=lambda d: d["score"], reverse=True):
            best = -1
            best_iou = 0.0
            for idx, ann in enumerate(anns):
                if idx in used or ann["category_id"] != det["category_id"]:
                    continue
                score = box_iou_xywh(det["bbox"], ann["bbox"])
                if score > best_iou:
                    best_iou = score
                    best = idx
            if best >= 0 and best_iou >= 0.5:
                used.add(best)
                tp += 1
            else:
                fp += 1
        fn = len(anns) - len(used)
        img = coco.loadImgs([image_id])[0]
        cats = {cat["id"]: cat["name"] for cat in coco.loadCats(coco.getCatIds())}
        examples.append(
            {
                "image_id": int(image_id),
                "file_name": img["file_name"],
                "image_path": str(image_dir / img["file_name"]),
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "gt": [{"bbox": ann["bbox"], "category_id": ann["category_id"], "name": cats[ann["category_id"]]} for ann in anns],
                "board": [
                    {"bbox": det["bbox"], "category_id": det["category_id"], "name": cats.get(det["category_id"], str(det["category_id"])), "score": det["score"]}
                    for det in dets[:30]
                ],
            }
        )
    examples.sort(key=lambda row: (row["fn"] + row["fp"], row["fn"]), reverse=True)
    return examples[:limit]


def select_subset(coco, n: int, seed: int) -> list[int]:
    image_ids = []
    for image_id in coco.getImgIds():
        anns = coco.loadAnns(coco.getAnnIds(imgIds=[image_id], iscrowd=False))
        if any(ann.get("area", 0) > 0 for ann in anns):
            image_ids.append(image_id)
    rng = random.Random(seed)
    rng.shuffle(image_ids)
    return image_ids[:n]


def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def self_test() -> None:
    assert box_iou_xywh([0, 0, 10, 10], [0, 0, 10, 10]) == 1.0
    assert box_iou_xywh([0, 0, 10, 10], [20, 20, 5, 5]) == 0.0
    rows = np.array([[1, 2, 11, 22, 0.9, 0]], dtype=np.float32)
    dets = rows_to_coco_dets(7, rows, 20, 30, {0: 1}, 0.01, 1.0, 0, 0)
    assert dets == [{"image_id": 7, "category_id": 1, "bbox": [1.0, 2.0, 10.0, 20.0], "score": 0.8999999761581421}]
    print("self-test ok")


def main() -> None:
    if "--self-test" in sys.argv:
        self_test()
        return

    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--data-dir", default="data/coco2017", type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--onnx", required=True, type=Path)
    parser.add_argument("--weights", required=True, type=Path)
    parser.add_argument("--n", type=int, default=100)
    parser.add_argument("--seed", type=int, default=8627)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--score-threshold", type=float, default=0.001)
    parser.add_argument("--skip-board", action="store_true")
    parser.add_argument("--board-host", default=os.environ.get("YOLO26N_BOARD_HOST", "root@192.168.31.240"))
    parser.add_argument(
        "--board-key",
        default=Path(os.environ.get("YOLO26N_BOARD_KEY", "~/.ssh/id_rsa")).expanduser(),
        type=Path,
    )
    parser.add_argument("--board-dir", default="/customer/yolo26n")
    parser.add_argument("--runner", default="yolo26n_offline_runner_glibc230")
    parser.add_argument("--model", default="yolo26n_640x640_i31_26042818.img")
    args = parser.parse_args()

    from pycocotools.coco import COCO
    from ultralytics import YOLO
    import cv2

    args.out_dir.mkdir(parents=True, exist_ok=True)
    image_dir, annotation_path = ensure_coco(args.data_dir)
    coco = COCO(str(annotation_path))
    image_ids = select_subset(coco, args.n, args.seed)
    write_json(args.out_dir / "subset_image_ids.json", image_ids)

    torch_model = YOLO(str(args.weights))
    class_to_cat = contiguous_to_coco_categories(torch_model.names, coco)
    import onnxruntime as ort

    onnx_session = ort.InferenceSession(str(args.onnx), providers=["CPUExecutionProvider"])
    onnx_name = onnx_session.get_inputs()[0].name
    detections = {"board": [], "onnx": [], "pytorch": []}

    for index, image_id in enumerate(image_ids, 1):
        img = coco.loadImgs([image_id])[0]
        path = image_dir / img["file_name"]
        image = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if image is None:
            raise FileNotFoundError(path)
        height, width = image.shape[:2]
        letterboxed, scale, left, top = letterbox(image, args.imgsz)

        rgb = cv2.cvtColor(letterboxed, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
        onnx_input = np.transpose(rgb, (2, 0, 1))[None]
        onnx_rows = onnx_session.run(None, {onnx_name: onnx_input})[0].reshape(300, 6)
        detections["onnx"].extend(
            rows_to_coco_dets(image_id, onnx_rows, width, height, class_to_cat, args.score_threshold, scale, left, top)
        )

        torch_result = torch_model(str(path), imgsz=args.imgsz, conf=args.score_threshold, verbose=False, device="cpu")[0]
        detections["pytorch"].extend(
            torch_to_coco_dets(image_id, torch_result.boxes.data.cpu().numpy().astype(np.float32), class_to_cat, args.score_threshold)
        )

        if not args.skip_board:
            board_rows = board_infer(args, bgr_to_nv12(image, args.imgsz))
            detections["board"].extend(
                rows_to_coco_dets(image_id, board_rows, width, height, class_to_cat, args.score_threshold, scale, left, top)
            )

        if index % 10 == 0 or index == len(image_ids):
            print(f"processed {index}/{len(image_ids)}")

    for name, rows in detections.items():
        if name == "board" and args.skip_board:
            continue
        write_json(args.out_dir / f"{name}_detections.json", rows)

    metrics = {}
    for name in detections:
        path = args.out_dir / f"{name}_detections.json"
        if path.exists():
            metrics[name] = evaluate_json(coco, image_ids, path)
    write_json(args.out_dir / "metrics.json", metrics)
    if "board" in metrics:
        write_json(args.out_dir / "board_error_examples.json", error_examples(coco, image_ids, image_dir, detections["board"]))
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
