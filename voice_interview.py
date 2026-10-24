# ============================================================
# voice_interview.py
#
# AI 輔助人才初篩系統
# 語音面試模組
#
# 功能：
# 1. 固定 WebRTC 麥克風
# 2. AI TTS 自動播題
# 3. 即時收音
# 4. Qwen ASR 語音辨識
# 5. ASR 空白時保留音訊，不丟失回答
# 6. 偵測「回答完畢」
# 7. 儲存主問題與追問 WAV
# 8. 候選人畫面不顯示逐字稿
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

from mutagen.mp3 import MP3

from streamlit_webrtc import (
    WebRtcMode,
    webrtc_streamer,
)


from asr import (
    transcribe_audio_bytes,
)

from tts import (
    text_to_speech_bytes,
)


# ============================================================
# 系統設定
# ============================================================

# ------------------------------------------------------------
# 每隔幾秒做一次 ASR
#
# 原本 4 秒太短，
# 現在改成 6 秒。
# ------------------------------------------------------------

ASR_INTERVAL_SECONDS = 6.0


# ------------------------------------------------------------
# ASR 音訊格式
# ------------------------------------------------------------

TARGET_SAMPLE_RATE = 16000


# ------------------------------------------------------------
# 每一輪最多回答秒數
# ------------------------------------------------------------

MAX_ANSWER_SECONDS = 180


# ============================================================
# 固定 WebRTC Key
#
# 整場面試只建立一個麥克風元件。
# ============================================================

MIC_COMPONENT_KEY = (
    "interview_microphone"
)


# ============================================================
# 錄音根目錄
# ============================================================

RECORDING_ROOT = (
    Path("interviews")
    /
    "面試紀錄"
)


# ============================================================
# Session State Key
# ============================================================

def _state_key(
    turn_key,
    name,
):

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
def _tts_bytes(
    text,
):

    return (
        text_to_speech_bytes(
            text
        )
    )


# ============================================================
# MP3 播放秒數
# ============================================================

def _mp3_duration_seconds(
    audio_bytes,
    text="",
):

    try:

        audio = MP3(
            io.BytesIO(
                audio_bytes
            )
        )

        return float(
            audio.info.length
        )

    except Exception:

        # ----------------------------------------------------
        # 如果無法取得 MP3 duration
        # 依中文字數粗估播放秒數
        # ----------------------------------------------------

        return max(
            2.0,
            len(
                str(
                    text
                )
            )
            /
            4.2,
        )


# ============================================================
# Audio Frames → WAV Bytes
# ============================================================

def _audio_frames_to_wav_bytes(
    frames,
):

    if not frames:

        return b""

    # --------------------------------------------------------
    # 統一：
    #
    # mono
    # int16
    # 16000 Hz
    # --------------------------------------------------------

    resampler = (
        av.AudioResampler(
            format="s16",
            layout="mono",
            rate=TARGET_SAMPLE_RATE,
        )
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

        for converted in (
            converted_frames
        ):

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

    buffer = (
        io.BytesIO()
    )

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

    return (
        buffer.getvalue()
    )


# ============================================================
# 取得 ASR 結果文字
#
# asr.py 現在正常應該回：
#
# {
#   "raw_text": "...",
#   "normalized_text": "..."
# }
#
# 這裡再做一層保護。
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
    # OpenAI Transcription object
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
    # Pydantic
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

        # ----------------------------------------------------
        # 防止 Transcription(...) 再進來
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

    return ""


# ============================================================
# 是否包含「回答完畢」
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
    ]

    for pattern in patterns:

        text = re.sub(
            pattern,
            "",
            text,
        )

    # --------------------------------------------------------
    # 多餘空白
    # --------------------------------------------------------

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

    # --------------------------------------------------------
    # 最後補句號
    # --------------------------------------------------------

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
# 麥克風 Receiver Ready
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
# 等 Receiver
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

        if (
            microphone_receiver_ready(
                webrtc_ctx
            )
        ):

            return True

        time.sleep(
            0.1
        )

    return False


# ============================================================
# 清空麥克風 Queue
# ============================================================

def _drain_audio_receiver(
    audio_receiver,
):

    if audio_receiver is None:

        return

    for _ in range(
        100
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
# TTS 播放期間清掉麥克風 Queue
#
# 避免 AI 自己的播題聲音
# 被錄進候選人回答。
# ============================================================

def _wait_tts_and_drain(
    webrtc_ctx,
    duration,
):

    end_time = (
        time.monotonic()
        +
        duration
    )

    while (
        time.monotonic()
        <
        end_time
    ):

        try:

            receiver = getattr(
                webrtc_ctx,
                "audio_receiver",
                None,
            )

            if receiver is not None:

                try:

                    receiver.get_frames(
                        timeout=0.02
                    )

                except queue.Empty:

                    pass

                except Exception:

                    pass

        except Exception:

            pass

        time.sleep(
            0.03
        )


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
# 錄音資料夾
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

    # --------------------------------------------------------
    # 新面試重新產生 Session ID
    # --------------------------------------------------------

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
# 單輪語音
#
# 流程：
#
# ASKING
# ↓
# TTS
# ↓
# LISTENING
# ↓
# ASR
# ↓
# 回答完畢
# ↓
# WAV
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
    # Session Keys
    # ========================================================

    phase_key = (
        _state_key(
            turn_key,
            "phase",
        )
    )

    played_key = (
        _state_key(
            turn_key,
            "played",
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

    # ========================================================
    # Init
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
        played_key
        not in
        st.session_state
    ):

        st.session_state[
            played_key
        ] = False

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

        # ----------------------------------------------------
        # Mic 未 Ready
        # ----------------------------------------------------

        if not (
            microphone_receiver_ready(
                webrtc_ctx
            )
        ):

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

        st.markdown(
            f"### 🔊 {prompt_label}正在提問"
        )

        speak_text = (

            f"{str(prompt_text).strip()}。"

            f"請開始回答。"
        )

        # ====================================================
        # TTS
        # ====================================================

        try:

            if not (
                st.session_state[
                    played_key
                ]
            ):

                audio_bytes = (
                    _tts_bytes(
                        speak_text
                    )
                )

                duration = (
                    _mp3_duration_seconds(
                        audio_bytes,
                        speak_text,
                    )
                )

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

                st.session_state[
                    played_key
                ] = True

                # ------------------------------------------------
                # 播題時清除麥克風聲音
                # ------------------------------------------------

                _wait_tts_and_drain(
                    webrtc_ctx,
                    duration + 0.6,
                )

            # ----------------------------------------------------
            # 播完進入 LISTENING
            # ----------------------------------------------------

            st.session_state[
                phase_key
            ] = "LISTENING"

            st.rerun()

        except Exception as e:

            print(
                "[TTS Error]",
                e,
            )

            st.session_state[
                phase_key
            ] = "LISTENING"

            st.rerun()

    # ========================================================
    # LISTENING
    # ========================================================

    if phase == "LISTENING":

        # ====================================================
        # 等 Receiver
        # ====================================================

        if not (
            _wait_for_receiver(
                webrtc_ctx,
                timeout_seconds=8,
            )
        ):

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
        # 清掉 TTS 尾音
        # ====================================================

        _drain_audio_receiver(
            receiver
        )

        # ====================================================
        # 開始計時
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
        # Candidate UI
        # ====================================================

        st.success(
            "🎙️ 請開始回答"
        )

        st.markdown(
            "## 🔴 正在聆聽"
        )

        st.caption(
            "回答完成時請清楚說："
            "**回答完畢**"
        )

        status_placeholder = (
            st.empty()
        )

        # ====================================================
        # Audio Buffers
        # ====================================================

        # ----------------------------------------------------
        # 尚未成功辨識的音訊
        # ----------------------------------------------------

        chunk_frames = []

        # ----------------------------------------------------
        # 完整錄音
        # ----------------------------------------------------

        all_frames = []

        # ----------------------------------------------------
        # 最後一次 ASR 時間
        # ----------------------------------------------------

        last_asr_time = (
            time.monotonic()
        )

        # ====================================================
        # 收音 Loop
        # ====================================================

        while True:

            # =================================================
            # Timeout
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
                        "timeout",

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
                    "🎙️ 麥克風暫時重新連線中..."
                )

                time.sleep(
                    0.2
                )

                continue

            # =================================================
            # 取得 Audio Frames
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
            # 完整錄音
            # =================================================

            all_frames.extend(
                frames
            )

            # =================================================
            # ASR 待辨識音訊
            # =================================================

            chunk_frames.extend(
                frames
            )

            # =================================================
            # 還不到 6 秒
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
            # 準備送 ASR
            # =================================================

            frames_for_asr = (
                chunk_frames.copy()
            )

            # ------------------------------------------------
            # 先清空
            #
            # 如果辨識失敗，
            # 稍後會再把它放回去
            # ------------------------------------------------

            chunk_frames.clear()

            last_asr_time = (
                time.monotonic()
            )

            # =================================================
            # ASR
            # =================================================

            try:

                wav_bytes = (
                    _audio_frames_to_wav_bytes(
                        frames_for_asr
                    )
                )

                # =================================================
                # WAV 建立失敗
                #
                # 音訊不能丟
                # =================================================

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

                # =================================================
                # 取得真正文字
                # =================================================

                text = (
                    _extract_transcription_text(
                        result
                    )
                )

                # =================================================
                # ★ 關鍵
                #
                # 沒辨識到文字：
                #
                # 不丟掉這段音訊
                # 下一次和新音訊一起辨識
                # =================================================

                if not text:

                    chunk_frames = (
                        frames_for_asr
                        +
                        chunk_frames
                    )

                    status_placeholder.success(
                        "🎙️ 繼續聆聽中..."
                    )

                    continue

                # =================================================
                # 有成功辨識
                # =================================================

                segments = (
                    st.session_state[
                        segments_key
                    ]
                )

                # ------------------------------------------------
                # 避免完全相同片段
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

                # =================================================
                # 完整文字
                # =================================================

                full_text = (
                    " ".join(
                        segments
                    )
                    .strip()
                )

                # =================================================
                # 是否回答完畢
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

                    st.session_state[
                        phase_key
                    ] = "FINISHED"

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
                # 還沒說回答完畢
                # =================================================

                status_placeholder.success(
                    "🎙️ 繼續聆聽中..."
                )

            # =================================================
            # ASR 發生 Exception
            # =================================================

            except Exception as e:

                print(
                    "[ASR Error]",
                    e,
                )

                # ------------------------------------------------
                # ★ 同樣不能丟音訊
                # ------------------------------------------------

                chunk_frames = (
                    frames_for_asr
                    +
                    chunk_frames
                )

                status_placeholder.warning(
                    "語音辨識暫時失敗，"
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