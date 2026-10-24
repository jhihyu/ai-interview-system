# ============================================================

# asr.py

#

# AI 面試系統 ASR 模組

#

# 功能：

# 1. 呼叫校內 OpenAI-compatible Qwen ASR

# 2. 正確解析 Transcription 物件

# 3. 避免把 Transcription(...) 當成逐字稿

# 4. 簡體 → 台灣繁體

# 5. 清理空白與重複標點

# 6. 支援音訊檔案與 bytes

# ============================================================


import os

import re

import tempfile


import httpx


from openai import OpenAI

from opencc import OpenCC

from config import get_config


# ============================================================
# API / 模型設定
#
# 本機：.env
# Streamlit Cloud：st.secrets
# 統一由 config.py 的 get_config() 讀取
# ============================================================


SCHOOL_API_BASE = get_config(
    "SCHOOL_API_BASE"
)


SCHOOL_API_KEY = get_config(
    "SCHOOL_API_KEY"
)


ASR_MODEL = get_config(
    "ASR_MODEL",
    "openai/Qwen3-ASR-0.6B",
)


# ============================================================

# 環境變數檢查

# ============================================================


if not SCHOOL_API_BASE:

    raise RuntimeError(
        "❌ 找不到 SCHOOL_API_BASE，請確認 .env"
    )


if not SCHOOL_API_KEY:

    raise RuntimeError(
        "❌ 找不到 SCHOOL_API_KEY，請確認 .env"
    )


if not ASR_MODEL:

    raise RuntimeError(
        "❌ 找不到 ASR_MODEL，請確認 .env"
    )


# ============================================================

# OpenAI-compatible Client

# ============================================================


client = OpenAI(

    base_url=SCHOOL_API_BASE,

    api_key=SCHOOL_API_KEY,

    http_client=httpx.Client(
        verify=False,
        timeout=120.0,
    ),
)


# ============================================================

# OpenCC

# 簡體 → 台灣繁體

# ============================================================


cc = OpenCC(
    "s2twp"
)


# ============================================================

# 安全轉字串

# ============================================================


def _safe_text(
    value,
):

    if value is None:
        return ""

    try:

        return str(
            value
        ).strip()

    except Exception:

        return ""


# ============================================================

# 取得 ASR 真正文字

#

# ★ 最重要的修正

#

# 絕對不直接：

#

# str(result)

#

# 當成逐字稿

# ============================================================


def _extract_text(
    result,
):

    if result is None:

        return ""

    # ========================================================
    # 1. OpenAI SDK / Transcription Object
    #
    # result.text
    # ========================================================

    if hasattr(
        result,
        "text",
    ):

        try:

            text = getattr(
                result,
                "text",
                None,
            )

            # ------------------------------------------------
            # 注意：
            #
            # 就算 text == ""
            # 也代表這個物件「有 text 欄位」
            #
            # 不可以繼續掉到 str(result)
            # ------------------------------------------------

            return _safe_text(
                text
            )

        except Exception:

            return ""

    # ========================================================
    # 2. dict
    # ========================================================

    if isinstance(
        result,
        dict,
    ):

        text = (

            result.get(
                "normalized_text",
                ""
            )

            or

            result.get(
                "raw_text",
                ""
            )

            or

            result.get(
                "text",
                ""
            )

            or

            ""
        )

        return _safe_text(
            text
        )

    # ========================================================
    # 3. Pydantic v2
    # ========================================================

    if hasattr(
        result,
        "model_dump",
    ):

        try:

            data = (
                result.model_dump()
            )

            if isinstance(
                data,
                dict,
            ):

                text = (

                    data.get(
                        "normalized_text",
                        ""
                    )

                    or

                    data.get(
                        "raw_text",
                        ""
                    )

                    or

                    data.get(
                        "text",
                        ""
                    )

                    or

                    ""
                )

                return _safe_text(
                    text
                )

        except Exception:

            return ""

    # ========================================================
    # 4. String
    #
    # 只有真的本來就是字串
    # 才允許直接使用
    # ========================================================

    if isinstance(
        result,
        str,
    ):

        text = (
            result.strip()
        )

        # ----------------------------------------------------
        # 防止有人傳進來：
        #
        # Transcription(text='...', ...)
        # ----------------------------------------------------

        if text.startswith(
            "Transcription("
        ):

            match = re.search(
                r"""text\s*=\s*['"](.+?)['"]\s*(?:,|\))""",
                text,
                flags=re.DOTALL,
            )

            if match:

                return (
                    match.group(1)
                    .strip()
                )

            return ""

        return text

    # ========================================================
    # 5. 未知格式
    #
    # 不再使用 str(result)
    #
    # 避免把物件 repr 當成逐字稿
    # ========================================================

    print(
        "[ASR Warning] 無法辨識的回傳型別：",
        type(
            result
        ),
    )

    return ""


# ============================================================

# ASR 文字正規化

# ============================================================


def normalize_asr_text(
    text,
):

    if not text:

        return ""

    text = _safe_text(
        text
    )

    if not text:

        return ""

    # ========================================================
    # Debug
    # ========================================================

    print(
        "\n===== OpenCC 轉換前 ====="
    )

    print(
        text
    )

    # ========================================================
    # 簡體 → 台灣繁體
    # ========================================================

    try:

        text = cc.convert(
            text
        )

    except Exception as e:

        print(
            "[OpenCC Error]",
            e,
        )

    # ========================================================
    # Debug
    # ========================================================

    print(
        "\n===== OpenCC 轉換後 ====="
    )

    print(
        text
    )

    # ========================================================
    # 空白整理
    # ========================================================

    text = re.sub(
        r"\s+",
        " ",
        text,
    )

    # ========================================================
    # 標點前空白
    # ========================================================

    text = re.sub(
        r"\s+([，。！？、；：])",
        r"\1",
        text,
    )

    # ========================================================
    # 重複標點
    # ========================================================

    text = re.sub(
        r"。{2,}",
        "。",
        text,
    )

    text = re.sub(
        r"，{2,}",
        "，",
        text,
    )

    text = re.sub(
        r"？{2,}",
        "？",
        text,
    )

    text = re.sub(
        r"！{2,}",
        "！",
        text,
    )

    # ========================================================
    # 「。 。」
    # ========================================================

    text = re.sub(
        r"。\s*。",
        "。",
        text,
    )

    return (
        text.strip()
    )


# ============================================================

# 音訊檔案 → ASR

# ============================================================


def transcribe_audio(
    audio_path,
):

    if not audio_path:

        raise ValueError(
            "❌ 沒有提供音訊檔案路徑。"
        )

    if not os.path.exists(
        audio_path
    ):

        raise FileNotFoundError(
            f"❌ 找不到音訊檔案：{audio_path}"
        )

    print(
        "\n===== ASR 開始 ====="
    )

    print(
        "ASR 模型：",
        ASR_MODEL,
    )

    print(
        "音訊檔案：",
        audio_path,
    )

    # ========================================================
    # Qwen ASR
    # ========================================================

    with open(
        audio_path,
        "rb",
    ) as audio_file:

        result = (

            client
            .audio
            .transcriptions
            .create(

                model=ASR_MODEL,

                file=audio_file,

                response_format="json",
            )
        )

    # ========================================================
    # Debug：
    # 先看真正回傳型別
    # ========================================================

    print(
        "\n===== Qwen ASR 回傳型別 ====="
    )

    print(
        type(
            result
        )
    )

    # ========================================================
    # 只抓真正文字
    # ========================================================

    raw_text = (
        _extract_text(
            result
        )
    )

    print(
        "\n===== Qwen ASR 原始文字 ====="
    )

    print(
        raw_text
    )

    # ========================================================
    # 如果沒有文字
    # ========================================================

    if not raw_text:

        print(
            "⚠️ 本次 ASR 沒有辨識到文字。"
        )

        return {

            "raw_text":
                "",

            "normalized_text":
                "",
        }

    # ========================================================
    # 繁體正規化
    # ========================================================

    normalized_text = (
        normalize_asr_text(
            raw_text
        )
    )

    print(
        "\n===== 最終整理結果 ====="
    )

    print(
        normalized_text
    )

    return {

        "raw_text":
            raw_text,

        "normalized_text":
            normalized_text,
    }


# ============================================================

# Bytes → ASR
#
# voice_interview.py 使用

# ============================================================


def transcribe_audio_bytes(
    audio_bytes,
):

    if not audio_bytes:

        raise ValueError(
            "❌ 沒有收到錄音資料。"
        )

    temp_path = None

    try:

        # ====================================================
        # 暫存 WAV
        # ====================================================

        with tempfile.NamedTemporaryFile(

            suffix=".wav",

            delete=False,

        ) as temp_file:

            temp_file.write(
                audio_bytes
            )

            temp_path = (
                temp_file.name
            )

        # ====================================================
        # ASR
        # ====================================================

        result = (
            transcribe_audio(
                temp_path
            )
        )

        return result

    finally:

        # ====================================================
        # 刪除暫存檔
        # ====================================================

        if (

            temp_path

            and

            os.path.exists(
                temp_path
            )

        ):

            try:

                os.remove(
                    temp_path
                )

            except Exception:

                pass


# ============================================================

# 測試 OpenCC

# ============================================================


def test_normalization():

    test_text = (
        "从毕业到现在，我会持续准备面试和专业技术内容。"
    )

    print(
        "\n===== OpenCC 單獨測試 ====="
    )

    print(
        "原始："
    )

    print(
        test_text
    )

    converted = (
        normalize_asr_text(
            test_text
        )
    )

    print(
        "\n轉換："
    )

    print(
        converted
    )


# ============================================================

# 單獨執行測試

# ============================================================


if __name__ == "__main__":

    test_normalization()