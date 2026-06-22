import requests
import json
import warnings

# 关闭 SSL 警告
warnings.filterwarnings("ignore", message="Unverified HTTPS request")

# ============ 配置 ============
URL = "https://10.253.11.13:9080/appforge/openapi/v1/InvokeApp/app-kpvh05uf"
TOKEN = "2aa979a2ed4b0de70eee1e7d62272be5"

HEADERS = {
    "Authorization": f"bearer {TOKEN}",
    "Content-Type": "application/json",
    "Accept": "*/*",
    "Connection": "keep-alive",
}


def invoke_app(query: str, app_id: str = "app-kpvh05uf", stream_print: bool = True) -> str:
    """
    调用大模型应用，解析 SSE 流式响应
    返回：完整的回答文本
    """
    payload = {
        "id": app_id,
        "query": query,
    }

    response = requests.post(
        URL,
        headers=HEADERS,
        json=payload,
        verify=False,
        timeout=120,
        stream=True,  # 启用流式读取
    )
    response.raise_for_status()

    # 强制指定 UTF-8 编码（解决中文乱码）
    response.encoding = "utf-8"

    full_text = ""
    last_text = None  # 用于去重连续相同的 text_chunk

    # 逐行解析 SSE 事件
    for line in response.iter_lines(decode_unicode=True):
        if not line or not line.startswith("data: "):
            continue

        # 提取 JSON 部分
        json_str = line[6:]  # 去掉 "data: " 前缀
        try:
            event = json.loads(json_str)
        except json.JSONDecodeError:
            continue

        event_type = event.get("event")

        # 只提取 text_chunk 事件中的文本
        if event_type == "text_chunk":
            text = event.get("data", {}).get("text", "")
            # 去重：跳过连续重复的文本块
            if text and text != last_text:
                full_text += text
                last_text = text
                if stream_print:
                    print(text, end="", flush=True)
            elif text == last_text:
                continue  # 跳过重复

        # workflow 结束事件（可选：提取最终输出）
        elif event_type == "workflow_finished":
            outputs = event.get("data", {}).get("outputs", {})
            if outputs and not full_text:
                full_text = outputs.get("answer", "") or outputs.get("text", "") or str(outputs)

    if stream_print:
        print()  # 换行

    return full_text


def invoke_app_blocking(query: str, app_id: str = "app-kpvh05uf") -> str:
    """非流式调用，等待完成后返回完整文本"""
    return invoke_app(query, app_id, stream_print=False)


# ============ 使用示例 ============
if __name__ == "__main__":
    question = "固定资产项目的计算规则是什么"
    print(f"提问: {question}\n")
    print("回答:")

    answer = invoke_app(question)

    print(f"\n\n--- 完整回答 ({len(answer)} 字) ---")
    print(answer)
