#!/usr/bin/env python3
import argparse
import json
import logging
import signal
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import psutil
import requests


@dataclass
class Config:
    server_url: str
    api_key: str
    interval_seconds: int = 5
    log_file: Optional[str] = None
    verify_tls: bool = True
    timeout_seconds: int = 5

    @staticmethod
    def from_file(path: Path) -> "Config":
        data = json.loads(path.read_text(encoding="utf-8"))
        return Config(
            server_url=data["server_url"],
            api_key=data["api_key"],
            interval_seconds=int(data.get("interval_seconds", 5)),
            log_file=data.get("log_file"),
            verify_tls=bool(data.get("verify_tls", True)),
            timeout_seconds=int(data.get("timeout_seconds", 5)),
        )


def setup_logging(log_file: Optional[str]) -> None:
    fmt = "%(asctime)s %(levelname)s [agent] %(message)s"
    logging.basicConfig(level=logging.INFO, format=fmt,
                        handlers=[logging.StreamHandler()])
    if log_file:
        fh = logging.FileHandler(log_file)
        fh.setLevel(logging.INFO)
        fh.setFormatter(logging.Formatter(fmt))
        logging.getLogger().addHandler(fh)


def collect_stats() -> dict:
    cpu = psutil.cpu_percent(interval=None)
    vm = psutil.virtual_memory()
    du = psutil.disk_usage("/")
    # Network: bytes per second since last call
    net1 = psutil.net_io_counters()
    time.sleep(1)
    net2 = psutil.net_io_counters()
    tx_bps = int(net2.bytes_sent - net1.bytes_sent)
    rx_bps = int(net2.bytes_recv - net1.bytes_recv)
    return {
        "cpu_usage": float(cpu),
        "ram_used": int(vm.used / 1024 / 1024),
        "ram_total": int(vm.total / 1024 / 1024),
        "disk_used": int(du.used / 1024 / 1024),
        "disk_total": int(du.total / 1024 / 1024),
        "net_tx_bps": tx_bps,
        "net_rx_bps": rx_bps,
    }


def post_stats(cfg: Config, payload: dict) -> bool:
    url = cfg.server_url.rstrip("/") + "/api/stats"
    try:
        r = requests.post(url, headers={"X-API-Key": cfg.api_key, "Content-Type": "application/json"},
                          json=payload, timeout=cfg.timeout_seconds, verify=cfg.verify_tls)
        if r.status_code in (200, 202):
            return True
        logging.warning("post failed status=%s body=%s",
                        r.status_code, r.text[:200])
        return False
    except Exception as e:
        logging.exception("post error: %s", e)
        return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True, help="path to config.json")
    args = parser.parse_args()

    cfg_path = Path(args.config)
    cfg = Config.from_file(cfg_path)
    setup_logging(cfg.log_file)
    logging.info("agent started, interval=%ss, server=%s",
                 cfg.interval_seconds, cfg.server_url)

    should_stop = False

    def _stop(signum, frame):
        nonlocal should_stop
        should_stop = True

    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)

    backoff = 1
    while not should_stop:
        payload = collect_stats()
        ok = post_stats(cfg, payload)
        if ok:
            backoff = 1
        else:
            backoff = min(backoff * 2, 60)
            logging.info("retry in %ss", backoff)
            time.sleep(backoff)
            continue
        time.sleep(cfg.interval_seconds)


if __name__ == "__main__":
    main()
