import pytesseract
from PIL import Image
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
        try:
            data = datetime.strptime(match.group(1), "%d/%m/%Y")
            return data.strftime("%Y-%m-%d")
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


def processar_imagem(caminho_imagem):
    imagem = Image.open(caminho_imagem)
    texto = pytesseract.image_to_string(imagem, lang="por")

    return {
        "descricao": extrair_descricao(texto),
        "valor": extrair_valor(texto),
        "data": extrair_data(texto),
        "texto_bruto": texto
    }