from api_test import evaluate_interview


records = [
    {
        "question": "遇到異常時你會如何處理？",
        "main_answer": (
            "我會先確認數據，再比較正常批次與異常批次，"
            "逐步排除可能原因。"
        ),
        "category": "Hard Skills",
        "skill": "異常排查",
        "expected_keywords": (
            "數據分析,根因分析,驗證"
        ),
        "red_flags": (
            "憑感覺判斷,隱匿異常"
        ),
        "followups": [
            {
                "question":
                    "如果數據無法直接指出原因怎麼辦？",

                "answer":
                    (
                        "我會再檢查前後製程條件，"
                        "並和相關部門確認是否有參數變動。"
                    )
            }
        ]
    }
]


result = evaluate_interview(
    records=records,
    job_name="製程整合工程師",
    stage_name="主管面試"
)


print(result)