from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database import utcnow
from backend.models.care_network import ElderlyProfile
from backend.models.clinical import Appointment
from backend.models.medication import MedicationLog, Medicine
from backend.models.monitoring import EmergencyContact
from backend.schemas.monitoring import VoiceQueryResponse
from backend.services.medication_service import generate_logs_for_date
from backend.services.timezone_service import format_utc_for_timezone

MESSAGES = {
    "en": {
        "no_prescribe": "I cannot prescribe medicines or change medical treatment. Please consult your doctor.",
        "no_due": "You have no pending medicines scheduled right now.",
        "due_prefix": "Your upcoming medicines today: ",
        "no_missed": "Great news! You have no missed or unconfirmed doses today.",
        "missed_prefix": "You have unconfirmed or missed doses: ",
        "no_appt": "You have no upcoming doctor appointments scheduled.",
        "appt_fmt": "Your next appointment is with {doc} at {hosp} on {dt} ({reason}).",
        "no_contact": "No emergency or family contact number is saved yet.",
        "call_fmt": "Connecting details for {name} ({rel}): {code} {num}.",
        "help": "I am alerting your caregiver and family members right away. Use the red SOS button if you need immediate emergency assistance.",
        "fallback": "I can help with your medicines, missed doses, next appointment, calling family, or emergency help.",
    },
    "te": {
        "no_prescribe": "నేను మందులు సూచించలేను లేదా చికిత్స మార్చలేను. దయచేసి మీ వైద్యుడిని సంప్రదించండి.",
        "no_due": "ప్రస్తుతం మీరు తీసుకోవాల్సిన మందులు లేవు.",
        "due_prefix": "ఈరోజు మీరు తీసుకోవాల్సిన మందులు: ",
        "no_missed": "శభాష్! ఈరోజు మీరు మిస్ అయిన మందులు ఏవీ లేవు.",
        "missed_prefix": "మీరు ఇంకా నిర్ధారించని మందులు: ",
        "no_appt": "రాబోయే డాక్టర్ అపాయింట్‌మెంట్లు ఏవీ లేవు.",
        "appt_fmt": "మీ తదుపరి అపాయింట్‌మెంట్ {doc} గారితో {hosp} వద్ద {dt} న ({reason}) ఉంది.",
        "no_contact": "కుటుంబ లేదా అత్యవసర ఫోన్ నంబర్ ఇంకా సేవ్ చేయబడలేదు.",
        "call_fmt": "{name} ({rel}) ఫోన్ నంబర్: {code} {num}.",
        "help": "మీ కేర్‌గివర్ మరియు కుటుంబ సభ్యులకు వెంటనే సమాచారం పంపుతున్నాము. అత్యవసరమైతే ఎరుపు SOS బటన్ నొక్కండి.",
        "fallback": "మీ మందులు, మిస్ అయిన డోసులు, తదుపరి అపాయింట్‌మెంట్, కుటుంబానికి కాల్ లేదా SOS సహాయం గురించి అడగవచ్చు.",
    },
    "hi": {
        "no_prescribe": "मैं दवाइयाँ नहीं लिख सकता या इलाज नहीं बदल सकता। कृपया अपने डॉक्टर से सलाह लें।",
        "no_due": "अभी आपकी कोई बकाया दवाई निर्धारित नहीं है।",
        "due_prefix": "आज की आपकी आगामी दवाइयाँ: ",
        "no_missed": "बहुत अच्छा! आज आपकी कोई भी दवाई छूटी नहीं है।",
        "missed_prefix": "आपकी अपुष्ट या छूटी हुई दवाइयाँ: ",
        "no_appt": "कोई आगामी डॉक्टर अपॉइंटमेंट निर्धारित नहीं है।",
        "appt_fmt": "आपका अगला अपॉइंटमेंट {doc} के साथ {hosp} में {dt} को ({reason}) है।",
        "no_contact": "अभी कोई आपातकालीन या पारिवारिक संपर्क नंबर सहेजा नहीं गया है।",
        "call_fmt": "{name} ({rel}) का नंबर: {code} {num}।",
        "help": "मैं आपके केयरगिवर और परिवार को तुरंत सूचित कर रहा हूँ। तुरंत मदद के लिए लाल SOS बटन दबाएँ।",
        "fallback": "आप अपनी दवाइयों, छूटी हुई खुराक, अगले अपॉइंटमेंट, परिवार को कॉल या आपातकालीन मदद के बारे में पूछ सकते हैं।",
    },
}


def _detect_intent(text: str) -> str:
    q = text.lower()
    if any(w in q for w in ["prescribe", "suggest medicine", "change dose", "diagnos", "మందు రాయ", "दवा लिख", "इलाज बदल"]):
        return "restricted_medical_advice"
    if any(w in q for w in ["help", "emergency", "sos", "fallen", "సహాయం", "మదద్", "मदद", "बचाओ"]):
        return "emergency_help"
    if any(w in q for w in ["call", "daughter", "son", "family", "phone", "కాల్", "కూతురు", "కొడుకు", "कॉल", "बेटी", "बेटा"]):
        return "call_family"
    if any(w in q for w in ["miss", "forgot", "skip", "మిస్", "మర్చి", "छूट", "भूल"]):
        return "missed_medicines"
    if any(w in q for w in ["appointment", "doctor", "visit", "అపాయింట్", "డాక్టర్", "अपॉइंटमेंट", "डॉक्टर"]):
        return "next_appointment"
    if any(w in q for w in ["medicine", "tablet", "pill", "take now", "మందు", "మాత్ర", "दवा", "गोली"]):
        return "current_medicines"
    return "general"


def process_voice_query(
    db: Session,
    elderly_id: int,
    query_text: str,
    language: str = "en",
) -> VoiceQueryResponse:
    lang = language if language in MESSAGES else "en"
    msgs = MESSAGES[lang]
    intent = _detect_intent(query_text)

    profile = db.scalar(select(ElderlyProfile).where(ElderlyProfile.id == elderly_id))
    tz_name = profile.timezone if profile else "Asia/Kolkata"

    if intent == "restricted_medical_advice":
        return VoiceQueryResponse(intent=intent, language=lang, reply_text=msgs["no_prescribe"])

    if intent == "emergency_help":
        return VoiceQueryResponse(
            intent=intent,
            language=lang,
            reply_text=msgs["help"],
            action_hint="trigger_sos",
        )

    if intent == "call_family":
        contact = db.scalar(
            select(EmergencyContact)
            .where(EmergencyContact.elderly_id == elderly_id)
            .order_by(EmergencyContact.priority_order.asc())
        )
        if not contact:
            return VoiceQueryResponse(intent=intent, language=lang, reply_text=msgs["no_contact"])
        tel = f"{contact.phone_country_code}{contact.phone_number}"
        return VoiceQueryResponse(
            intent=intent,
            language=lang,
            reply_text=msgs["call_fmt"].format(
                name=contact.full_name,
                rel=contact.relationship_label,
                code=contact.phone_country_code,
                num=contact.phone_number,
            ),
            action_hint=f"tel:{tel}",
            data={"name": contact.full_name, "phone": tel},
        )

    if profile:
        local_today = utcnow().astimezone(ZoneInfo(tz_name)).date()
        generate_logs_for_date(db, profile, local_today)
        db.commit()

    if intent == "current_medicines":
        rows = db.execute(
            select(MedicationLog, Medicine)
            .join(Medicine, Medicine.id == MedicationLog.medicine_id)
            .where(
                MedicationLog.elderly_id == elderly_id,
                MedicationLog.status.in_(["scheduled", "unconfirmed"]),
            )
            .order_by(MedicationLog.scheduled_for_utc.asc())
            .limit(5)
        ).all()
        if not rows:
            return VoiceQueryResponse(intent=intent, language=lang, reply_text=msgs["no_due"])
        items = [
            f"{med.name} ({med.dosage}) at {format_utc_for_timezone(log.scheduled_for_utc, tz_name)['formatted_time']}"
            for log, med in rows
        ]
        return VoiceQueryResponse(
            intent=intent,
            language=lang,
            reply_text=msgs["due_prefix"] + "; ".join(items),
            data={"medicines": items},
        )

    if intent == "missed_medicines":
        rows = db.execute(
            select(MedicationLog, Medicine)
            .join(Medicine, Medicine.id == MedicationLog.medicine_id)
            .where(
                MedicationLog.elderly_id == elderly_id,
                MedicationLog.status.in_(["missed", "unconfirmed"]),
            )
            .order_by(MedicationLog.scheduled_for_utc.desc())
            .limit(5)
        ).all()
        if not rows:
            return VoiceQueryResponse(intent=intent, language=lang, reply_text=msgs["no_missed"])
        items = [
            f"{med.name} ({format_utc_for_timezone(log.scheduled_for_utc, tz_name)['formatted_time']})"
            for log, med in rows
        ]
        return VoiceQueryResponse(
            intent=intent,
            language=lang,
            reply_text=msgs["missed_prefix"] + ", ".join(items),
            data={"missed": items},
        )

    if intent == "next_appointment":
        appt = db.scalar(
            select(Appointment)
            .where(
                Appointment.elderly_id == elderly_id,
                Appointment.status == "scheduled",
                Appointment.appointment_at_utc >= utcnow(),
            )
            .order_by(Appointment.appointment_at_utc.asc())
        )
        if not appt:
            return VoiceQueryResponse(intent=intent, language=lang, reply_text=msgs["no_appt"])
        dt_str = format_utc_for_timezone(appt.appointment_at_utc, tz_name)["formatted_datetime"]
        return VoiceQueryResponse(
            intent=intent,
            language=lang,
            reply_text=msgs["appt_fmt"].format(
                doc=appt.doctor_name,
                hosp=appt.hospital_name,
                dt=dt_str,
                reason=appt.reason,
            ),
            data={"appointment_id": appt.id, "datetime": dt_str},
        )

    return VoiceQueryResponse(intent=intent, language=lang, reply_text=msgs["fallback"])
