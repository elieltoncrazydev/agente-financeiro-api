from apscheduler.schedulers.background import BackgroundScheduler
from core.relatorios import gerar_resumo_diario
from infra.database import listar_usuarios
import requests

WHATSAPP_API_URL = "http://127.0.0.1:3000/enviar"


def enviar_whatsapp(user_id, mensagem):
    try:
        requests.post(
            WHATSAPP_API_URL,
            json={
                "user_id": user_id,
                "message": mensagem
            }
        )
    except Exception as e:
        print("Erro envio WhatsApp:", e)


def tarefa_resumo_diario():
    usuarios = listar_usuarios()

    for user_id in usuarios:
        resumo = gerar_resumo_diario(user_id)
        if resumo:
            enviar_whatsapp(user_id, resumo)


def iniciar_scheduler():
    scheduler = BackgroundScheduler()

    # ✅ AGORA RODA UMA VEZ POR DIA ÀS 20:00
    scheduler.add_job(
        tarefa_resumo_diario,
        trigger="cron",
        hour=20,
        minute=0
    )

    scheduler.start()

    print("✅ Scheduler configurado para 20:00.")