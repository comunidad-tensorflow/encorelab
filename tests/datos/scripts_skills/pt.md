# Spec: Avisos por e-mail

**Versão:** 1.0 | **Status:** Aprovada | **Data:** 2026-01-15

## 1. Resumo
Enviar um e-mail ao usuário quando alguém comenta um dos documentos dele, com uma preferência para desligar.

## 2. Contexto e motivação
**Problema:** os usuários só ficam sabendo dos comentários quando voltam a entrar no aplicativo.
**Evidência:** 68% dos usuários inativos disseram na pesquisa que não sabiam que tinham um comentário.

## 3. Objetivos
- [ ] G-01: o e-mail chega em < 2 min depois do comentário
- [ ] G-02: taxa de abertura ≥ 25%

## 4. Fora do escopo
- NG-01: avisos no celular, que ficam para outra versão
- NG-02: avisos por SMS, fora do plano deste ano
- NG-03: e-mails de publicidade, que são da equipe de vendas

## 5. Usuários e personas
**Primário:** uma pessoa com conta ativa, em qualquer plano, que compartilha documentos com a equipe.

## 6. Requisitos funcionais

### 6.1 Requisitos principais

| ID | Requisito | Prioridade | Critério de aceite |
|----|-----------|------------|--------------------|
| RF-01 | O sistema deve enviar um e-mail quando um comentário é adicionado | Must | E-mail recebido em < 2 min em 95 de 100 testes |
| RF-02 | O sistema deve incluir no e-mail um link para o documento | Must | O link abre o documento certo |
| RF-03 | O usuário deve poder desligar os avisos | Must | Com os avisos desligados não chega nenhum e-mail |
| RF-04 | O sistema deve juntar em um e-mail os comentários da mesma hora | Should | 5 comentários em 1 h dão 1 e-mail |
| RF-05 | O usuário deve poder escolher a hora do resumo | Could | O resumo chega na hora escolhida |

### 6.2 Fluxo principal
1. O usuário B comenta um documento do usuário A
2. O sistema salva o comentário e confere a preferência do usuário A
3. O sistema envia o e-mail
4. O usuário A abre o link e vê o comentário

## 7. Requisitos não funcionais
| ID | Requisito | Valor esperado |
|----|-----------|----------------|
| RNF-01 | Tempo de envio | P95 < 2 min |

## 10. Integrações e dependências
| Dependência | Tipo | Impacto se não estiver disponível |
|-------------|------|-----------------------------------|
| Serviço de e-mail | Obrigatória | Os e-mails esperam na fila |

## 11. Casos de borda e tratamento de erros
| Cenário | Gatilho | Comportamento esperado |
|---------|---------|------------------------|
| EC-01: endereço que volta | O serviço devolve um erro de entrega | Os avisos são desligados e o aplicativo mostra uma mensagem |
| EC-02: serviço indisponível | O serviço não responde em 30 s | Tenta de novo depois de 5 min e depois de uma hora |
| EC-03: comentário apagado | É apagado antes do envio | O e-mail não é enviado |
| EC-04: o mesmo evento duas vezes | Um erro da fila | Só um e-mail é enviado |

## 13. Plano de lançamento
- **Estratégia:** primeiro 10% das contas
- **Como reverter:** desligar a opção

## 14. Perguntas em aberto
| # | Pergunta | Impacto |
|---|----------|---------|
| OQ-01 | ⚠️ ABERTO: o resumo usa a hora do usuário ou a do servidor? | Médio |
