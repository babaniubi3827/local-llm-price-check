#!/usr/bin/env python3
"""Structured price checks with a local LLM.

Talk to any OpenAI-compatible local inference server (oMLX, LM Studio,
Ollama, ...) and ask it for a price range in strict JSON. Also measures
real generation speed (tokens/second) so you can tell whether a model is
actually fast enough for this job.

Only the Python standard library is used -- no pip install needed.

Examples:
    python3 pricecheck.py --product "DJI Mini 5 Pro"
    python3 pricecheck.py --product "iPhone 17 Pro Max 256GB" --endpoint http://127.0.0.1:1234/v1
    python3 pricecheck.py --product "大疆 Mini 5 Pro" --model qwen3-30b-a3b --lang zh
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request

DEFAULT_ENDPOINT = "http://127.0.0.1:8000/v1"  # oMLX default

PROMPTS = {
    "zh": (
        "你是一个比价助手。请查询下面商品的当前市场价格区间，"
        "只返回一个 JSON 对象，不要任何额外文字、不要用 ``` 包裹。\n"
        "字段要求：\n"
        '- "商品": 商品名称\n'
        '- "价格区间": 例如 "¥6000-¥7000"，不知道就写 "未知"\n'
        '- "货币": 例如 "CNY"\n'
        '- "来源": 你依据的信息来源列表，例如 ["京东", "淘宝"]\n'
        '- "备注": 一句话提醒，例如价格是参考价、购买前请核实\n'
        "商品：{product}"
    ),
    "en": (
        "You are a price-check assistant. Look up the current market price "
        "range for the product below and return ONLY a JSON object, no extra "
        "text, no ``` fences.\n"
        "Fields:\n"
        '- "product": product name\n'
        '- "price_range": e.g. "$500-$600", or "unknown"\n'
        '- "currency": e.g. "USD"\n'
        '- "sources": list of sources you base this on, e.g. ["Amazon", "eBay"]\n'
        '- "notes": one sentence, e.g. prices are indicative, verify before buying\n'
        "Product: {product}"
    ),
}


def http_json(method, url, payload=None, timeout=120):
    """Minimal JSON-over-HTTP helper using only the standard library."""
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            detail = exc.read().decode("utf-8", "replace")
        except Exception:
            detail = ""
        raise RuntimeError(f"HTTP {exc.code} from {url}: {detail[:300]}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"cannot reach {url}: {exc.reason}") from exc


def pick_model(endpoint, wanted, timeout):
    """Return the model id to use: --model wins, else the first /v1/models entry."""
    if wanted:
        return wanted
    _, body = http_json("GET", endpoint.rstrip("/") + "/models", timeout=timeout)
    models = body.get("data") or []
    if not models:
        raise RuntimeError("server returned no models at /v1/models")
    return models[0]["id"]


def price_check(product, endpoint, model, temperature, max_tokens, lang, timeout):
    """Run one price check. Returns (result_dict, stats_dict)."""
    model_id = pick_model(endpoint, model, timeout)
    prompt = PROMPTS[lang].format(product=product)
    payload = {
        "model": model_id,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    started = time.monotonic()
    _, body = http_json(
        "POST", endpoint.rstrip("/") + "/chat/completions", payload, timeout=timeout
    )
    elapsed = time.monotonic() - started

    choices = body.get("choices") or []
    if not choices:
        raise RuntimeError(f"server returned no choices: {json.dumps(body)[:300]}")
    text = (choices[0].get("message") or {}).get("content") or ""
    usage = body.get("usage") or {}
    completion_tokens = usage.get("completion_tokens")
    if completion_tokens is None:
        # Fallback estimate when the server reports no usage: ~4 chars/token.
        completion_tokens = max(1, len(text) // 4)
    tokens_per_second = completion_tokens / elapsed if elapsed > 0 else 0.0

    try:
        result = json.loads(text)
    except json.JSONDecodeError:
        raise RuntimeError(
            "model did not return valid JSON. Raw output:\n" + text[:1000]
        ) from None
    stats = {
        "model": model_id,
        "endpoint": endpoint,
        "elapsed_seconds": round(elapsed, 2),
        "completion_tokens": completion_tokens,
        "tokens_per_second": round(tokens_per_second, 1),
    }
    return result, stats


def main(argv=None):
    parser = argparse.ArgumentParser(description="Price check with a local LLM.")
    parser.add_argument("--product", required=True, help="product to check, e.g. 'DJI Mini 5 Pro'")
    parser.add_argument("--endpoint", default=DEFAULT_ENDPOINT,
                        help=f"OpenAI-compatible base URL (default: {DEFAULT_ENDPOINT})")
    parser.add_argument("--model", default=None,
                        help="model id; default: first model from /v1/models")
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--max-tokens", type=int, default=300)
    parser.add_argument("--lang", choices=["zh", "en"], default="zh")
    parser.add_argument("--timeout", type=int, default=120,
                        help="HTTP timeout in seconds")
    args = parser.parse_args(argv)

    try:
        result, stats = price_check(
            args.product, args.endpoint, args.model,
            args.temperature, args.max_tokens, args.lang, args.timeout,
        )
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:  # defensive: malformed server reply
        print(f"error: server returned invalid JSON: {exc}", file=sys.stderr)
        return 2

    print(json.dumps(result, ensure_ascii=False, indent=2))
    print(f"-- model: {stats['model']} | {stats['elapsed_seconds']}s | "
          f"{stats['completion_tokens']} tokens | {stats['tokens_per_second']} tok/s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
