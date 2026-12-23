import base64
import io
import os
from datetime import datetime
from zoneinfo import ZoneInfo

import requests
import streamlit as st
from PIL import Image

CANVA_URL = "https://quokka-20mchs.my.canva.site/scrub-typhus"  # อัปเดตเป็นลิงก์หน้า Canva เดิมภายหลัง
DEFAULT_ROBOFLOW_ENDPOINT = (
    "https://serverless.roboflow.com/030116s-workspace/workflows/"
    "eschar-5-resnet18-t1-veschar-5-resnet18-t1-logic"
)

st.set_page_config(
    page_title="AI คัดกรอง Eschar (ResNet18)",
    page_icon="🩺",
    layout="wide",
)

st.markdown(
    """
    <style>
        #MainMenu, footer, header {visibility: hidden;}
        .stApp {background-color: #FFFFFF; color: #1F2924;}
        .stepper {
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 10px;
            margin-bottom: 18px;
        }
        .step-box {
            padding: 10px 12px;
            border-radius: 10px;
            background: #EDF5EF;
            color: #145A32;
            font-weight: 600;
            text-align: center;
            font-size: 0.9rem;
        }
        .step-active {
            background: #145A32;
            color: #FFFFFF;
        }
        .card {
            border: 1px solid #D5E5DA;
            background: #F7FBF8;
            border-radius: 14px;
            padding: 18px 20px;
            margin-bottom: 14px;
        }
        .alert-high {
            border: 1.5px solid #B42318;
            background: #FEF3F2;
            border-radius: 14px;
            padding: 18px 20px;
            color: #7A271A;
            margin-bottom: 14px;
        }
        .alert-low {
            border: 1.5px solid #145A32;
            background: #ECFDF3;
            border-radius: 14px;
            padding: 18px 20px;
            color: #064E3B;
            margin-bottom: 14px;
        }
        .doctor-box {
            border: 1.5px dashed #145A32;
            background: #FFFFFF;
            border-radius: 12px;
            padding: 16px;
            font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
            white-space: pre-wrap;
            font-size: 0.9rem;
        }
        .back-link {
            display: inline-block;
            padding: 8px 14px;
            border-radius: 999px;
            border: 1px solid #145A32;
            color: #145A32 !important;
            text-decoration: none;
            font-weight: 600;
            margin-top: 8px;
            margin-bottom: 12px;
        }
        .back-link:hover {background: #EDF5EF;}
    </style>
    """,
    unsafe_allow_html=True,
)

if "selected_image" not in st.session_state:
    st.session_state.selected_image = None
if "selected_source" not in st.session_state:
    st.session_state.selected_source = None
if "last_input_mode" not in st.session_state:
    st.session_state.last_input_mode = None
if "prediction_result" not in st.session_state:
    st.session_state.prediction_result = None

top_l, top_r = st.columns([1.2, 2])
with top_l:
    st.link_button("← กลับไปหน้า Canva", CANVA_URL, use_container_width=False)
    st.markdown(
        f'<a class="back-link" href="{CANVA_URL}" target="_blank" rel="noopener noreferrer">เปิดหน้า Canva ในแท็บใหม่</a>',
        unsafe_allow_html=True,
    )
with top_r:
    st.caption("โหมดประมวลผล AI แยกหน้า (ซ่อน API Key ด้วย Streamlit Secrets) — คัดกรองเบื้องต้น ไม่ใช่การวินิจฉัยโรค")

st.markdown(
    """
    <div class="stepper">
        <div class="step-box">1. ประวัติและอาการ</div>
        <div class="step-box">2. ตรวจจุดซ่อนแผล</div>
        <div class="step-box step-active">3. ประเมินด้วย AI (ResNet18)</div>
        <div class="step-box">4. สรุปสำหรับแพทย์</div>
    </div>
    """,
    unsafe_allow_html=True,
)

st.title("ประเมินภาพจุดที่สงสัยด้วย AI (ResNet18)")

left, right = st.columns([1.15, 1], gap="large")

with left:
    st.markdown(
        '<div class="card"><b>เลือกรูปภาพจุดที่สงสัย</b><br>'
        '<span style="font-size:0.88rem;color:#4B5563;">ถ่ายให้เห็นแผลและผิวรอบๆ ในแสงเดียวกัน</span></div>',
        unsafe_allow_html=True,
    )

    input_mode = st.radio(
        "วิธีรับภาพ",
        ["อัปโหลดรูปภาพ (JPG / PNG)", "ถ่ายรูปด้วยกล้อง"],
        horizontal=True,
    )

    if st.session_state.last_input_mode != input_mode:
        st.session_state.last_input_mode = input_mode
        st.session_state.selected_image = None
        st.session_state.selected_source = None

    if input_mode == "อัปโหลดรูปภาพ (JPG / PNG)":
        uploaded = st.file_uploader(
            "เลือกรูปภาพ (JPG / PNG)",
            type=["jpg", "jpeg", "png"],
            key="eschar_file_uploader",
        )
        if uploaded is not None:
            st.session_state.selected_image = Image.open(uploaded).convert("RGB")
            st.session_state.selected_source = f"อัปโหลด: {uploaded.name}"
    else:
        camera_photo = st.camera_input(
            "ถ่ายรูปจุดที่สงสัย",
            key="eschar_camera_input",
        )
        if camera_photo is not None:
            st.session_state.selected_image = Image.open(camera_photo).convert("RGB")
            st.session_state.selected_source = "ถ่ายจากกล้อง"

    image = st.session_state.selected_image

    if image is not None:
        st.image(
            image,
            caption=f"ภาพที่เลือกประเมิน ({st.session_state.selected_source})",
            use_container_width=True,
        )
        if st.button("ล้างรูปภาพ", use_container_width=True):
            st.session_state.selected_image = None
            st.session_state.selected_source = None
            st.session_state.prediction_result = None
            st.rerun()

    st.markdown("**บริบทจากขั้นที่ 1–2 (เลือกให้ตรงกับที่กรอกใน Canva)**")
    exposures = st.multiselect(
        "ประวัติเสี่ยง",
        ["เข้าป่า/ทุ่งหญ้า/ไร่", "ถูกไรหรือแมลงกัด", "ทำสวน/พื้นที่รก", "ไม่มีประวัติเสี่ยง"],
        default=["ถูกไรหรือแมลงกัด"],
    )
    symptoms = st.multiselect(
        "อาการร่วม",
        ["มีไข้", "มีผื่นขึ้น", "ปวดศีรษะ", "ปวดกล้ามเนื้อ", "ต่อมน้ำเหลืองโต"],
        default=["มีไข้"],
    )
    site = st.selectbox("จุดที่สงสัย", ["รักแร้", "ขาหนีบ", "ใต้ราวนม", "หลังหู", "อื่นๆ"])
    lesion_type = st.selectbox("ลักษณะแผลที่เห็น", ["มีสะเก็ดสีดำ", "แดงและเป็นตุ่มๆ", "ไม่แน่ใจ"])
    esp32_status = st.selectbox(
        "สถานะเครื่องตรวจวัด ESP32-S3",
        ["ไม่ได้ใช้เครื่องตรวจวัด (โหมดภาพถ่าย)", "เชื่อมต่อและวัดค่าแล้ว"],
    )

with right:
    st.markdown("**ผลการคัดกรองจากโมเดล ResNet18**")
    run_btn = st.button("ประเมินผลด้วย AI", type="primary", use_container_width=True)

    def predict_roboflow(img: Image.Image) -> tuple[str, float, dict]:
        api_key = st.secrets.get("ROBOFLOW_API_KEY", os.getenv("ROBOFLOW_API_KEY", ""))
        endpoint = st.secrets.get("ROBOFLOW_ENDPOINT", DEFAULT_ROBOFLOW_ENDPOINT)
        if not api_key:
            raise RuntimeError("กรุณาตั้งค่า ROBOFLOW_API_KEY ใน Streamlit Secrets")

        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=92)
        b64_img = base64.b64encode(buf.getvalue()).decode("utf-8")

        payload = {
            "api_key": api_key,
            "inputs": {
                "image": {"type": "base64", "value": b64_img}
            },
        }
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        }

        res = requests.post(endpoint, json=payload, headers=headers, timeout=30)
        res.raise_for_status()
        data = res.json()

        outputs = data.get("outputs", [])
        first_out = (
            outputs[0]
            if isinstance(outputs, list) and outputs
            else (outputs if isinstance(outputs, dict) else {})
        )

        label = "unknown"
        conf = 0.0

        for val in first_out.values():
            if isinstance(val, dict):
                if "top" in val:
                    label = str(val["top"]).lower()
                    conf = float(val.get("confidence", 0.0))
                    break
                preds = val.get("predictions")
                if isinstance(preds, list) and preds:
                    label = str(preds[0].get("class", "unknown")).lower()
                    conf = float(preds[0].get("confidence", 0.0))
                    break
            elif isinstance(val, str) and label == "unknown":
                label = val.lower()

        if conf > 1.0:
            conf = conf / 100.0
        return label, conf, data

    if run_btn:
        if image is None:
            st.warning("กรุณาอัปโหลดหรือถ่ายรูปจุดที่สงสัยก่อนกดประเมินผล")
        else:
            with st.spinner("กำลังส่งภาพให้โมเดล ResNet18 ประเมิน..."):
                try:
                    label, conf, raw_data = predict_roboflow(image)
                    is_eschar = ("eschar" in label) and ("non" not in label)
                    has_red_flag = ("มีไข้" in symptoms) and any(
                        x in exposures for x in ["เข้าป่า/ทุ่งหญ้า/ไร่", "ถูกไรหรือแมลงกัด", "ทำสวน/พื้นที่รก"]
                    )
                    risk_level = (
                        "สูง — ควรพบแพทย์วันนี้"
                        if is_eschar
                        else "ไม่พบลักษณะ Eschar เด่นชัด (ประเมินร่วมกับอาการ)"
                    )
                    now_str = datetime.now(ZoneInfo("Asia/Bangkok")).strftime("%d/%m/%Y %H:%M")
                    summary_text = (
                        f"สรุปการคัดกรองไข้รากสาดใหญ่ (เบื้องต้น)\n"
                        f"วันที่: {now_str}\n"
                        f"แหล่งที่มาของภาพ: {st.session_state.selected_source or '-'}\n"
                        f"ผล AI (ResNet18): {'พบลักษณะคล้าย Eschar' if is_eschar else 'ไม่พบลักษณะคล้าย Eschar เด่นชัด'} (อ้างอิงภายใน {conf*100:.1f}%)\n"
                        f"ระดับความเสี่ยง: {risk_level}\n"
                        f"ประวัติเสี่ยง: {', '.join(exposures) if exposures else '-'}\n"
                        f"อาการ: {', '.join(symptoms) if symptoms else '-'}\n"
                        f"จุดที่สงสัย: {site}\n"
                        f"ลักษณะแผลที่เห็น: {lesion_type}\n"
                        f"เครื่องตรวจวัด: {esp32_status}\n"
                        f"หมายเหตุ: ผลนี้เป็นการคัดกรองเบื้องต้น ไม่ใช่การวินิจฉัยโรค"
                    )
                    st.session_state.prediction_result = {
                        "is_eschar": is_eschar,
                        "conf": conf,
                        "has_red_flag": has_red_flag,
                        "summary_text": summary_text,
                        "raw_data": raw_data,
                    }
                except Exception as exc:
                    st.error(f"ประเมินผลไม่สำเร็จ: {exc}")

    result = st.session_state.prediction_result
    if result is not None:
        if result["is_eschar"]:
            st.markdown(
                f"""
                <div class="alert-high">
                    <div style="font-size:1.25rem;font-weight:700;">ความเสี่ยงสูง — ควรพบแพทย์วันนี้</div>
                    <div style="margin-top:6px;">โมเดลพบลักษณะคล้ายแผลสะเก็ดดำ (Eschar) · ความมั่นใจอ้างอิงภายใน: {result["conf"]*100:.1f}%</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f"""
                <div class="alert-low">
                    <div style="font-size:1.25rem;font-weight:700;">ไม่พบลักษณะคล้าย Eschar เด่นชัด</div>
                    <div style="margin-top:6px;">ยังแยกมะเร็งผิวหนังหรือรอยโรคอื่นจากภาพเดี่ยวไม่ได้ · ความมั่นใจอ้างอิงภายใน: {result["conf"]*100:.1f}%</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        if result["has_red_flag"] and not result["is_eschar"]:
            st.warning("แม้ภาพยังไม่พบลักษณะ Eschar เด่นชัด แต่มีไข้ร่วมกับประวัติพื้นที่เสี่ยง แนะนำพบแพทย์เพื่อประเมินเพิ่มเติม")

        st.markdown("**สรุปสำหรับแพทย์ (คัดลอกไปวางในหน้า 4 ของ Canva หรือส่งต่อได้)**")
        st.markdown(f'<div class="doctor-box">{result["summary_text"]}</div>', unsafe_allow_html=True)
        st.download_button(
            "ดาวน์โหลดสรุป (.txt)",
            data=result["summary_text"].encode("utf-8"),
            file_name="scrub_typhus_screening_summary.txt",
            mime="text/plain",
            use_container_width=True,
        )

        with st.expander("ดูผล JSON ดิบจาก Roboflow (ไว้เช็กคีย์ตอนดีบัก)"):
            st.json(result["raw_data"])
