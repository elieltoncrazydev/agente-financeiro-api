import whisper
import os
import sys
import tempfile
from pathlib import Path

from flask import Flask, request, jsonify

from core.ocr import processar_imagem





# ==========================
# CONFIGURAÇÃO BASE
# ==========================

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR))

# Se estiver no Windows e usar ffmpeg externo:
# os.environ["PATH"] += os.pathsep + r"D:\ffmpeg\bin"

from infra.database import criar_tabelas, salvar_orcamento
from core.financeiro import processar_mensagem
from core.estado import (
    usuario_tem_pendencia,
    criar_pendente,
    obter_pendente,
    confirmar_pendente,
    cancelar_pendente
)
from core.relatorios import gerar_resumo_diario

app = Flask(__name__)

print("🚀 AGENTE FINANCEIRO COMPLETO INICIADO 🚀")

criar_tabelas()

# ==========================
# WHISPER (ÁUDIO)
# ==========================

print("🔊 Carregando modelo Whisper...")
whisper_model = whisper.load_model("base")
print("✅ Whisper carregado com sucesso!")


# ==========================
# PROCESSAMENTO DE TEXTO
# ==========================

def processar_texto(user_id, mensagem):

    mensagem = mensagem.strip().lower()

    # ==========================
    # ORÇAMENTO
    # ==========================
    if mensagem.startswith("orçamento"):
        try:
            valor = float(mensagem.split()[1])
            salvar_orcamento(user_id, valor)
            return {"reply": f"✅ Orçamento mensal definido em R$ {valor:.2f}"}
        except:
            return {"reply": "Use: orçamento 2000"}

    # ==========================
    # RESUMO
    # ==========================
    if mensagem in ["resumo", "resumo hoje"]:
        resumo = gerar_resumo_diario(user_id)
        if resumo:
            return {"reply": resumo}
        return {"reply": "Hoje ainda não houve movimentações."}

    # ==========================
    # FLUXO DE PENDÊNCIA
    # ==========================
    if usuario_tem_pendencia(user_id):

        pendente = obter_pendente(user_id)
        payload = pendente["payload"]

        if mensagem == "sim":
            confirmar_pendente(pendente["id"])
            processar_mensagem(
                user_id=user_id,
                mensagem=None,
                payload_confirmado=payload
            )
            return {"reply": "✅ Lançamento confirmado e salvo."}

        if mensagem == "cancelar":
            cancelar_pendente(pendente["id"])
            return {"reply": "❌ Lançamento cancelado."}

        return {"reply": "Responda com Sim ou Cancelar."}

    # ==========================
    # NOVO LANÇAMENTO
    # ==========================
    resultado = processar_mensagem(
        user_id=user_id,
        mensagem=mensagem
    )

    if not resultado:
        return {"reply": "Não entendi sua mensagem."}

    if resultado.get("tipo") == "lancamento":

        criar_pendente(user_id, resultado["payload"])
        p = resultado["payload"]

        tipo = p["tipo"]

        if tipo == "receita":
            texto_confirmacao = "receita"
        elif tipo == "pagamento_fatura":
            texto_confirmacao = "pagamento de fatura"
        else:
            texto_confirmacao = "despesa"

        return {
            "reply": f"Confirmar {texto_confirmacao} R$ {p['valor']}? (Sim/Cancelar)"
        }

    return {"reply": resultado.get("reply", "Não entendi sua mensagem.")}


# ==========================
# WEBHOOK TEXTO
# ==========================

@app.route("/webhook", methods=["POST"])
def webhook():

    data = request.get_json(silent=True)

    if not data:
        return jsonify({"error": "JSON inválido"}), 400

    user_id = data.get("user_id")
    mensagem = data.get("message", "")

    if not user_id:
        return jsonify({"error": "user_id obrigatório"}), 400

    resposta = processar_texto(user_id, mensagem)
    return jsonify(resposta)


# ==========================
# WEBHOOK ÁUDIO
# ==========================

@app.route("/audio", methods=["POST"])
def audio():

    user_id = request.form.get("user_id")
    audio_file = request.files.get("audio")

    if not user_id or not audio_file:
        return jsonify({"error": "user_id e audio são obrigatórios"}), 400

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        audio_file.save(tmp.name)
        result = whisper_model.transcribe(tmp.name, language="pt")

    texto = result["text"]

    print("🎙️ Transcrição:", texto)

    resposta = processar_texto(user_id, texto)
    resposta["transcricao"] = texto

    return jsonify(resposta)


# ==========================
# START SERVER
# ==========================

if __name__ == "__main__":
    app.run(debug=False, host="0.0.0.0", port=5000)


@app.route("/upload-imagem", methods=["POST"])
def upload_imagem():
    if "imagem" not in request.files:
        return jsonify({"erro": "Nenhuma imagem enviada"}), 400

    arquivo = request.files["imagem"]

    if arquivo.filename == "":
        return jsonify({"erro": "Arquivo inválido"}), 400

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as tmp:
            caminho_temp = tmp.name
            arquivo.save(caminho_temp)

        resultado = processar_imagem(caminho_temp)

        os.remove(caminho_temp)

        return jsonify({
            "status": "sucesso",
            "dados_extraidos": resultado,
            "mensagem": "Dados extraídos. Confirme para registrar."
        })

    except Exception as e:
        return jsonify({"erro": str(e)}), 500