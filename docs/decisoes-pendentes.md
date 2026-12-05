# Decisões pendentes

Estas decisões são de negócio/integração e não foram implementadas nesta fase.

## a) Compra no cartão e pagamento da fatura

**Opções:**

1. Contar a compra como despesa e o pagamento da fatura como transferência/baixa,
   sem nova despesa.
2. Contar ambos como despesas, com risco de duplicidade.
3. Manter ambos, mas vincular a fatura às compras e excluir os itens vinculados
   do resumo.

**Recomendação:** opção 1 para saldo/resumo; registrar o pagamento como evento de
liquidação da fatura, não como uma segunda despesa.

## b) Cloud API oficial da Meta

**Escopo pendente:** GET de verificação, `X-Hub-Signature-256`, formatos de texto,
imagem e áudio, envio de respostas e templates do resumo diário.

**Opções:** implementar diretamente no backend, usar um adaptador de provedor ou
usar um gateway externo.

**Recomendação:** adaptador isolado por provedor, com validação HMAC antes de
interpretar o evento e testes de contrato com payloads oficiais.

## c) Foto de nota fiscal e áudio

**Escopo pendente:** validar o tipo real do arquivo, armazenar em storage privado,
executar OCR/transcrição e exigir confirmação antes da gravação.

**Opções:** processar síncrono, usar fila posterior ou rejeitar mídia inicialmente.

**Recomendação:** storage privado temporário, validação por conteúdo (não apenas
extensão), processamento assíncrono e confirmação explícita antes de persistir.