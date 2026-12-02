import pytesseract
from PIL import Image
import os
import re
from datetime import datetime

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

def extrair_valor(texto):
    padrao = r'R?\$?\s?(\d+[.,]\d{2})'
    match = re.search(padrao, texto)
    if match:
        valor = match.group(1).replace(",", ".")
        return float(valor)
    return None

def extrair_data(texto):
    padrao = r'(\d{2}/\d{2}/\d{4})'
    match = re.search(padrao, texto)
    if match:
        data_str = match.group(1)
        try:
            data_formatada = datetime.strptime(data_str, "%d/%m/%Y")
            return data_formatada.strftime("%Y-%m-%d")
        except:
            return None
    return None

def extrair_descricao(texto):
    linhas = texto.strip().split("\n")
    for linha in linhas:
        linha = linha.strip()
        if linha and not re.search(r'\d', linha):
            return linha
    return "Descrição não identificada"

def executar_ocr(caminho_imagem):
    try:
        imagem = Image.open(caminho_imagem)
        texto = pytesseract.image_to_string(imagem, lang="por")

        print("\n===== TEXTO EXTRAÍDO =====\n")
        print(texto)

        valor = extrair_valor(texto)
        data = extrair_data(texto)
        descricao = extrair_descricao(texto)

        print("\n===== DADOS ESTRUTURADOS =====\n")
        print({
            "descricao": descricao,
            "valor": valor,
            "data": data
        })

    except Exception as e:
        print("Erro ao executar OCR:", e)

if __name__ == "__main__":
    base_dir = os.path.dirname(os.path.abspath(__file__))
    caminho_imagem = os.path.join(base_dir, "teste.png")
    executar_ocr(caminho_imagem)