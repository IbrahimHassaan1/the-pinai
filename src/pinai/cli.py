"""`pinai` CLI: argparse root per contracts/cli.md.

US1 delivers the `subtitle` subcommand; organize/batch/train are added by
later phases (US2/US3/US4) as subparsers on this same parser.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pinai.config import RunConfig
from pinai.log import get_logger


def _global_parent() -> argparse.ArgumentParser:
    """Options parser shared via parents=[] so globals work before the
    subcommand and inherit subparser defaults correctly in one namespace."""
    parent = argparse.ArgumentParser(add_help=False)
    parent.add_argument("--seed", type=int, default=42)
    parent.add_argument("--device", choices=["auto", "cpu", "cuda"], default="auto")
    parent.add_argument("--log-level", choices=["INFO", "DEBUG"], default="INFO")
    parent.add_argument("--json", action="store_true", dest="as_json",
                        help="machine-readable result on stdout, logs to stderr")
    return parent


def _build_config(args) -> RunConfig:
    cfg = RunConfig(seed=args.seed, device=args.device)
    if getattr(args, "whisper_model", None):
        cfg.whisper_model = args.whisper_model
    if getattr(args, "chunk_frames", None):
        cfg.chunk_frames = args.chunk_frames
    return cfg


def _emit(result: dict, as_json: bool) -> None:
    if as_json:
        serializable = {k: (str(v) if isinstance(v, Path) else v)
                        for k, v in result.items()}
        print(json.dumps(serializable, indent=2, ensure_ascii=False))


def cmd_subtitle(args) -> int:
    """`pinai subtitle VIDEO ...` — exit 0 ok (incl. no_dialogue), 2 setup, 3 gated ckpt."""
    log = get_logger()
    video = Path(args.video)
    if not video.is_file():
        log.error(f"video not found: {video}")
        return 2
    if args.srt and not Path(args.srt).is_file():
        log.error(f"srt sidecar not found: {args.srt}")
        return 2
    out_dir = Path(args.o) if args.o else video.parent
    cfg = _build_config(args)
    cfg.resolve_device()   # logged CPU fallback line (research R8)

    from pinai.pipeline import subtitle_title

    try:
        result = subtitle_title(
            cfg, video, out_dir,
            srt_path=args.srt, enhance_ckpt=args.enhance,
            fps=args.fps, force=args.force,
        )
    except ValueError as exc:
        # gated checkpoint refusal (contract: exit 3) or probe/setup issues
        if "psnr_gate_passed" in str(exc) or "checkpoint" in str(exc).lower():
            log.error(str(exc))
            return 3
        raise
    _emit(result, args.as_json)
    return 0


def cmd_organize(args) -> int:
    """`pinai organize SOURCE_DIR LIBRARY_DIR` — exit 0 ok, 2 unusable source."""
    log = get_logger()
    from pinai.organize.organizer import organize

    try:
        report = organize(args.source_dir, args.library_dir, cfg=_build_config(args))
    except FileNotFoundError as exc:
        log.error(str(exc))
        return 2
    if args.as_json:
        print(json.dumps(report.decisions, indent=2, ensure_ascii=False))
    return 0


def cmd_batch(args) -> int:
    """`pinai batch DOWNLOADS_DIR OUT_DIR ...` — exit 0 loop completed, 2 setup."""
    log = get_logger()
    downloads = Path(args.downloads_dir)
    if not downloads.is_dir():
        log.error(f"downloads directory does not exist: {downloads}")
        return 2
    cfg = _build_config(args)

    from pinai.pipeline import run_batch

    try:
        report = run_batch(cfg, downloads, args.out_dir,
                           library_dir=args.library_dir, enhance_ckpt=args.enhance,
                           fps=args.fps, force=args.force)
    except (FileNotFoundError, OSError) as exc:   # disk precheck etc. -> setup error
        log.error(str(exc))
        return 2
    _emit(report, args.as_json)
    return 0


def cmd_train(args) -> int:
    """`pinai train VIDEO_OR_DIR -o CHECKPOINT` — exit 0, 2 setup, 4 PSNR gate fail."""
    log = get_logger()
    source = Path(args.source)
    if not source.exists():
        log.error(f"training source not found: {source}")
        return 2
    cfg = _build_config(args)
    cfg.epochs = args.epochs
    cfg.noise_std = args.noise_std
    cfg.lr = args.lr
    cfg.batch_size = args.batch_size

    from pinai.enhance.train import train_denoiser

    try:
        meta = train_denoiser(cfg, source, Path(args.o))
    except (FileNotFoundError, ValueError) as exc:
        log.error(str(exc))
        return 2
    if args.as_json:
        print(json.dumps(meta, indent=2, ensure_ascii=False))
    # contract exit 4: checkpoint saved but improvement gate not cleared
    return 0 if meta["psnr_gate_passed"] else 4


def build_parser() -> argparse.ArgumentParser:
    globals_parent = _global_parent()
    parser = argparse.ArgumentParser(prog="pinai",
                                     description="PinAi media organizer & auto-subtitle pipeline")
    sub = parser.add_subparsers(dest="command", required=True)

    p_sub = sub.add_parser("subtitle", parents=[globals_parent],
                           help="subtitle one video end-to-end (US1)")
    p_sub.add_argument("video", help="input video file")
    p_sub.add_argument("-o", default=None, help="output directory (default: input's dir)")
    p_sub.add_argument("--srt", default=None,
                       help="re-render from an existing sidecar; skips ASR entirely (FR-013)")
    p_sub.add_argument("--enhance", default=None, metavar="CHECKPOINT",
                       help="denoise frames with a trained checkpoint (US4)")
    p_sub.add_argument("--fps", type=float, default=None,
                       help="override fps when undetectable")
    p_sub.add_argument("--whisper-model", default=None, help="whisper model size (default base)")
    p_sub.add_argument("--chunk-frames", type=int, default=None,
                       help="frames per streamed chunk (default 256)")
    p_sub.add_argument("--force", action="store_true",
                       help="redo even if outputs already exist")
    p_sub.set_defaults(func=cmd_subtitle)

    p_org = sub.add_parser("organize", parents=[globals_parent],
                           help="copy messy downloads into a clean library (US2)")
    p_org.add_argument("source_dir", help="downloads directory (read-only)")
    p_org.add_argument("library_dir", help="destination library root")
    p_org.set_defaults(func=cmd_organize)

    p_batch = sub.add_parser("batch", parents=[globals_parent],
                             help="organize + subtitle the whole downloads folder (US3)")
    p_batch.add_argument("downloads_dir")
    p_batch.add_argument("out_dir", help="run outputs (library/ + run-report.json)")
    p_batch.add_argument("--library-dir", default=None,
                         help="organize destination (default: OUT_DIR/library)")
    p_batch.add_argument("--enhance", default=None, metavar="CHECKPOINT")
    p_batch.add_argument("--fps", type=float, default=None)
    p_batch.add_argument("--whisper-model", default=None)
    p_batch.add_argument("--chunk-frames", type=int, default=None)
    p_batch.add_argument("--force", action="store_true")
    p_batch.set_defaults(func=cmd_batch)

    p_train = sub.add_parser("train", parents=[globals_parent],
                             help="train the CNN denoiser on a video/folder (US4)")
    p_train.add_argument("source", metavar="VIDEO_OR_DIR")
    p_train.add_argument("-o", required=True, metavar="CHECKPOINT",
                         help="output model.pt path")
    p_train.add_argument("--epochs", type=int, default=5)
    p_train.add_argument("--noise-std", type=float, default=0.15)
    p_train.add_argument("--lr", type=float, default=1e-3)
    p_train.add_argument("--batch-size", type=int, default=32)
    p_train.set_defaults(func=cmd_train)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    from pinai.log import configure
    configure(level=args.log_level, quiet=args.as_json)
    # seed only: deterministic noise/shuffles if torch or whisper is used.
    # Device resolution happens lazily inside the heavy stages (R8).
    _build_config(args).apply_seed()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
