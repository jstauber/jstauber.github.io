"""Label 100 Czech parliamentary sentences with an open model on your own machine.

Needs a local server that speaks the OpenAI chat format, for example llama.cpp:
    llama-server -m gemma-4-E4B-it-Q4_K_M.gguf --port 8099 --jinja -c 4096
Then: python label.py > my_labels.csv     (standard library only)
"""
import json
import urllib.request

DATA = "https://huggingface.co/datasets/classla/ParlaSent/resolve/main/ParlaSent_CZ.jsonl"
SERVER = "http://127.0.0.1:8099/v1/chat/completions"
PROMPT = ("The text below is one sentence from a debate in the Czech parliament. "
          "Classify the sentiment it expresses as negative, neutral or positive. "
          "Mixed sentences take the side they lean towards. "
          "Statements without any sentiment are neutral. "
          "Respond with one word: negative, neutral or positive.")


def label(sentence):
    body = {
        "messages": [{"role": "system", "content": PROMPT},
                     {"role": "user", "content": sentence}],
        "temperature": 0, "seed": 1, "max_tokens": 8,
        "grammar": 'root ::= "negative" | "neutral" | "positive"',  # no other answer is possible
        "chat_template_kwargs": {"enable_thinking": False},
    }
    request = urllib.request.Request(SERVER, json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
    with urllib.request.urlopen(request) as reply:
        return json.load(reply)["choices"][0]["message"]["content"].strip()


if __name__ == "__main__":
    with urllib.request.urlopen(DATA) as f:
        sentences = [json.loads(next(f)) for _ in range(100)]
    print("row,human,model")
    for i, s in enumerate(sentences):
        print(i, s["label"].lower(), label(s["sentence"]), sep=",", flush=True)
