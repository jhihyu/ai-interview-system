import asyncio
import edge_tts


# ==================================================
# TTS 基本設定
# ==================================================

# 台灣中文女聲
DEFAULT_VOICE = "zh-TW-HsiaoChenNeural"

# 速度：
# +0%  = 正常
# -10% = 稍慢
# +10% = 稍快
DEFAULT_RATE = "-5%"

DEFAULT_VOLUME = "+0%"
DEFAULT_PITCH = "+0Hz"


# ==================================================
# 非同步產生 MP3 bytes
# ==================================================

async def _generate_speech_bytes(
    text: str,
    voice: str,
    rate: str,
    volume: str,
    pitch: str,
) -> bytes:

    communicate = edge_tts.Communicate(
        text=text,
        voice=voice,
        rate=rate,
        volume=volume,
        pitch=pitch,
    )

    audio_data = bytearray()

    async for chunk in communicate.stream():

        if chunk["type"] == "audio":

            audio_data.extend(
                chunk["data"]
            )

    return bytes(audio_data)


# ==================================================
# 給 Streamlit 使用
# ==================================================

def text_to_speech_bytes(
    text: str,
    voice: str = DEFAULT_VOICE,
    rate: str = DEFAULT_RATE,
    volume: str = DEFAULT_VOLUME,
    pitch: str = DEFAULT_PITCH,
) -> bytes:
    """
    將文字轉成 MP3 bytes。

    適合直接給：

        st.audio(audio_bytes)

    不需要產生實體 mp3 檔。
    """

    if text is None:
        raise ValueError(
            "TTS 文字不能是 None"
        )

    text = str(text).strip()

    if not text:
        raise ValueError(
            "TTS 文字不能是空白"
        )

    return asyncio.run(
        _generate_speech_bytes(
            text=text,
            voice=voice,
            rate=rate,
            volume=volume,
            pitch=pitch,
        )
    )


# ==================================================
# 仍然保留：輸出成 MP3 檔
# ==================================================

async def _save_speech(
    text: str,
    output_path: str,
    voice: str,
    rate: str,
    volume: str,
    pitch: str,
):

    communicate = edge_tts.Communicate(
        text=text,
        voice=voice,
        rate=rate,
        volume=volume,
        pitch=pitch,
    )

    await communicate.save(
        output_path
    )


def text_to_speech(
    text: str,
    output_path: str = "question.mp3",
    voice: str = DEFAULT_VOICE,
    rate: str = DEFAULT_RATE,
    volume: str = DEFAULT_VOLUME,
    pitch: str = DEFAULT_PITCH,
):
    """
    將文字轉成 MP3 檔案。
    """

    if text is None:
        raise ValueError(
            "TTS 文字不能是 None"
        )

    text = str(text).strip()

    if not text:
        raise ValueError(
            "TTS 文字不能是空白"
        )

    asyncio.run(
        _save_speech(
            text=text,
            output_path=output_path,
            voice=voice,
            rate=rate,
            volume=volume,
            pitch=pitch,
        )
    )

    return output_path


# ==================================================
# 單獨測試
# ==================================================

if __name__ == "__main__":

    test_text = (
        "您好，歡迎參加本次模擬面試。"
        "請先簡單介紹一下自己，"
        "並說明您為什麼想應徵這個職位。"
    )

    output = text_to_speech(
        text=test_text,
        output_path="test_question.mp3",
    )

    print(
        "✅ TTS 語音產生成功：",
        output,
    )