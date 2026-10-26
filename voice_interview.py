# ============================================================
# voice_interview.py
#
# AI 輔助人才初篩系統
# 語音面試模組 - 手動開始回答穩定版
#
# 流程：
#
# 顯示題目
# ↓
# TTS 播放題目
# ↓
# 候選人聽完
# ↓
# 按「🎙️ 開始回答」
# ↓
# 正式開始錄音
# ↓
# Qwen ASR 每 6 秒辨識一次
# ↓
# 候選人說「回答完畢」
# ↓
# 結束錄音
# ↓
# 回傳 candidate_app
#
# ============================================================


import io
import queue
import re
import time
import wave

from datetime import datetime
from pathlib import Path

import av
import numpy as np
import streamlit as st

from streamlit_webrtc import (
    WebRtcMode,
    webrtc_streamer,
)

from asr import transcribe_audio_bytes
from tts import text_to_speech_bytes


# ============================================================
# 系統設定
# ============================================================

# 每隔幾秒送一次 ASR
ASR_INTERVAL_SECONDS = 6.0

# ASR WAV 格式
TARGET_SAMPLE_RATE = 16000

# 每一輪最多回答 3 分鐘
MAX_ANSWER_SECONDS = 180


# ============================================================
# 整場面試固定使用同一個 WebRTC
# ============================================================

MIC_COMPONENT_KEY = "interview_microphone"


# ============================================================
# 錄音儲存位置
# ============================================================

RECORDING_ROOT = (
    Path("interviews")
    /
    "面試紀錄"
)


# ============================================================
# Session State Key
# ============================================================

def _state_key(turn_key, name):

    return (
        f"voice_turn__"
        f"{turn_key}__"
        f"{name}"
    )


# ============================================================
# TTS Cache
# ============================================================

@st.cache_data(
    show_spinner=False
)
def _tts_bytes(text):

    return text_to_speech_bytes(
        text
    )


# ============================================================
# Audio Frames → WAV Bytes
# ============================================================

def _audio_frames_to_wav_bytes(
    frames,
):

    if not frames:
        return b""

    resampler = av.AudioResampler(
        format="s16",
        layout="mono",
        rate=TARGET_SAMPLE_RATE,
    )

    pcm_parts = []

    for frame in frames:

        try:

            converted_frames = (
                resampler.resample(
                    frame
                )
            )

        except Exception:
            continue

        if converted_frames is None:
            continue

        if not isinstance(
            converted_frames,
            list,
        ):

            converted_frames = [
                converted_frames
            ]

        for converted in converted_frames:

            try:

                array = (
                    np.asarray(
                        converted.to_ndarray()
                    )
                    .reshape(-1)
                )

                if (
                    array.dtype
                    !=
                    np.int16
                ):

                    array = (
                        array.astype(
                            np.int16
                        )
                    )

                pcm_parts.append(
                    array.tobytes()
                )

            except Exception:
                continue

    if not pcm_parts:
        return b""

    buffer = io.BytesIO()

    with wave.open(
        buffer,
        "wb",
    ) as wav_file:

        wav_file.setnchannels(
            1
        )

        wav_file.setsampwidth(
            2
        )

        wav_file.setframerate(
            TARGET_SAMPLE_RATE
        )

        wav_file.writeframes(
            b"".join(
                pcm_parts
            )
        )

    return buffer.getvalue()


# ============================================================
# 從 ASR 結果取得真正文字
# ============================================================

def _extract_transcription_text(
    result,
):

    if result is None:
        return ""

    # ========================================================
    # dict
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

        return str(
            text
        ).strip()

    # ========================================================
    # OpenAI Transcription Object
    # ========================================================

    if hasattr(
        result,
        "text",
    ):

        try:

            text = getattr(
                result,
                "text",
                "",
            )

            return str(
                text or ""
            ).strip()

        except Exception:
            return ""

    # ========================================================
    # Pydantic Object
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

                return str(
                    text
                ).strip()

        except Exception:
            return ""

    # ========================================================
    # String
    # ========================================================

    if isinstance(
        result,
        str,
    ):

        text = (
            result.strip()
        )

        # 防止 Transcription(...) 被當逐字稿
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

    return ""


# ============================================================
# 判斷是否講「回答完畢」
# ============================================================

def _contains_answer_finished(
    text,
):

    text = str(
        text or ""
    )

    patterns = [

        r"回答\s*完[畢毕]",

        r"回答\s*完了",

        r"回答\s*結束",

        r"回答\s*结束",

        r"回答\s*完成",

    ]

    return any(

        re.search(
            pattern,
            text,
        )

        for pattern
        in patterns

    )


# ============================================================
# 移除「回答完畢」
# ============================================================

def _remove_answer_finished(
    text,
):

    text = str(
        text or ""
    )

    patterns = [

        r"回答\s*完[畢毕]",

        r"回答\s*完了",

        r"回答\s*結束",

        r"回答\s*结束",

        r"回答\s*完成",

    ]

    for pattern in patterns:

        text = re.sub(
            pattern,
            "",
            text,
        )

    text = re.sub(
        r"\s+",
        " ",
        text,
    )

    text = (
        text.strip(
            " ，。！？、；："
        )
    )

    if (
        text
        and
        not text.endswith(
            (
                "。",
                "！",
                "？",
            )
        )
    ):

        text += "。"

    return (
        text.strip()
    )


# ============================================================
# 麥克風 Receiver 是否 Ready
# ============================================================

def microphone_receiver_ready(
    webrtc_ctx,
):

    try:

        return (

            webrtc_ctx
            is not None

            and

            getattr(
                webrtc_ctx,
                "audio_receiver",
                None,
            )
            is not None

        )

    except Exception:
        return False


# ============================================================
# 等待 Receiver
# ============================================================

def _wait_for_receiver(
    webrtc_ctx,
    timeout_seconds=8.0,
):

    start_time = (
        time.monotonic()
    )

    while (

        time.monotonic()
        -
        start_time

        <

        timeout_seconds

    ):

        if microphone_receiver_ready(
            webrtc_ctx
        ):

            return True

        time.sleep(
            0.1
        )

    return False


# ============================================================
# 清掉麥克風 Queue
#
# 避免：
# - TTS 聲音被錄進去
# - 按開始回答之前的聲音被錄進去
# ============================================================

def _drain_audio_receiver(
    audio_receiver,
):

    if audio_receiver is None:
        return

    for _ in range(
        150
    ):

        try:

            audio_receiver.get_frames(
                timeout=0.01
            )

        except queue.Empty:
            break

        except Exception:
            break


# ============================================================
# 安全檔名
# ============================================================

def _safe_filename(
    value,
):

    text = str(
        value
        or
        "unknown"
    ).strip()

    if not text:
        text = "unknown"

    text = re.sub(
        r'[\\/:*?"<>|]',
        "_",
        text,
    )

    text = re.sub(
        r"\s+",
        "_",
        text,
    )

    return text


# ============================================================
# Interview Session ID
# ============================================================

def _get_interview_session_id():

    key = (
        "interview_recording_session_id"
    )

    if (
        key
        not in
        st.session_state
    ):

        st.session_state[
            key
        ] = (

            datetime.now()
            .strftime(
                "%Y%m%d_%H%M%S"
            )

        )

    return (
        st.session_state[
            key
        ]
    )


# ============================================================
# 建立錄音資料夾
# ============================================================

def _get_recording_directory():

    session_id = (
        _get_interview_session_id()
    )

    candidate_name = (
        st.session_state.get(
            "candidate_name",
            "unknown",
        )
    )

    job_code = (
        st.session_state.get(
            "job_code",
            "unknown",
        )
    )

    folder_name = (

        f"{session_id}_"

        f"{_safe_filename(candidate_name)}_"

        f"{_safe_filename(job_code)}"

    )

    folder = (
        RECORDING_ROOT
        /
        folder_name
    )

    folder.mkdir(
        parents=True,
        exist_ok=True,
    )

    return folder


# ============================================================
# 儲存 WAV
# ============================================================

def _save_recording(
    frames,
    turn_key,
):

    if not frames:
        return ""

    wav_bytes = (
        _audio_frames_to_wav_bytes(
            frames
        )
    )

    if not wav_bytes:
        return ""

    folder = (
        _get_recording_directory()
    )

    file_path = (
        folder
        /
        (
            f"{_safe_filename(turn_key)}"
            f".wav"
        )
    )

    try:

        with open(
            file_path,
            "wb",
        ) as file:

            file.write(
                wav_bytes
            )

        return str(
            file_path
        )

    except Exception as e:

        print(
            "[錄音儲存失敗]",
            e,
        )

        return ""


# ============================================================
# 清除單輪 Voice State
#
# 注意：
# candidate_app 不要太早呼叫這個
# 必須確定已經切到下一題 / 追問後再清
# ============================================================

def clear_voice_turn(
    turn_key,
):

    prefix = (
        f"voice_turn__"
        f"{turn_key}__"
    )

    for key in list(
        st.session_state.keys()
    ):

        if (
            str(
                key
            )
            .startswith(
                prefix
            )
        ):

            del (
                st.session_state[
                    key
                ]
            )


# ============================================================
# 清除整場 Voice State
# ============================================================

def reset_all_voice_state():

    for key in list(
        st.session_state.keys()
    ):

        if (
            str(
                key
            )
            .startswith(
                "voice_turn__"
            )
        ):

            del (
                st.session_state[
                    key
                ]
            )

    if (
        "interview_recording_session_id"
        in
        st.session_state
    ):

        del (
            st.session_state[
                "interview_recording_session_id"
            ]
        )


# ============================================================
# 固定 WebRTC 麥克風
# ============================================================

def render_interview_microphone():

    return (
        webrtc_streamer(

            key=(
                MIC_COMPONENT_KEY
            ),

            mode=(
                WebRtcMode.SENDONLY
            ),

            desired_playing_state=True,

            media_stream_constraints={

                "video":
                    False,

                "audio": {

                    "echoCancellation":
                        True,

                    "noiseSuppression":
                        True,

                    "autoGainControl":
                        True,

                },

            },

            audio_receiver_size=4096,

            async_processing=True,

        )
    )


# ============================================================
# 單輪語音回答
#
# ASKING
# ↓
# TTS
# ↓
# 候選人手動按開始回答
# ↓
# LISTENING
# ↓
# Qwen ASR
# ↓
# 回答完畢
# ↓
# FINISHED
# ============================================================

def run_voice_turn(
    *,
    prompt_text,
    turn_key,
    webrtc_ctx,
    prompt_label="AI 面試官",
    asr_interval_seconds=ASR_INTERVAL_SECONDS,
    max_answer_seconds=MAX_ANSWER_SECONDS,
):

    # ========================================================
    # State Keys
    # ========================================================

    phase_key = (
        _state_key(
            turn_key,
            "phase",
        )
    )

    segments_key = (
        _state_key(
            turn_key,
            "segments",
        )
    )

    answer_key = (
        _state_key(
            turn_key,
            "answer",
        )
    )

    audio_path_key = (
        _state_key(
            turn_key,
            "audio_path",
        )
    )

    start_key = (
        _state_key(
            turn_key,
            "started",
        )
    )

    tts_key = (
        _state_key(
            turn_key,
            "tts_bytes",
        )
    )

    # ========================================================
    # 初始化
    # ========================================================

    if (
        phase_key
        not in
        st.session_state
    ):

        st.session_state[
            phase_key
        ] = "ASKING"

    if (
        segments_key
        not in
        st.session_state
    ):

        st.session_state[
            segments_key
        ] = []

    if (
        answer_key
        not in
        st.session_state
    ):

        st.session_state[
            answer_key
        ] = ""

    if (
        audio_path_key
        not in
        st.session_state
    ):

        st.session_state[
            audio_path_key
        ] = ""

    phase = (
        st.session_state[
            phase_key
        ]
    )

    # ========================================================
    # FINISHED
    #
    # 這輪已經完成，就只能回傳結果
    #
    # 非常重要：
    # 不可以重新開始錄音
    # ========================================================

    if phase == "FINISHED":

        return {

            "status":
                "finished",

            "answer":
                st.session_state[
                    answer_key
                ],

            "raw_segments":
                list(
                    st.session_state[
                        segments_key
                    ]
                ),

            "audio_path":
                st.session_state[
                    audio_path_key
                ],

        }

    # ========================================================
    # ASKING
    # ========================================================

    if phase == "ASKING":

        # ====================================================
        # 等麥克風
        # ====================================================

        if not microphone_receiver_ready(
            webrtc_ctx
        ):

            st.info(
                "🎙️ 正在準備麥克風..."
            )

            return {

                "status":
                    "waiting_mic",

                "answer":
                    "",

                "raw_segments":
                    [],

                "audio_path":
                    "",

            }

        # ====================================================
        # AI 題目播報
        # ====================================================

        st.markdown(
            f"### 🔊 {prompt_label}正在提問"
        )

        speak_text = (
            str(
                prompt_text
            )
            .strip()
        )

        # ====================================================
        # TTS
        # ====================================================

        try:

            if (
                tts_key
                not in
                st.session_state
            ):

                st.session_state[
                    tts_key
                ] = (
                    _tts_bytes(
                        speak_text
                    )
                )

            audio_bytes = (
                st.session_state[
                    tts_key
                ]
            )

            # ------------------------------------------------
            # 電腦可能自動播放
            # iPhone / Safari 若擋 autoplay
            # 使用者可以手動按播放器
            # ------------------------------------------------

            try:

                st.audio(
                    audio_bytes,
                    format="audio/mp3",
                    autoplay=True,
                )

            except TypeError:

                st.audio(
                    audio_bytes,
                    format="audio/mp3",
                )

        except Exception as e:

            print(
                "[TTS Error]",
                e,
            )

            st.warning(
                "⚠️ 題目語音暫時無法播放，"
                "請直接閱讀畫面上的題目。"
            )

        # ====================================================
        # 提示
        # ====================================================

        st.caption(
            "如果題目沒有自動播放，"
            "請按播放器的 ▶️ 播放。"
        )

        st.info(
            "請先聽完整題目，"
            "準備好後再按下「🎙️ 開始回答」。"
        )

        # ====================================================
        # 手動開始回答
        # ====================================================

        button_key = (
            f"start_answer__"
            f"{turn_key}"
        )

        if st.button(
            "🎙️ 開始回答",
            key=button_key,
            type="primary",
            use_container_width=True,
        ):

            # ------------------------------------------------
            # 再確認麥克風
            # ------------------------------------------------

            if not microphone_receiver_ready(
                webrtc_ctx
            ):

                st.warning(
                    "🎙️ 尚未偵測到麥克風，"
                    "請確認瀏覽器已允許麥克風權限。"
                )

                return {

                    "status":
                        "waiting_mic",

                    "answer":
                        "",

                    "raw_segments":
                        [],

                    "audio_path":
                        "",

                }

            receiver = (
                getattr(
                    webrtc_ctx,
                    "audio_receiver",
                    None,
                )
            )

            # ------------------------------------------------
            # 清掉開始回答前的聲音
            # ------------------------------------------------

            _drain_audio_receiver(
                receiver
            )

            # ------------------------------------------------
            # 重設回答開始時間
            # ------------------------------------------------

            if (
                start_key
                in
                st.session_state
            ):

                del (
                    st.session_state[
                        start_key
                    ]
                )

            # ------------------------------------------------
            # 清空該輪文字
            # ------------------------------------------------

            st.session_state[
                segments_key
            ] = []

            st.session_state[
                answer_key
            ] = ""

            # ------------------------------------------------
            # 正式開始
            # ------------------------------------------------

            st.session_state[
                phase_key
            ] = "LISTENING"

            st.rerun()

        return {

            "status":
                "asking",

            "answer":
                "",

            "raw_segments":
                list(
                    st.session_state[
                        segments_key
                    ]
                ),

            "audio_path":
                "",

        }

    # ========================================================
    # LISTENING
    # ========================================================

    if phase == "LISTENING":

        # ====================================================
        # 等待 Receiver
        # ====================================================

        if not (
            _wait_for_receiver(
                webrtc_ctx,
                timeout_seconds=8,
            )
        ):

            st.warning(
                "🎙️ 尚未偵測到麥克風，"
                "請確認瀏覽器已允許麥克風權限。"
            )

            return {

                "status":
                    "waiting_mic",

                "answer":
                    "",

                "raw_segments":
                    list(
                        st.session_state[
                            segments_key
                        ]
                    ),

                "audio_path":
                    "",

            }

        receiver = (
            getattr(
                webrtc_ctx,
                "audio_receiver",
                None,
            )
        )

        if receiver is None:

            return {

                "status":
                    "waiting_mic",

                "answer":
                    "",

                "raw_segments":
                    list(
                        st.session_state[
                            segments_key
                        ]
                    ),

                "audio_path":
                    "",

            }

        # ====================================================
        # 回答開始時間
        # ====================================================

        if (
            start_key
            not in
            st.session_state
        ):

            st.session_state[
                start_key
            ] = (
                time.monotonic()
            )

        # ====================================================
        # UI
        # ====================================================

        st.success(
            "✅ 已開始錄音"
        )

        st.markdown(
            "## 🔴 正在聆聽"
        )

        st.caption(
            "回答完成時，請清楚說："
            "**「回答完畢」**"
        )

        status_placeholder = (
            st.empty()
        )

        status_placeholder.info(
            "🎙️ 正在接收你的回答..."
        )

        # ====================================================
        # 錄音 Buffer
        # ====================================================

        chunk_frames = []

        all_frames = []

        last_asr_time = (
            time.monotonic()
        )

        # ====================================================
        # 收音 Loop
        # ====================================================

        while True:

            # =================================================
            # 回答時間上限
            # =================================================

            elapsed = (

                time.monotonic()

                -

                st.session_state[
                    start_key
                ]

            )

            if (
                elapsed
                >
                max_answer_seconds
            ):

                full_text = (
                    " ".join(
                        st.session_state[
                            segments_key
                        ]
                    )
                )

                final_answer = (
                    _remove_answer_finished(
                        full_text
                    )
                )

                audio_path = (
                    _save_recording(
                        all_frames,
                        turn_key,
                    )
                )

                st.session_state[
                    answer_key
                ] = final_answer

                st.session_state[
                    audio_path_key
                ] = audio_path

                st.session_state[
                    phase_key
                ] = "FINISHED"

                return {

                    "status":
                        "finished",

                    "answer":
                        final_answer,

                    "raw_segments":
                        list(
                            st.session_state[
                                segments_key
                            ]
                        ),

                    "audio_path":
                        audio_path,

                }

            # =================================================
            # Receiver
            # =================================================

            receiver = (
                getattr(
                    webrtc_ctx,
                    "audio_receiver",
                    None,
                )
            )

            if receiver is None:

                status_placeholder.warning(
                    "🎙️ 麥克風重新連線中..."
                )

                time.sleep(
                    0.2
                )

                continue

            # =================================================
            # 接收音訊 Frame
            # =================================================

            try:

                frames = (
                    receiver.get_frames(
                        timeout=1
                    )
                )

            except queue.Empty:

                continue

            except Exception as e:

                print(
                    "[Audio Receiver Error]",
                    e,
                )

                time.sleep(
                    0.2
                )

                continue

            if not frames:
                continue

            # =================================================
            # 完整 WAV
            # =================================================

            all_frames.extend(
                frames
            )

            # =================================================
            # ASR Buffer
            # =================================================

            chunk_frames.extend(
                frames
            )

            # =================================================
            # 還不到 ASR 時間
            # =================================================

            if (

                time.monotonic()

                -

                last_asr_time

                <

                asr_interval_seconds

            ):

                continue

            # =================================================
            # 送 ASR
            # =================================================

            frames_for_asr = (
                chunk_frames.copy()
            )

            chunk_frames.clear()

            last_asr_time = (
                time.monotonic()
            )

            try:

                wav_bytes = (
                    _audio_frames_to_wav_bytes(
                        frames_for_asr
                    )
                )

                # ------------------------------------------------
                # WAV 建立失敗，不丟音訊
                # ------------------------------------------------

                if not wav_bytes:

                    chunk_frames = (
                        frames_for_asr
                        +
                        chunk_frames
                    )

                    continue

                status_placeholder.info(
                    "🧠 正在辨識回答..."
                )

                # =================================================
                # Qwen ASR
                # =================================================

                result = (
                    transcribe_audio_bytes(
                        wav_bytes
                    )
                )

                text = (
                    _extract_transcription_text(
                        result
                    )
                )

                # =================================================
                # Debug
                # =================================================

                print(
                    "\n===== Voice Interview ASR ====="
                )

                print(
                    "turn_key =",
                    turn_key,
                )

                print(
                    "text =",
                    repr(text),
                )

                print(
                    "================================\n"
                )

                # =================================================
                # 沒辨識出文字
                #
                # 音訊放回 Buffer
                # =================================================

                if not text:

                    chunk_frames = (
                        frames_for_asr
                        +
                        chunk_frames
                    )

                    status_placeholder.info(
                        "🎙️ 正在接收你的回答..."
                    )

                    continue

                # =================================================
                # 成功辨識
                # =================================================

                segments = (
                    st.session_state[
                        segments_key
                    ]
                )

                # ------------------------------------------------
                # 避免完全相同 Segment 重複加入
                # ------------------------------------------------

                if (

                    not segments

                    or

                    segments[-1]
                    !=
                    text

                ):

                    segments.append(
                        text
                    )

                full_text = (

                    " ".join(
                        segments
                    )

                    .strip()

                )

                # =================================================
                # Debug
                # =================================================

                print(
                    "目前完整回答：",
                    full_text,
                )

                # =================================================
                # 回答完畢
                # =================================================

                if (
                    _contains_answer_finished(
                        full_text
                    )
                ):

                    final_answer = (
                        _remove_answer_finished(
                            full_text
                        )
                    )

                    audio_path = (
                        _save_recording(
                            all_frames,
                            turn_key,
                        )
                    )

                    st.session_state[
                        answer_key
                    ] = final_answer

                    st.session_state[
                        audio_path_key
                    ] = audio_path

                    # ------------------------------------------------
                    # 鎖定完成狀態
                    # ------------------------------------------------

                    st.session_state[
                        phase_key
                    ] = "FINISHED"

                    print(
                        "✅ 偵測到回答完畢"
                    )

                    print(
                        "最終回答：",
                        final_answer,
                    )

                    print(
                        "錄音檔：",
                        audio_path,
                    )

                    status_placeholder.success(
                        "✅ 回答完成，"
                        "系統正在分析回答。"
                    )

                    return {

                        "status":
                            "finished",

                        "answer":
                            final_answer,

                        "raw_segments":
                            list(
                                segments
                            ),

                        "audio_path":
                            audio_path,

                    }

                # =================================================
                # 還沒回答完畢
                # =================================================

                status_placeholder.info(
                    "🎙️ 正在接收你的回答..."
                )

            # =================================================
            # ASR Error
            # =================================================

            except Exception as e:

                print(
                    "\n===== ASR Error ====="
                )

                print(
                    type(e).__name__,
                    e,
                )

                print(
                    "=====================\n"
                )

                # ------------------------------------------------
                # API 暫時失敗時
                # 不丟掉這段音訊
                # ------------------------------------------------

                chunk_frames = (
                    frames_for_asr
                    +
                    chunk_frames
                )

                status_placeholder.warning(
                    "⚠️ 語音辨識暫時失敗，"
                    "系統仍會繼續收音。"
                )

                continue

    # ========================================================
    # Fallback
    # ========================================================

    return {

        "status":
            "listening",

        "answer":
            "",

        "raw_segments":
            list(
                st.session_state[
                    segments_key
                ]
            ),

        "audio_path":
            st.session_state.get(
                audio_path_key,
                "",
            ),

    }