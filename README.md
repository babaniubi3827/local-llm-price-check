# local-llm-price-check

用本地大模型做结构化比价。问一次，返回一个干净的 JSON，并实测生成速度（tokens/秒）。

Structured price checks with a local LLM. One question, one clean JSON
answer, plus a real measured generation speed (tokens/second).

## 为什么做这个 / Why

本地跑大模型比价，关键问题不是“能不能答”，而是“够不够快、答案稳不稳”。
一个 27B 的稠密模型在 32GB 内存的机器上只有约 10 tok/s，太慢；
MoE 模型（例如 Qwen 35B-A3B，激活参数约 3B）要快得多。
这个小工具就是用来实测的：同样的提示词，量一下速度、看一下 JSON 能不能解析。

The key question for price checks on a local model is not "can it answer"
but "is it fast enough, and is the answer stable". A ~27B dense model runs
at roughly 10 tok/s on a 32 GB machine -- too slow. A MoE model (e.g. Qwen
35B-A3B, ~3B active params) is much faster. This tool measures exactly that:
same prompt, real speed, and whether the JSON parses.

## 要求 / Requirements

- Python 3.8+，只用标准库，不用装任何依赖
- 一个 OpenAI 兼容的本地推理服务，例如：
  - [oMLX](https://github.com/jundot/omlx)（默认 `http://127.0.0.1:8000/v1`）
  - LM Studio（`http://127.0.0.1:1234/v1`）
  - Ollama（`http://127.0.0.1:11434/v1`）

Python 3.8+, standard library only, no dependencies. Any OpenAI-compatible
local server works: oMLX (default), LM Studio, Ollama.

## 用法 / Usage

```bash
# 默认连 oMLX，模型自动取 /v1/models 的第一个
python3 pricecheck.py --product "大疆 Mini 5 Pro"

# 指定服务和模型
python3 pricecheck.py --product "iPhone 17 Pro Max 256GB" \
  --endpoint http://127.0.0.1:1234/v1 --model qwen3-30b-a3b

# 英文输出
python3 pricecheck.py --product "DJI Mini 5 Pro" --lang en
```

输出示例 / Sample output（见 `examples/sample-output.json`）：

```json
{
  "商品": "大疆 Mini 5 Pro",
  "价格区间": "¥5999-¥6999",
  "货币": "CNY",
  "来源": ["京东", "大疆官网"],
  "备注": "价格为参考价，购买前请核实"
}
-- model: qwen3-30b-a3b | 8.4s | 132 tokens | 15.7 tok/s
```

## 合格标准 / Pass bar

- JSON 能解析，价格区间合理
- 速度明显快于 10 tok/s（27B 稠密模型的水平）
- 跑的时候不影响机器上其他常驻程序（例如 WorkBuddy）

- JSON parses and the price range is plausible
- Clearly faster than 10 tok/s (the ~27B dense baseline)
- Does not disturb other resident apps while running

## 注意 / Notes

- 模型给的是参考价，来自训练数据，不是实时行情，下单前请到电商平台核实。
- 价格区间、来源都以模型输出为准，本工具不做二次校验。

- Prices come from the model's knowledge, not live market data.
  Always verify on a shopping site before buying.

## License

MIT
